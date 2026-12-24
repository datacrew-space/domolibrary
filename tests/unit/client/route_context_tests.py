"""Unit tests for RouteContext.

Tests RouteContext.build_context() method and context merging behavior.
"""

import pytest

from domolibrary.client.context import RouteContext


@pytest.mark.unit
def test_build_context_from_scratch():
    """Test building context from individual parameters."""
    context = RouteContext.build_context(
        debug_api=True,
        parent_class="TestClass",
        log_level="DEBUG",
    )

    assert context.debug_api is True
    assert context.parent_class == "TestClass"
    assert context.log_level == "DEBUG"
    assert context.session is None
    assert context.reuse_session is True  # Default value


@pytest.mark.unit
def test_build_context_from_existing():
    """Test building context by merging with existing context."""
    existing = RouteContext(
        debug_api=True,
        parent_class="ExistingClass",
        session=None,
    )

    context = RouteContext.build_context(
        context=existing,
        debug_api=False,  # Override
        log_level="INFO",  # Add new field
    )

    assert context.debug_api is False  # Overridden
    assert context.parent_class == "ExistingClass"  # Preserved
    assert context.log_level == "INFO"  # Added
    # build_context returns a COPY — it never mutates the caller's context
    # (guards against session poisoning across shared contexts, issue #1464).
    assert context is not existing
    assert existing.debug_api is True  # original unchanged
    assert existing.log_level is None


@pytest.mark.unit
def test_build_context_none_values_preserved():
    """Test that None values in kwargs don't override existing values."""
    existing = RouteContext(
        debug_api=True,
        parent_class="TestClass",
    )

    context = RouteContext.build_context(
        context=existing,
        debug_api=None,  # None should not override
        parent_class=None,  # None should not override
    )

    assert context.debug_api is True  # Preserved (None didn't override)
    assert context.parent_class == "TestClass"  # Preserved (None didn't override)


@pytest.mark.unit
def test_build_context_false_values_set():
    """Test that False values explicitly override existing values."""
    existing = RouteContext(
        debug_api=True,
        reuse_session=True,
    )

    context = RouteContext.build_context(
        context=existing,
        debug_api=False,  # False should override
        reuse_session=False,  # False should override
    )

    assert context.debug_api is False  # Overridden
    assert context.reuse_session is False  # Overridden


@pytest.mark.unit
def test_build_context_defaults():
    """Test that default values are set correctly."""
    context = RouteContext.build_context()

    assert context.debug_api is False
    assert context.debug_num_stacks_to_drop == 1
    assert context.reuse_session is True
    assert context.invalidate_cache is False
    assert context.dry_run is False
    assert context.is_follow_redirects is True
    assert context.is_verify is False
    assert context.session is None
    assert context.parent_class is None
    assert context.log_level is None
    assert context.cache_config is None


@pytest.mark.unit
def test_build_context_all_fields():
    """Test building context with all fields set."""
    import httpx

    session = httpx.AsyncClient()
    cache_config = {"ttl": 3600}

    context = RouteContext.build_context(
        session=session,
        debug_api=True,
        debug_num_stacks_to_drop=3,
        parent_class="MyClass",
        log_level="WARNING",
        dry_run=True,
        is_follow_redirects=False,
        reuse_session=False,
        invalidate_cache=True,
        is_verify=True,
        cache_config=cache_config,
    )

    assert context.session is session
    assert context.debug_api is True
    assert context.debug_num_stacks_to_drop == 3
    assert context.parent_class == "MyClass"
    assert context.log_level == "WARNING"
    assert context.dry_run is True
    assert context.is_follow_redirects is False
    assert context.reuse_session is False
    assert context.invalidate_cache is True
    assert context.is_verify is True
    assert context.cache_config == cache_config


@pytest.mark.unit
def test_build_context_unknown_kwargs_ignored():
    """Test that unknown kwargs are ignored (no error raised)."""
    context = RouteContext.build_context(
        debug_api=True,
        unknown_field="should_be_ignored",  # Not a RouteContext field
    )

    assert context.debug_api is True
    assert not hasattr(context, "unknown_field")


@pytest.mark.unit
def test_build_context_empty_kwargs():
    """Test building context with no kwargs (uses defaults)."""
    context = RouteContext.build_context()

    assert isinstance(context, RouteContext)
    assert context.debug_api is False
    assert context.reuse_session is True


@pytest.mark.unit
def test_build_context_merge_partial():
    """Test merging partial updates into existing context."""
    existing = RouteContext(
        debug_api=True,
        parent_class="OriginalClass",
        reuse_session=True,
        log_level="DEBUG",
    )

    context = RouteContext.build_context(
        context=existing,
        parent_class="UpdatedClass",  # Only update this field
    )

    assert context.debug_api is True  # Preserved
    assert context.parent_class == "UpdatedClass"  # Updated
    assert context.reuse_session is True  # Preserved
    assert context.log_level == "DEBUG"  # Preserved
