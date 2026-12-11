"""Domo stream configuration mappings."""

from dataclasses import dataclass, field

from ._base import StreamConfig_Base, register_stream_config

__all__ = [
    "DatasetCopy_StreamConfig",
    "DomoCSV_StreamConfig",
]


# ============================================================================
# Typed Stream Config Classes
# ============================================================================


@register_stream_config("dataset-copy")
@dataclass
class DatasetCopy_StreamConfig(StreamConfig_Base):
    """Dataset copy stream configuration (typed)."""

    data_provider_type: str = "dataset-copy"

    dataset_id: str = None

    _field_map: dict = field(
        default_factory=lambda: {
            "datasourceUrl": "dataset_id",
        },
        repr=False,
        init=False,
    )

    _fields_for_export: list[str] = field(
        default_factory=lambda: ["dataset_id"],
        repr=False,
        init=False,
    )


@register_stream_config("domo-csv")
@dataclass
class DomoCSV_StreamConfig(StreamConfig_Base):
    """Domo CSV stream configuration (typed)."""

    data_provider_type: str = "domo-csv"

    url: str = None

    _field_map: dict = field(
        default_factory=lambda: {
            "datasourceUrl": "url",
        },
        repr=False,
        init=False,
    )

    _fields_for_export: list[str] = field(
        default_factory=lambda: ["url"],
        repr=False,
        init=False,
    )
