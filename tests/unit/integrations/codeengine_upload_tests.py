"""Tests for CodeEngine upload functionality and manifest generation.

This module tests the CodeEngine manifest creation and upload_package_version route.

Integration tests require:
- DOMO_INSTANCE: Your Domo instance name
- DOMO_ACCESS_TOKEN: A valid Domo access token

Unit tests can be run without API credentials.

Example usage:
    # Run all tests
    pytest tests/test_codeengine_upload.py -v

    # Run only unit tests (no API required)
    pytest tests/test_codeengine_upload.py -v -m "not integration"

    # Run integration tests (requires credentials)
    pytest tests/test_codeengine_upload.py -v -m integration
"""

import os

import pytest
from dotenv import load_dotenv

from domolibrary.auth.token import DomoTokenAuth
from domolibrary.base.exceptions import DomoError
from domolibrary.classes.DomoCodeEngine.CodeEngine import DomoCodeEngine_Package
from domolibrary.classes.DomoCodeEngine.Manifest import CodeEngineManifest
from domolibrary.classes.DomoCodeEngine.upload import upload_package_version
from domolibrary.routes.codeengine.exceptions import CodeEngine_CRUD_Error

load_dotenv()


# Test code samples
SIMPLE_FUNCTION_CODE = '''
def hello(name: str) -> str:
    """Say hello to someone."""
    return f"Hello, {name}!"
'''

COMPLEX_FUNCTION_CODE = '''
def process_data(input_data: list, limit: int = 100, include_metadata: bool = True) -> dict:
    """Process input data with optional parameters.

    Args:
        input_data: List of items to process
        limit: Maximum items to process (default 100)
        include_metadata: Whether to include processing metadata

    Returns:
        Dictionary with processed results
    """
    result = {"items": input_data[:limit]}
    if include_metadata:
        result["count"] = len(result["items"])
        result["limit"] = limit
    return result


def _private_helper(x: int) -> int:
    """A private helper function."""
    return x * 2
'''

MULTI_FUNCTION_CODE = '''
def main_handler(request: dict) -> dict:
    """Main entry point for the package."""
    action = request.get("action", "default")
    if action == "process":
        return process_items(request.get("items", []))
    return {"status": "ok", "action": action}


def process_items(items: list) -> dict:
    """Process a list of items."""
    return {"processed": len(items), "items": items}


def validate_input(data: dict) -> bool:
    """Validate input data."""
    return "action" in data
'''


