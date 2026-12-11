import json
from pathlib import Path

import pytest
from commerce_api.schemas import ProjectCreate
from commerce_api.settings import Settings
from jsonschema import Draft202012Validator
from pydantic import ValidationError

PAYLOAD = {"target_duration_ms": 15000, "budget_limit_minor": 10000, "currency": "KRW"}


@pytest.mark.parametrize(
    "field,value",
    [
        ("target_duration_ms", 60000),
        ("target_duration_ms", 15000.0),
        ("target_duration_ms", True),
        ("budget_limit_minor", -1),
        ("budget_limit_minor", 1.5),
        ("budget_limit_minor", True),
        ("budget_limit_minor", 9223372036854775808),
        ("currency", "XXX"),
        ("locale", "xx"),
        ("owner", "attacker"),
    ],
)
def test_rejects_invalid_project_input(field, value):
    with pytest.raises(ValidationError):
        ProjectCreate.model_validate({**PAYLOAD, field: value})


def test_budget_and_duration_schema_reject_invalid_values():
    path = Path("packages/contracts/schemas/ProjectCreate.json")
    validator = Draft202012Validator(json.loads(path.read_text(encoding="utf-8")))
    validator.validate(PAYLOAD)
    assert list(validator.iter_errors({**PAYLOAD, "target_duration_ms": 60000}))
    assert list(validator.iter_errors({**PAYLOAD, "budget_limit_minor": True}))


@pytest.mark.parametrize("url", ["sqlite:///data.db", "postgresql://localhost/db", "invalid"])
def test_rejects_non_psycopg_postgresql_configuration(url):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=url)


@pytest.mark.parametrize(
    "field,value",
    [
        ("provider_mode", "live"),
        ("live_providers_enabled", True),
        ("p1_features_enabled", True),
        ("app_env", "production"),
    ],
)
def test_unsupported_modes_fail_closed(field, value):
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None, database_url="postgresql+psycopg://localhost/test", **{field: value}
        )
