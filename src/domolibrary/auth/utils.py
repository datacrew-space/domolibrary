"""Utility functions for authentication validation."""

from ..base.exceptions import AuthError
from ..utils.logging.colored_logger import LogDecoratorConfig, log_call
from ..utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor
from .full import DomoFullAuth
from .jupyter import DomoJupyterAuth


@log_call(
    level_name="auth",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
def test_is_full_auth(
    auth,
    function_name: str | None = None,
    debug_num_stacks_to_drop: int = 1,
) -> None:
    """Test that the provided object is a DomoFullAuth instance.

    This validation function ensures that the authentication object is of the
    correct type for functions that specifically require full authentication.

    Args:
        auth: The authentication object to validate
        function_name (str | None): Override function name for error reporting
        debug_num_stacks_to_drop (int): Number of stack frames to drop for debugging

    Raises:
        AuthError: If auth is not a DomoFullAuth instance
    """
    function_name = function_name or "test_is_full_auth"
    if not isinstance(auth, DomoFullAuth):
        raise AuthError(
            message=f"{function_name} requires DomoFullAuth authentication."
        )


@log_call(
    level_name="auth",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
def test_is_jupyter_auth(
    auth,
    required_auth_type_ls: list | None = None,
) -> None:
    """Test that the provided object is a valid Jupyter authentication instance.

    This validation function ensures that the authentication object is one of the
    accepted Jupyter authentication types for functions that specifically require
    Jupyter authentication capabilities.

    Args:
        auth: The authentication object to validate
        required_auth_type_ls (list | None): list of acceptable auth types.
            Defaults to [DomoJupyterFullAuth, DomoJupyterTokenAuth]

    Raises:
        AuthError: If auth is not one of the required Jupyter auth types
    """
    if required_auth_type_ls is None:
        if not isinstance(auth, DomoJupyterAuth):
            raise AuthError(
                message="test_is_jupyter_auth requires DomoJupyterFullAuth or DomoJupyterTokenAuth authentication, "
                f"got {type(auth).__name__}",
                function_name="test_is_jupyter_auth",
                domo_instance=getattr(auth, "domo_instance", None),
            )
        return

    if not any(isinstance(auth, t) for t in required_auth_type_ls):
        raise AuthError(
            message=f"test_is_jupyter_auth requires {[t.__name__ for t in required_auth_type_ls]} authentication, got {type(auth).__name__}",
            function_name="test_is_jupyter_auth",
            domo_instance=getattr(auth, "domo_instance", None),
        )
