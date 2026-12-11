"""Read-only G0 readiness and optional official OpenAI model-list access probe."""

import argparse
import http.client
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from commerce_core.provider_validation import load_trial
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def project_key():
    # Never consume an unrelated inherited OPENAI_API_KEY from the agent runtime.
    values = dotenv_values(ROOT / ".env", interpolate=False)
    value = (
        os.environ.get("CRL_G0_OPENAI_API_KEY")
        or values.get("CRL_G0_OPENAI_API_KEY")
        or values.get("OPENAI_API_KEY")
        or ""
    )
    return "" if "${" in value else value


def probe_openai(key, opener=None, expected_model=None):
    if not key:
        return {"status": "blocked", "code": "PROJECT_KEY_MISSING"}
    request = urllib.request.Request(
        "https://api.openai.com/v1/models",
        headers={"Authorization": "Bearer " + key, "Accept": "application/json"},
    )
    opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=10) as response:
            raw = response.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                return {"status": "failed", "code": "RESPONSE_TOO_LARGE"}
            result = json.loads(raw)
            if not isinstance(result, dict) or not isinstance(result.get("data"), list):
                return {"status": "failed", "code": "RESPONSE_INVALID"}
            if any(
                not isinstance(item, dict) or not isinstance(item.get("id"), str)
                for item in result["data"]
            ):
                return {"status": "failed", "code": "RESPONSE_INVALID"}
            if expected_model and expected_model not in {item["id"] for item in result["data"]}:
                return {"status": "failed", "code": "MODEL_NOT_ACCESSIBLE"}
            return {
                "status": "accessible",
                "model_count": len(result["data"]),
                "generation_executed": False,
            }
    except urllib.error.HTTPError as error:
        return {"status": "failed", "code": "HTTP_" + str(error.code), "retried": False}
    except (OSError, ValueError, http.client.HTTPException):
        return {"status": "failed", "code": "TRANSPORT_OR_RESPONSE_INVALID", "retried": False}


def readiness(*, probe=False, trial_path=None):
    configuration_error = None
    try:
        key = project_key()
    except (OSError, ValueError):
        key = ""
        configuration_error = "PROJECT_CONFIGURATION_UNREADABLE"
    plan = None
    try:
        plan, evidence = load_trial(trial_path or ROOT / ".local/g0/trial.json")
    except (OSError, ValueError):
        evidence = {"local_evidence_ready": False, "blockers": ["TRIAL_PLAN_MISSING_OR_INVALID"]}
    access = (
        probe_openai(key, expected_model=plan.model if plan else None)
        if probe
        else {"status": "not_probed"}
    )
    if configuration_error:
        access = {"status": "blocked", "code": configuration_error}
    return {
        "kind": "g0_readiness",
        "project_openai_key_present": bool(key),
        "openai_model_access": access,
        "trial_evidence": evidence,
        "ready_for_live_trial": bool(
            evidence["local_evidence_ready"] and key and access["status"] == "accessible"
        ),
        "live_application_enabled": False,
        "g0_passed": False,
        "note": "Readiness does not submit audio, enable an adapter, or pass G0",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe-openai", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--trial-plan", type=Path)
    args = parser.parse_args()
    report = readiness(probe=args.probe_openai, trial_path=args.trial_plan)
    content = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as output:
            output.write(content)
    print(content, end="")


if __name__ == "__main__":
    main()
