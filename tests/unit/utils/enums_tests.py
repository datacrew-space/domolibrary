"""Tests for enum utility functions."""

from __future__ import annotations

from enum import Enum

from domolibrary.utils import enums as dmue


class SampleEnum(Enum):
    """Test enum for utility function testing."""

    VALUE1 = "value1"
    VALUE2 = "value2"
    VALUE3 = "value3"


class TestNormalizeEnum:
    """Test suite for normalize_enum function."""

    def test_normalize_enum_with_enum(self):
        """Test normalize_enum with enum value."""
        result = dmue.normalize_enum(SampleEnum.VALUE1)
        assert result == "value1"

    def test_normalize_enum_with_string(self):
        """Test normalize_enum with string value."""
        result = dmue.normalize_enum("already_a_string")
        assert result == "already_a_string"

    def test_normalize_enum_with_int(self):
        """Test normalize_enum with non-enum, non-string value."""
        result = dmue.normalize_enum(42)
        assert result == 42


class TestNormalizeOptionalParts:
    """Test suite for normalize_optional_parts function."""

    def test_normalize_optional_parts_with_list_of_enums(self):
        """Test normalize_optional_parts with list of enum values."""
        parts = [SampleEnum.VALUE1, SampleEnum.VALUE2, SampleEnum.VALUE3]
        result = dmue.normalize_optional_parts(parts)
        assert result == "value1,value2,value3"

    def test_normalize_optional_parts_with_single_enum(self):
        """Test normalize_optional_parts with single enum in list."""
        parts = [SampleEnum.VALUE1]
        result = dmue.normalize_optional_parts(parts)
        assert result == "value1"

    def test_normalize_optional_parts_with_empty_list(self):
        """Test normalize_optional_parts with empty list."""
        parts: list[Enum] = []
        result = dmue.normalize_optional_parts(parts)
        assert result == ""

    def test_normalize_optional_parts_with_string(self):
        """Test normalize_optional_parts with comma-separated string."""
        parts = "value1,value2,value3"
        result = dmue.normalize_optional_parts(parts)
        assert result == "value1,value2,value3"

    def test_normalize_optional_parts_with_single_string(self):
        """Test normalize_optional_parts with single string value."""
        parts = "value1"
        result = dmue.normalize_optional_parts(parts)
        assert result == "value1"

    def test_normalize_optional_parts_with_empty_string(self):
        """Test normalize_optional_parts with empty string."""
        parts = ""
        result = dmue.normalize_optional_parts(parts)
        assert result == ""
