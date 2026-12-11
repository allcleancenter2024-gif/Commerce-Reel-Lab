"""Generate reproducible API contracts, or fail on drift with --check."""

import argparse
import json
from pathlib import Path

from commerce_api.analysis_schemas import AnalysisRequest, ApplySilenceRequest
from commerce_api.evidence_schemas import (
    AssetRead,
    ClaimCreate,
    ClaimRead,
    ClaimUpdate,
    ProductCreate,
    ProductRead,
    RightsUpdate,
)
from commerce_api.job_schemas import CostSummary, JobCreate, JobRead, ReconcileRequest
from commerce_api.main import create_app
from commerce_api.schemas import ErrorEnvelope, ProjectCreate, ProjectList, ProjectRead
from commerce_api.workflow_schemas import (
    ApprovalRequest,
    BuildTimelineRequest,
    CutRequest,
    CutWordsRequest,
    DocumentRead,
    DocumentSave,
    ExportRequest,
    RenderRequest,
    RevisionRequest,
    TemplateRequest,
)
from commerce_core.editing import EditingDocument
from commerce_core.provider_validation import GroundTruth, TrialPlan
from commerce_core.quality import QualityBatch

ROOT = Path(__file__).resolve().parents[1]


def artifacts():
    for model in (
        QualityBatch,
        TrialPlan,
        GroundTruth,
        AnalysisRequest,
        ApplySilenceRequest,
        EditingDocument,
        DocumentRead,
        DocumentSave,
        TemplateRequest,
        BuildTimelineRequest,
        CutRequest,
        CutWordsRequest,
        ApprovalRequest,
        RenderRequest,
        ExportRequest,
        RevisionRequest,
        ProjectCreate,
        ProjectRead,
        ProjectList,
        ErrorEnvelope,
        AssetRead,
        RightsUpdate,
        ProductCreate,
        ProductRead,
        ClaimCreate,
        ClaimRead,
        ClaimUpdate,
        JobCreate,
        JobRead,
        CostSummary,
        ReconcileRequest,
    ):
        yield (
            ROOT / "packages/contracts/schemas" / f"{model.__name__}.json",
            {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                **model.model_json_schema(),
            },
        )
    yield ROOT / "packages/contracts/openapi.json", create_app().openapi()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for path, value in artifacts():
        content = json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                raise SystemExit(f"Contract drift: {path.relative_to(ROOT)}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
    print("Contracts match." if args.check else "Contracts generated.")


if __name__ == "__main__":
    main()