class TestCodeEngineManifestParsing:
    """Unit tests for manifest parsing (no API required)."""

    def test_simple_function_parsing(self):
        """Test parsing a simple function with type hints."""
        manifest = CodeEngineManifest.from_python_string(
            python_str=SIMPLE_FUNCTION_CODE,
            accounts_mapping=[],
        )

        assert len(manifest.functions) == 1
        fn = manifest.functions[0]

        assert fn.name == "hello"
        assert fn.display_name == "Hello"
        assert "Say hello" in fn.description
        assert len(fn.input_args) == 1
        assert fn.input_args[0].name == "name"
        assert fn.has_return is True

    def test_complex_function_parsing(self):
        """Test parsing a function with multiple parameters and defaults."""
        manifest = CodeEngineManifest.from_python_string(
            python_str=COMPLEX_FUNCTION_CODE,
            accounts_mapping=[],
        )

        # Should find both public and private functions
        assert len(manifest.functions) == 2

        # Find the public function
        process_fn = next(fn for fn in manifest.functions if fn.name == "process_data")
        assert process_fn is not None
        assert len(process_fn.input_args) == 3

        # Check parameter parsing
        args_by_name = {arg.name: arg for arg in process_fn.input_args}
        assert "input_data" in args_by_name
        assert "limit" in args_by_name
        assert "include_metadata" in args_by_name

        # Check default values
        assert args_by_name["limit"].default_value == 100
        assert args_by_name["include_metadata"].default_value is True

        # Find the private function
        private_fn = next(
            fn for fn in manifest.functions if fn.name == "_private_helper"
        )
        assert private_fn.is_private is True

    def test_multi_function_parsing(self):
        """Test parsing multiple functions."""
        manifest = CodeEngineManifest.from_python_string(
            python_str=MULTI_FUNCTION_CODE,
            accounts_mapping=[],
        )

        assert len(manifest.functions) == 3
        func_names = {fn.name for fn in manifest.functions}
        assert func_names == {"main_handler", "process_items", "validate_input"}

    def test_accounts_mapping(self):
        """Test that accounts mapping is included in manifest configuration."""
        accounts = [
            {"accountId": 123, "alias": "my_account"},
            {"accountId": 456, "alias": "another_account"},
        ]

        manifest = CodeEngineManifest.from_python_string(
            python_str=SIMPLE_FUNCTION_CODE,
            accounts_mapping=accounts,
        )

        assert manifest.configuration["accountsMapping"] == accounts

    def test_manifest_to_dict(self):
        """Test that manifest can be converted to dictionary."""
        manifest = CodeEngineManifest.from_python_string(
            python_str=SIMPLE_FUNCTION_CODE,
            accounts_mapping=[],
        )

        manifest_dict = manifest.to_dict()

        assert "functions" in manifest_dict
        assert "configuration" in manifest_dict
        assert len(manifest_dict["functions"]) == 1

        fn_dict = manifest_dict["functions"][0]
        assert fn_dict["name"] == "hello"
        assert "inputs" in fn_dict
        assert "output" in fn_dict

    def test_function_to_dict_format(self):
        """Test that function to_dict matches expected CodeEngine format."""
        manifest = CodeEngineManifest.from_python_string(
            python_str=SIMPLE_FUNCTION_CODE,
            accounts_mapping=[],
        )

        fn = manifest.functions[0]
        fn_dict = fn.to_dict()

        # Check required fields for CodeEngine
        assert "name" in fn_dict
        assert "displayName" in fn_dict
        assert "description" in fn_dict
        assert "isPrivate" in fn_dict
        assert "inputs" in fn_dict
        assert "output" in fn_dict

        # Check input format
        assert len(fn_dict["inputs"]) == 1
        input_param = fn_dict["inputs"][0]
        assert "name" in input_param
        assert "type" in input_param
        assert "nullable" in input_param


class TestCodeEngineManifestCreation:
    """Unit tests for CodeEngine manifest creation (mocked auth, no API).

    Tests use DomoCodeEngine_Package._create_manifest_from_code() for
    creating manifests from Python code.
    """

    def test_create_manifest_basic(self):
        """Test _create_manifest_from_code with basic code."""
        manifest = DomoCodeEngine_Package._create_manifest_from_code(
            code=SIMPLE_FUNCTION_CODE,
        )

        assert isinstance(manifest, CodeEngineManifest)
        assert len(manifest.functions) == 1
        assert manifest.functions[0].name == "hello"

    def test_create_manifest_with_metadata(self):
        """Test _create_manifest_from_code with metadata overrides."""
        metadata = {
            "runtime": "PYTHON_3_11",
            "accountsMapping": [{"accountId": 99, "alias": "test_account"}],
        }

        manifest = DomoCodeEngine_Package._create_manifest_from_code(
            code=SIMPLE_FUNCTION_CODE,
            metadata=metadata,
        )

        assert manifest.configuration["runtime"] == "PYTHON_3_11"
        assert len(manifest.configuration["accountsMapping"]) == 1

    def test_create_manifest_handler_reordering(self):
        """Test that specifying handler_name reorders functions."""
        # Default order - main_handler should be first in code
        manifest_default = DomoCodeEngine_Package._create_manifest_from_code(
            code=MULTI_FUNCTION_CODE
        )
        assert manifest_default.functions[0].name == "main_handler"

        # Specify different handler
        manifest_custom = DomoCodeEngine_Package._create_manifest_from_code(
            code=MULTI_FUNCTION_CODE,
            handler_name="validate_input",
        )
        assert manifest_custom.functions[0].name == "validate_input"

    def test_default_runtime(self):
        """Test that default runtime is Python 3.13."""
        manifest = DomoCodeEngine_Package._create_manifest_from_code(
            code=SIMPLE_FUNCTION_CODE
        )

        assert manifest.configuration["runtime"] == "PYTHON_3_13"


