"""Regression: building a manifest from a Python file must parse the file."""

from domolibrary.classes.DomoAccount.account_credential import DomoAccountCredential
from domolibrary.classes.DomoCodeEngine.Manifest import CodeEngineManifest
from domolibrary.classes.DomoJupyter import Account as jupyter_account


def test_manifest_from_python_file_lists_functions(tmp_path):
    script = tmp_path / "script.py"
    script.write_text(
        "def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8"
    )

    manifest = CodeEngineManifest.from_python_file(str(script), [])

    assert [fn.name for fn in manifest.functions] == ["add"]


def test_jupyter_account_calls_methods_that_exist():
    for name in ("update_target_user_password", "regenerate_target_access_token"):
        assert hasattr(DomoAccountCredential, name)
    assert not hasattr(DomoAccountCredential, "set_target_user_password")
    assert jupyter_account.DACNoTargetUserError is not None
