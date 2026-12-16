"""Plain types for publish lineage (ADR 0002). No entity class is imported here."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

__all__ = ["GapReason", "LineageGap"]


class GapReason(Enum):
    """Why part of a lineage is missing."""

    NO_PUBLISHER_AUTH = "no_publisher_auth"
    NO_SUBSCRIPTION = "no_subscription"
    NO_MATCH = "no_match"
    AMBIGUOUS_MATCH = "ambiguous_match"
    UNMODELED_TYPE = "unmodeled_type"
    REQUEST_REFUSED = "request_refused"
    INCOMPLETE_RESPONSE = "incomplete_response"
    SEARCH_LIMIT = "search_limit"
    ENTITY_NOT_LOADED = "entity_not_loaded"
    NOT_IN_LINEAGE = "not_in_lineage"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class LineageGap:
    """One thing a lineage trace skipped."""

    reason: GapReason
    entity_type: str
    entity_id: str
    detail: str

    def __str__(self) -> str:
        return f"{self.reason.value} {self.entity_type} {self.entity_id}: {self.detail}"

    def to_dict(self, return_snake_case: bool = False) -> dict[str, str]:
        """Serialize for a lineage payload."""
        return {
            "reason": self.reason.value,
            "entity_type" if return_snake_case else "entityType": self.entity_type,
            "entity_id" if return_snake_case else "entityId": self.entity_id,
            "detail": self.detail,
        }
