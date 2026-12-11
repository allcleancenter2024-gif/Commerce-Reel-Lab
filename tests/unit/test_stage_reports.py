import sys

import pytest
from commerce_core.version import VERSION
from pydantic import ValidationError

from scripts import build_stage_reports as reports


def stage(**changes):
    return reports.Stage.model_validate(
        {
            "id": "s01-test",
            "order": 1,
            "title": "Report test",
            "version": VERSION,
            "recorded_at": "2026-12-12",
            "status": "in_progress",
            "basis": "current",
            "summary": "Current test",
            "outcomes": ["generated pair"],
            "checks": [{"label": "test", "status": "passed", "result": "measured"}],
            "next_step": "next",
            "gate_note": "G0 pending",
            "evidence": [{"label": "public", "path": "docs/runbooks/STAGE_REPORTING.md"}],
            **changes,
        }
    )


def template(root):
    path = root / "docs/stages/report-template.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("<html><head><title>{{TITLE}}</title></head><body>{{BODY}}</body></html>")


def test_report_escapes_html_and_never_substitutes_user_template_tokens(monkeypatch, tmp_path):
    template(tmp_path)
    monkeypatch.setattr(reports, "ROOT", tmp_path)
    record = stage(title="<img src=x onerror=alert(1)> {{BODY}}")
    output = reports.ROOT / "docs/stages/reports/test.html"
    content = reports.stage_html(record, reports.ROOT, output)
    assert "<img src=x" not in content
    assert "&lt;img src=x onerror=alert(1)&gt; {{BODY}}" in content
    assert content.count('<nav aria-label="보고서 이동">') == 1


@pytest.mark.parametrize(
    "value", ["../.env", ".local/key.json", "https://bad.test/x.md", "docs/../.env", "/docs/x.md"]
)
def test_private_or_external_evidence_rejected(value):
    with pytest.raises(ValidationError):
        reports.Evidence(label="invalid", path=value)


def test_blocked_check_cannot_be_reported_as_completed():
    with pytest.raises(ValidationError):
        stage(
            status="completed", checks=[{"label": "test", "status": "blocked", "result": "missing"}]
        )


def test_generated_pairs_and_check_mode_preserve_drift(monkeypatch, tmp_path):
    records = tmp_path / "docs/stages/records"
    records.mkdir(parents=True)
    evidence = tmp_path / "docs/runbooks/STAGE_REPORTING.md"
    evidence.parent.mkdir(parents=True)
    evidence.write_text("public evidence")
    template(tmp_path)
    record = stage()
    (records / "test.json").write_text(record.model_dump_json(), encoding="utf-8")
    monkeypatch.setattr(reports, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["report"])
    reports.main()
    files = list(reports.artifacts(tmp_path))
    assert len(files) == 3
    monkeypatch.setattr(sys, "argv", ["report", "--check"])
    reports.main()
    target = files[0][0]
    target.write_text("manual drift")
    with pytest.raises(SystemExit) as error:
        reports.main()
    assert error.value.code == 2 and target.read_text() == "manual drift"


def test_missing_evidence_stops_generation(tmp_path):
    records = tmp_path / "docs/stages/records"
    records.mkdir(parents=True)
    (records / "test.json").write_text(stage().model_dump_json(), encoding="utf-8")
    with pytest.raises(ValueError, match="evidence"):
        reports.load_stages(tmp_path)
    with pytest.raises(ValidationError):
        stage(recorded_at="2026-99-99")
