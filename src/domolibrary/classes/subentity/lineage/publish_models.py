"""Plain types for publish lineage (ADR 0002). No entity class is imported here."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, StrEnum

__all__ = [
    "GapReason",
    "LineageGap",
    "ManifestItem",
    "Origin",
    "PublishManifest",
    "PublisherMatch",
    "is_delivered_type",
    "normalise_type",
]


class Origin(StrEnum):
    """Where an entity's content comes from."""

    LOCAL = "local"
    PUBLISHED = "published"
    FEDERATED = "federated"
    UNKNOWN = "unknown"


def is_delivered_type(obj: dict) -> bool:
    """Whether a dataset or datasource payload has a federated type.

    Observed, unverified elsewhere: datasets delivered by publish and federated
    datasets both have type ``domo-federateddata``, so this is evidence of
    either and proof of neither.
    """
    return any(
        "federat" in (obj.get(key) or "").lower()
        for key in (
            "type",
            "dataType",
            "displayType",
            "providerType",
            "dataProviderType",
        )
    )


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


def normalise_type(content_type: str | None) -> str:
    """One spelling per type: the publish API says both DATASET and DATA_SOURCE."""
    content_type = (content_type or "").upper()
    return "DATA_SOURCE" if content_type == "DATASET" else content_type


@dataclass(frozen=True)
class ManifestItem:
    """One object a publication delivers to a subscriber."""

    content_type: str
    publisher_id: str
    subscriber_id: str | None
    """None when Domo does not say which subscriber object it became."""


@dataclass(frozen=True)
class PublishManifest:
    """Everything a publication delivers to one subscriber.

    Observed, unverified elsewhere: built from the publisher's association rows,
    which list the expanded content (cards on pages, their datasets, forms and
    more), unlike the publication's top-level ``children``.
    """

    publication_id: str
    subscriber_domain: str
    items: tuple[ManifestItem, ...]

    @classmethod
    def from_rows(
        cls, publication_id: str, subscriber_domain: str, rows: list[dict]
    ) -> PublishManifest:
        """Build from ``contentType``/``publisherObjectId``/``subscriberObjectId``."""
        items = tuple(
            ManifestItem(
                normalise_type(row["contentType"]),
                str(row["publisherObjectId"]),
                str(row.get("subscriberObjectId") or "") or None,
            )
            for row in rows
        )
        return cls(str(publication_id), subscriber_domain, items)

    def of_type(self, content_type: str) -> list[ManifestItem]:
        content_type = normalise_type(content_type)
        return [x for x in self.items if x.content_type == content_type]


@dataclass(frozen=True)
class PublisherMatch:
    """Which publisher object a subscriber object is a copy of, and how we know."""

    publisher_id: str | None
    """None when there is no match, or no proven one."""
    method: str
    """``domo_id`` or ``name``."""
    candidates: tuple[str, ...] = ()
    unread: tuple[str, ...] = ()
    """Manifest items whose name could not be read, so a name match is unproven."""

    def gap(
        self, entity_type: str, entity_id: str, publication_id: str
    ) -> LineageGap | None:
        """What to report when there is no match."""
        if self.publisher_id:
            return None
        if len(self.candidates) > 1:
            reason = GapReason.AMBIGUOUS_MATCH
            detail = (
                f"items {', '.join(self.candidates)} of publication "
                f"{publication_id} all match it"
            )
        elif self.unread:
            reason = GapReason.REQUEST_REFUSED
            detail = (
                f"names of items {', '.join(self.unread)} of publication "
                f"{publication_id} not read"
            )
        else:
            reason = GapReason.NO_MATCH
            detail = f"no item of publication {publication_id} matches it"
        return LineageGap(reason, entity_type, str(entity_id), detail)
