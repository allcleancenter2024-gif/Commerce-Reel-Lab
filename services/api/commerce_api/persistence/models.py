"""Compatibility exports; model ownership is in commerce_core."""

from commerce_core.models import (
    SCHEMA_REVISION,
    Asset,
    AuditEvent,
    Base,
    Claim,
    CostEntry,
    Job,
    Outbox,
    Product,
    Project,
    User,
)

__all__ = [
    "SCHEMA_REVISION",
    "Asset",
    "AuditEvent",
    "Base",
    "Claim",
    "CostEntry",
    "Job",
    "Outbox",
    "Product",
    "Project",
    "User",
]
