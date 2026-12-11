"""Evidence use cases: owner/revision locks, storage lifecycle, and review auditing."""

from commerce_core.errors import DomainError
from commerce_core.models import Asset, AuditEvent, Claim, Product
from commerce_core.revisions import changed, check_revision, owned_project
from sqlalchemy import func, select

from commerce_api.evidence_schemas import AssetRead, ClaimRead, ProductRead
from commerce_api.media import store_upload


def find_asset(session, project_id, asset_id):
    asset = session.scalar(
        select(Asset).where(Asset.id == asset_id, Asset.project_id == project_id)
    )
    if asset is None:
        raise DomainError(404, "ASSET_NOT_FOUND", "Asset not found")
    return asset


def audit(session, project, actor, kind, entity_id, details):
    session.add(
        AuditEvent(
            project_id=project.id,
            revision=project.revision,
            actor=actor,
            kind=kind,
            entity_id=entity_id,
            details=details,
        )
    )


def upload_asset(
    project_id,
    settings,
    upload_slots,
    session,
    owner,
    file,
    expected_revision,
    source,
    rights_basis,
    consent_ref=None,
):
    project = owned_project(session, owner, project_id)
    check_revision(project, expected_revision)
    session.rollback()
    if not upload_slots.acquire(blocking=False):
        raise DomainError(429, "UPLOAD_BUSY", "Upload capacity is busy; retry later")
    try:
        path, digest, mime, size, metadata = store_upload(file, project_id, settings)
    except OSError:
        raise DomainError(503, "STORAGE_UNAVAILABLE", "Storage request failed") from None
    finally:
        file.file.close()
        upload_slots.release()
    commit_started = False
    try:
        project = owned_project(session, owner, project_id, lock=True)
        check_revision(project, expected_revision)
        used = session.scalar(
            select(func.coalesce(func.sum(Asset.size_bytes), 0)).where(
                Asset.project_id == project_id
            )
        )
        from commerce_core.capacity import ensure_storage

        ensure_storage(session, project, settings)
        if used + size > settings.max_project_storage_bytes:
            raise DomainError(409, "STORAGE_QUOTA_EXCEEDED", "Project storage quota exceeded")
        asset = Asset(
            project_id=project_id,
            hash=digest,
            mime=mime,
            duration_ms=metadata["duration_ms"],
            source=source.strip(),
            rights_basis=rights_basis.strip(),
            consent_ref=consent_ref,
            rights_status="pending",
            uri=str(path),
            size_bytes=size,
            probe_data=metadata,
        )
        if not source.strip() or not rights_basis.strip():
            raise DomainError(422, "RIGHTS_BASIS_REQUIRED", "Source and rights basis are required")
        session.add(asset)
        session.flush()
        changed(project)
        audit(session, project, owner, "asset.registered", asset.id, {"hash": digest})
        view = AssetRead.from_asset(asset, project.revision)
        commit_started = True
        session.commit()
        return view
    except Exception:
        session.rollback()
        if not commit_started:
            path.unlink(missing_ok=True)
        raise


def assets(project_id, session, owner):
    project = owned_project(session, owner, project_id)
    rows = session.scalars(
        select(Asset).where(Asset.project_id == project_id).order_by(Asset.created_at)
    )
    return [AssetRead.from_asset(asset, project.revision) for asset in rows]


def rights(project_id, asset_id, payload, session, owner):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    asset = find_asset(session, project_id, asset_id)
    asset.rights_status = payload.status
    if payload.consent_ref is not None:
        asset.consent_ref = payload.consent_ref
    changed(project)
    audit(
        session,
        project,
        owner,
        "asset.rights",
        asset.id,
        {"status": payload.status, "reason": payload.reason},
    )
    session.commit()
    return AssetRead.from_asset(asset, project.revision)


def content(project_id, asset_id, settings, session, owner):
    owned_project(session, owner, project_id)
    asset = find_asset(session, project_id, asset_id)
    if asset.rights_status != "approved":
        raise DomainError(409, "RIGHTS_NOT_APPROVED", "Asset rights are not approved")
    import hashlib
    from pathlib import Path

    path = Path(asset.uri).resolve()
    root = settings.storage_root.resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise DomainError(404, "ASSET_FILE_NOT_FOUND", "Asset file not found")
    with path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != asset.hash:
            raise DomainError(409, "ASSET_HASH_MISMATCH", "Original asset integrity check failed")
    return (path, asset.mime, asset.id)


def add_product(project_id, payload, session, owner):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    if session.scalar(
        select(Product.id).where(Product.project_id == project_id, Product.sku == payload.sku)
    ):
        raise DomainError(409, "SKU_EXISTS", "SKU already exists in this project")
    product = Product(
        project_id=project_id, sku=payload.sku, specs=payload.specs, source_ref=payload.source_ref
    )
    session.add(product)
    session.flush()
    changed(project)
    audit(session, project, owner, "product.created", product.id, {"sku": product.sku})
    session.commit()
    return ProductRead.from_product(product, project.revision)


def products(project_id, session, owner):
    project = owned_project(session, owner, project_id)
    rows = session.scalars(select(Product).where(Product.project_id == project_id))
    return [ProductRead.from_product(item, project.revision) for item in rows]


def add_claim(project_id, payload, session, owner):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    product = session.scalar(
        select(Product).where(Product.id == payload.product_id, Product.project_id == project_id)
    )
    if product is None:
        raise DomainError(404, "PRODUCT_NOT_FOUND", "Product not found")
    claim = Claim(
        project_id=project_id,
        product_id=product.id,
        text=payload.text,
        evidence_ref=payload.evidence_ref,
        status="draft",
    )
    session.add(claim)
    session.flush()
    changed(project)
    audit(session, project, owner, "claim.created", claim.claim_id, {"status": "draft"})
    session.commit()
    return ClaimRead.from_claim(claim, project.revision)


def claims(project_id, session, owner):
    project = owned_project(session, owner, project_id)
    rows = session.scalars(select(Claim).where(Claim.project_id == project_id))
    return [ClaimRead.from_claim(item, project.revision) for item in rows]


def update_claim(project_id, claim_id, payload, session, owner):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    claim = session.scalar(
        select(Claim).where(Claim.claim_id == claim_id, Claim.project_id == project_id)
    )
    if claim is None:
        raise DomainError(404, "CLAIM_NOT_FOUND", "Claim not found")
    claim.status = payload.status
    claim.approved_by = owner if payload.status == "approved" else None
    from datetime import UTC, datetime

    claim.approved_at = datetime.now(UTC) if payload.status == "approved" else None
    changed(project)
    audit(
        session,
        project,
        owner,
        "claim.reviewed",
        claim.claim_id,
        {"status": payload.status, "reason": payload.reason},
    )
    session.commit()
    return ClaimRead.from_claim(claim, project.revision)
