import io
import json
import urllib.error

from scripts.provider_preflight import probe_openai


class Reply:
    def __init__(self, value):
        self.value = value

    def open(self, request, timeout):
        assert request.full_url == "https://api.openai.com/v1/models"
        assert timeout == 10
        if isinstance(self.value, Exception):
            raise self.value
        return io.BytesIO(self.value)


def test_probe_does_not_submit_generation_or_expose_key():
    result = probe_openai("secret", Reply(b'{"data":[{"id":"test"}]}'))
    assert result == {"status": "accessible", "model_count": 1, "generation_executed": False}
    assert "secret" not in json.dumps(result)
    assert probe_openai("")["code"] == "PROJECT_KEY_MISSING"


def test_probe_never_retries_authentication_and_suppresses_error_body():
    error = urllib.error.HTTPError("https://api.openai.com/v1/models", 401, "secret", {}, None)
    result = probe_openai("secret", Reply(error))
    assert result["code"] == "HTTP_401" and result["retried"] is False
    assert "secret" not in json.dumps(result)
    assert probe_openai("secret", Reply(b"[]"))["code"] == "RESPONSE_INVALID"


def test_unrelated_inherited_key_is_not_consumed(monkeypatch, tmp_path):
    from scripts import provider_preflight

    monkeypatch.setattr(provider_preflight, "ROOT", tmp_path)
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated-agent-key")
    monkeypatch.delenv("CRL_G0_OPENAI_API_KEY", raising=False)
    assert provider_preflight.project_key() == ""
    monkeypatch.setenv("CRL_G0_OPENAI_API_KEY", "project-test-key")
    assert provider_preflight.project_key() == "project-test-key"


def test_expected_model_must_actually_be_listed():
    result = probe_openai("secret", Reply(b'{"data":[{"id":"other"}]}'), expected_model="requested")
    assert result["code"] == "MODEL_NOT_ACCESSIBLE"


def test_project_dotenv_cannot_expand_unrelated_inherited_secret(monkeypatch, tmp_path):
    from scripts import provider_preflight

    monkeypatch.setattr(provider_preflight, "ROOT", tmp_path)
    monkeypatch.delenv("CRL_G0_OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated-secret")
    (tmp_path / ".env").write_text("OPENAI_API_KEY=${OPENAI_API_KEY}\n")
    assert provider_preflight.project_key() == ""


def test_unreadable_project_settings_are_a_blocked_state(monkeypatch):
    from scripts import provider_preflight

    def denied():
        raise PermissionError("private path")

    monkeypatch.setattr(provider_preflight, "project_key", denied)
    result = provider_preflight.readiness()
    assert result["openai_model_access"]["code"] == "PROJECT_CONFIGURATION_UNREADABLE"
    assert result["ready_for_live_trial"] is False
