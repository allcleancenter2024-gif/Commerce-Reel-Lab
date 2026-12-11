from dataclasses import dataclass
from typing import Protocol


class SubmissionUnknown(Exception):
    pass


class Rejected(Exception):
    def __init__(self, code: int):
        self.code = code


@dataclass(frozen=True)
class ProviderResult:
    result: dict
    actual_cost: int


class Provider(Protocol):
    def capabilities(self) -> dict: ...
    def estimate(self, request: dict) -> int: ...
    def submit(self, request: dict, attempt: int) -> str: ...
    def poll(self, operation_id: str, request: dict) -> ProviderResult: ...
    def cancel(self, operation_id: str) -> int: ...
    def normalize(self, result: dict) -> dict: ...
    def healthcheck(self) -> bool: ...


class MockProvider:
    """Probe-only simulator. Never produces or approves media or factual claims."""

    def capabilities(self):
        return {"provider_probe": True, "render": False, "live": False}

    def estimate(self, request):
        return request["cost_minor"]

    def submit(self, request, attempt):
        scenario = request["scenario"]
        if scenario == "response_lost":
            raise SubmissionUnknown()
        if scenario == "reject_400":
            raise Rejected(400)
        if scenario in {"retry_429", "retry_503"} and attempt < 3:
            raise Rejected(429 if scenario == "retry_429" else 503)
        return "mock:" + request["operation_key"]

    def poll(self, operation_id, request):
        return ProviderResult(
            result={"mock": True, "kind": "provider_probe", "operation_id": operation_id},
            actual_cost=request["cost_minor"],
        )

    def cancel(self, operation_id):
        return 0

    def normalize(self, result):
        if result.get("mock") is not True or result.get("kind") != "provider_probe":
            raise ValueError("Invalid mock probe result")
        return result

    def healthcheck(self):
        return True
