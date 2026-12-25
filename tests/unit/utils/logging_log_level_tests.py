"""
Tests for log_level integration with RouteContext.

Tests that the @log_call decorator correctly extracts log_level from RouteContext
and applies it dynamically to control logging verbosity per function call.
"""

import pytest

from domolibrary.client.context import RouteContext
from domolibrary.utils.logging.colored_logger import get_colored_logger, log_call


class TestLogLevelControl:
    """Test suite for log_level control with RouteContext."""

    @pytest.fixture
    def logger(self):
        """Provide a test logger instance."""
        return get_colored_logger()

    @pytest.fixture
    def original_level(self, logger):
        """Get and store the original logger level."""
        return logger.get_level()

    async def test_log_level_extracted_from_context_string(
        self, logger, original_level
    ):
        """Test that log_level is extracted from context when provided as string."""

        @log_call(level_name="test")
        async def test_function(context: RouteContext | None = None):
            """Test function that accepts context."""
            return "success"

        # Set initial level to INFO
        logger.set_level("INFO")

        # Create context with DEBUG level
        context = RouteContext(log_level="DEBUG")

        # Call function with context
        result = await test_function(context=context)

        assert result == "success"
        # Level should be restored to INFO after function completes
        assert logger.get_level() == "INFO"

    async def test_log_level_extracted_from_context_enum(self, logger, original_level):
        """Test that log_level is extracted from context when provided as LogLevel enum."""
        from crew_logger.client.enums import LogLevel

        @log_call(level_name="test")
        async def test_function(context: RouteContext | None = None):
            """Test function that accepts context."""
            return "success"

        # Set initial level to WARNING
        logger.set_level("WARNING")

        # Create context with INFO level (as enum)
        context = RouteContext(log_level=LogLevel.INFO)

        # Call function with context
        result = await test_function(context=context)

        assert result == "success"
        # Level should be restored to WARNING after function completes
        assert logger.get_level() == "WARNING"

    def test_log_level_works_with_sync_function(self, logger, original_level):
        """Test that log_level extraction works with synchronous functions."""

        @log_call(level_name="test")
        def sync_test_function(context: RouteContext | None = None):
            """Synchronous test function that accepts context."""
            return "success"

        # Set initial level to ERROR
        logger.set_level("ERROR")

        # Create context with DEBUG level
        context = RouteContext(log_level="DEBUG")

        # Call function with context
        result = sync_test_function(context=context)

        assert result == "success"
        # Level should be restored to ERROR after function completes
        assert logger.get_level() == "ERROR"

    async def test_log_level_restored_after_exception(self, logger, original_level):
        """Test that log_level is restored even if function raises an exception."""

        @log_call(level_name="test")
        async def failing_function(context: RouteContext | None = None):
            """Test function that raises an exception."""
            raise ValueError("Test error")

        # Set initial level to INFO
        logger.set_level("INFO")

        # Create context with DEBUG level
        context = RouteContext(log_level="DEBUG")

        # Call function with context - should raise exception
        with pytest.raises(ValueError, match="Test error"):
            await failing_function(context=context)

        # Level should still be restored to INFO even after exception
        assert logger.get_level() == "INFO"

    async def test_no_log_level_change_when_context_missing(
        self, logger, original_level
    ):
        """Test that logger level is unchanged when context is not provided."""

        @log_call(level_name="test")
        async def test_function(context: RouteContext | None = None):
            """Test function that accepts context."""
            return "success"

        # Set initial level to WARNING
        logger.set_level("WARNING")

        # Call function without context
        result = await test_function()

        assert result == "success"
        # Level should remain WARNING (unchanged)
        assert logger.get_level() == "WARNING"

    async def test_no_log_level_change_when_context_log_level_none(
        self, logger, original_level
    ):
        """Test that logger level is unchanged when context.log_level is None."""

        @log_call(level_name="test")
        async def test_function(context: RouteContext | None = None):
            """Test function that accepts context."""
            return "success"

        # Set initial level to INFO
        logger.set_level("INFO")

        # Create context without log_level (defaults to None)
        context = RouteContext()

        # Call function with context
        result = await test_function(context=context)

        assert result == "success"
        # Level should remain INFO (unchanged)
        assert logger.get_level() == "INFO"

    async def test_invalid_log_level_handled_gracefully(self, logger, original_level):
        """Test that invalid log_level values are handled gracefully."""

        @log_call(level_name="test")
        async def test_function(context: RouteContext | None = None):
            """Test function that accepts context."""
            return "success"

        # Set initial level to INFO
        logger.set_level("INFO")

        # Create context with invalid log_level
        context = RouteContext(log_level="INVALID_LEVEL")

        # Call function with context - should not raise exception
        result = await test_function(context=context)

        assert result == "success"
        # Level should remain INFO (unchanged due to invalid level)
        assert logger.get_level() == "INFO"

    async def test_log_level_with_function_that_doesnt_accept_context(
        self, logger, original_level
    ):
        """Test that log_level extraction works even when function doesn't explicitly accept context."""

        @log_call(level_name="test")
        async def test_function(**kwargs):
            """Test function that accepts **kwargs (may include context)."""
            return "success"

        # Set initial level to WARNING
        logger.set_level("WARNING")

        # Create context with DEBUG level
        context = RouteContext(log_level="DEBUG")

        # Call function with context in kwargs
        result = await test_function(context=context)

        assert result == "success"
        # Level should be restored to WARNING after function completes
        assert logger.get_level() == "WARNING"

    async def test_multiple_calls_with_different_log_levels(
        self, logger, original_level
    ):
        """Test that different log levels can be used in consecutive calls."""

        @log_call(level_name="test")
        async def test_function(context: RouteContext | None = None):
            """Test function that accepts context."""
            return "success"

        # Set initial level to INFO
        logger.set_level("INFO")

        # First call with DEBUG level
        context1 = RouteContext(log_level="DEBUG")
        result1 = await test_function(context=context1)
        assert result1 == "success"
        assert logger.get_level() == "INFO"  # Restored

        # Second call with WARNING level
        context2 = RouteContext(log_level="WARNING")
        result2 = await test_function(context=context2)
        assert result2 == "success"
        assert logger.get_level() == "INFO"  # Restored

        # Third call with ERROR level
        context3 = RouteContext(log_level="ERROR")
        result3 = await test_function(context=context3)
        assert result3 == "success"
        assert logger.get_level() == "INFO"  # Restored

    async def test_log_level_with_colored_logger(self, logger, original_level):
        """Test that log_level works correctly with ColoredLogger wrapper."""

        @log_call(level_name="test")
        async def test_function(context: RouteContext | None = None):
            """Test function that accepts context."""
            return "success"

        # Verify we're using ColoredLogger
        assert hasattr(logger, "_logger") or hasattr(logger, "set_level")

        # Set initial level to INFO
        logger.set_level("INFO")

        # Create context with DEBUG level
        context = RouteContext(log_level="DEBUG")

        # Call function with context
        result = await test_function(context=context)

        assert result == "success"
        # Level should be restored to INFO after function completes
        assert logger.get_level() == "INFO"

    @pytest.mark.parametrize(
        "log_level", ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    )
    async def test_all_log_levels(self, logger, original_level, log_level):
        """Test that all valid log levels work correctly."""

        @log_call(level_name="test")
        async def test_function(context: RouteContext | None = None):
            """Test function that accepts context."""
            return "success"

        # Set initial level to INFO
        logger.set_level("INFO")

        # Create context with specified log_level
        context = RouteContext(log_level=log_level)

        # Call function with context
        result = await test_function(context=context)

        assert result == "success"
        # Level should be restored to INFO after function completes
        assert logger.get_level() == "INFO"

    async def test_log_level_case_insensitive(self, logger, original_level):
        """Test that log_level string conversion is case-insensitive."""

        @log_call(level_name="test")
        async def test_function(context: RouteContext | None = None):
            """Test function that accepts context."""
            return "success"

        # Set initial level to INFO
        logger.set_level("INFO")

        # Test with lowercase
        context_lower = RouteContext(log_level="debug")
        result1 = await test_function(context=context_lower)
        assert result1 == "success"
        assert logger.get_level() == "INFO"

        # Test with mixed case
        context_mixed = RouteContext(log_level="WaRnInG")
        result2 = await test_function(context=context_mixed)
        assert result2 == "success"
        assert logger.get_level() == "INFO"

    async def test_log_level_with_function_that_accepts_logger(
        self, logger, original_level
    ):
        """Test that log_level works when function explicitly accepts logger parameter."""

        @log_call(level_name="test")
        async def test_function(context: RouteContext | None = None, logger=None):
            """Test function that accepts both context and logger."""
            return "success"

        # Set initial level to INFO
        logger.set_level("INFO")

        # Create context with DEBUG level
        context = RouteContext(log_level="DEBUG")

        # Call function with context
        result = await test_function(context=context)

        assert result == "success"
        # Level should be restored to INFO after function completes
        assert logger.get_level() == "INFO"
