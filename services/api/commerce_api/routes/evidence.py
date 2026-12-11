from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import FileResponse

from commerce_api.application import evidence
from commerce_api.evidence_schemas import (
    AssetRead,
    ClaimCreate,
    ClaimRead,
    ClaimUpdate,
    ProductCreate,
    ProductRead,
    RightsUpdate,
)
from commerce_api.routes.projects import SessionDep, UserDep
from commerce_api.schemas import ErrorEnvelope

router = APIRouter(
    tags=["evidence"],
    responses={code: {"model": ErrorEnvelope} for code in (401, 404, 409, 413, 415, 422, 429, 503)},
)


@router.post(
    "/projects/{project_id}/assets",
    status_code=201,
    response_model=AssetRead,
    max_body_size=52428800 + 16384,
)
def upload_asset(
    project_id: UUID,
    request: Request,
    session: SessionDep,
    user: UserDep,
    file: Annotated[UploadFile, File()],
    expected_revision: Annotated[int, Form(ge=1)],
    source: Annotated[str, Form(min_length=1, max_length=2000)],
    rights_basis: Annotated[str, Form(min_length=1, max_length=2000)],
    consent_ref: Annotated[str | None, Form(max_length=2000)] = None,
):
    return evidence.upload_asset(
        project_id,
        request.app.state.settings,
        request.app.state.upload_slots,
        session,
        user.id,
        file,
        expected_revision,
        source,
        rights_basis,
        consent_ref,
    )


@router.get("/projects/{project_id}/assets", response_model=list[AssetRead])
def assets(project_id: UUID, session: SessionDep, user: UserDep):
    return evidence.assets(project_id, session, user.id)


@router.patch("/projects/{project_id}/assets/{asset_id}/rights", response_model=AssetRead)
def rights(
    project_id: UUID, asset_id: UUID, payload: RightsUpdate, session: SessionDep, user: UserDep
):
    return evidence.rights(project_id, asset_id, payload, session, user.id)


@router.get("/projects/{project_id}/assets/{asset_id}/content")
def content(project_id: UUID, asset_id: UUID, request: Request, session: SessionDep, user: UserDep):
    path, mime, identity = evidence.content(
        project_id, asset_id, request.app.state.settings, session, user.id
    )
    return FileResponse(path, media_type=mime, filename=f"{identity}.bin")


@router.post("/projects/{project_id}/products", status_code=201, response_model=ProductRead)
def add_product(project_id: UUID, payload: ProductCreate, session: SessionDep, user: UserDep):
    return evidence.add_product(project_id, payload, session, user.id)


@router.get("/projects/{project_id}/products", response_model=list[ProductRead])
def products(project_id: UUID, session: SessionDep, user: UserDep):
    return evidence.products(project_id, session, user.id)


@router.post("/projects/{project_id}/claims", status_code=201, response_model=ClaimRead)
def add_claim(project_id: UUID, payload: ClaimCreate, session: SessionDep, user: UserDep):
    return evidence.add_claim(project_id, payload, session, user.id)


@router.get("/projects/{project_id}/claims", response_model=list[ClaimRead])
def claims(project_id: UUID, session: SessionDep, user: UserDep):
    return evidence.claims(project_id, session, user.id)


@router.patch("/projects/{project_id}/claims/{claim_id}", response_model=ClaimRead)
def update_claim(
    project_id: UUID, claim_id: UUID, payload: ClaimUpdate, session: SessionDep, user: UserDep
):
    return evidence.update_claim(project_id, claim_id, payload, session, user.id)