class TestUploadPackageVersionValidation:
    """Unit tests for upload_package_version input validation."""

    @pytest.fixture
    def mock_auth(self):
        """Create a mock auth for testing."""
        return DomoTokenAuth(
            domo_instance="test-instance",
            domo_access_token="test-token",
        )

    @pytest.mark.asyncio
    async def test_missing_package_id_raises_error(self, mock_auth):
        """Test that missing package_id raises CodeEngine_CRUD_Error."""
        with pytest.raises(CodeEngine_CRUD_Error) as exc_info:
            await upload_package_version(
                auth=mock_auth,
                package_id="",
                code=SIMPLE_FUNCTION_CODE,
            )

        assert "package_id is required" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_empty_code_raises_error(self, mock_auth):
        """Test that empty code raises CodeEngine_CRUD_Error."""
        with pytest.raises(CodeEngine_CRUD_Error) as exc_info:
            await upload_package_version(
                auth=mock_auth,
                package_id="test-package-id",
                code="",
            )

        assert "code is required" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_whitespace_only_code_raises_error(self, mock_auth):
        """Test that whitespace-only code raises CodeEngine_CRUD_Error."""
        with pytest.raises(CodeEngine_CRUD_Error) as exc_info:
            await upload_package_version(
                auth=mock_auth,
                package_id="test-package-id",
                code="   \n\t  ",
            )

        assert "code is required" in str(exc_info.value)


@pytest.mark.integration
@pytest.mark.skipif(
    not os.environ.get("DOMO_INSTANCE") or not os.environ.get("DOMO_ACCESS_TOKEN"),
    reason="Integration tests require DOMO_INSTANCE and DOMO_ACCESS_TOKEN environment variables",
)
class TestCodeEngineIntegration:
    """Integration tests requiring real API access.

    These tests require:
    - DOMO_INSTANCE environment variable
    - DOMO_ACCESS_TOKEN environment variable
    - TEST_CODEENGINE_PACKAGE_ID environment variable (optional)
    """

    @pytest.fixture
    def token_auth(self):
        """Create real token auth for integration tests."""
        return DomoTokenAuth(
            domo_instance=os.environ["DOMO_INSTANCE"],
            domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
        )

    @pytest.mark.asyncio
    async def test_get_package_and_compare_manifest(self, token_auth):
        """Test fetching a package and comparing generated manifest.

        This test:
        1. Fetches an existing CodeEngine package
        2. Generates a manifest from its code
        3. Compares the generated manifest to the original

        Set TEST_CODEENGINE_PACKAGE_ID to test with a specific package.
        """
        from domolibrary.classes.DomoCodeEngine.CodeEngine import DomoCodeEngine_Package

        package_id = os.environ.get(
            "TEST_CODEENGINE_PACKAGE_ID",
            "688afd22-6830-4a5f-be0c-9a62d1c19ed0",  # Default to sandbox-instance package
        )

        try:
            # Get the package
            package = await DomoCodeEngine_Package.get_by_id(
                auth=token_auth,
                package_id=package_id,
            )

            # Get the current version with code
            version = await package.get_current_version()

            if not version.code:
                pytest.skip("Package version has no code")

            # Generate manifest from code using new method
            generated_manifest = DomoCodeEngine_Package._create_manifest_from_code(
                code=version.code
            )

            # Compare function names
            if version.Manifest:
                original_func_names = {fn.name for fn in version.Manifest.functions}
                generated_func_names = {fn.name for fn in generated_manifest.functions}

                # Generated should contain at least the original functions
                assert generated_func_names >= original_func_names, (
                    f"Missing functions: {original_func_names - generated_func_names}"
                )

        except DomoError as e:
            # Skip if package not found (expected for default test ID)
            if "not found" in str(e).lower() or "404" in str(e):
                pytest.skip(f"Test package not accessible: {e}")
            raise
