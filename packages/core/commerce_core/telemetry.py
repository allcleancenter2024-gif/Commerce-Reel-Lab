"""Allow-listed event fields: no bodies, query strings, paths or credentials."""

import json
import logging

FIELDS = {
    "request_id",
    "method",
    "route",
    "status",
    "latency_ms",
    "job_id",
    "kind",
    "provider",
    "error_code",
}


def emit(event, **fields):
    logger = logging.getLogger("commerce.events")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    safe = {key: value for key, value in fields.items() if key in FIELDS}
    logger.info(json.dumps({"event": event, **safe}, ensure_ascii=False))
