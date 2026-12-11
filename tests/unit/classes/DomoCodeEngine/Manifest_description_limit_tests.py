r"""Manifest guard for Domo's function-description length cap.

Pure-offline tests: they build a manifest from a Python string and never call
Domo, so unlike the rest of this directory they run without credentials.

The cap itself was measured by binary search against example-instance on
2026-08-29 (1024 creates, 1025 fails). It is asserted here at the exact
boundary so that if Domo ever moves the limit, the failure lands on this test
naming the constant, instead of on some unrelated package deploy that suddenly
returns an anonymous 400.
"""

import pytest

from domolibrary.classes.DomoCodeEngine.Manifest import (
    MAX_FUNCTION_DESCRIPTION_LEN,
    CodeEngineManifest,
)
from domolibrary.routes.codeengine.exceptions import CodeEngine_InvalidPackageError

TEMPLATE = 'def probe(x: str) -> dict:\n    """{doc}"""\n    return {{"x": x}}\n'


def _source(doc_len: int) -> str:
    return TEMPLATE.format(doc="a" * doc_len)


def test_description_at_the_limit_is_accepted():
    manifest = CodeEngineManifest.from_python_string(
        _source(MAX_FUNCTION_DESCRIPTION_LEN), accounts_mapping=[]
    )
    assert [fn.name for fn in manifest.functions] == ["probe"]


def test_description_one_over_the_limit_raises():
    with pytest.raises(CodeEngine_InvalidPackageError) as excinfo:
        CodeEngineManifest.from_python_string(
            _source(MAX_FUNCTION_DESCRIPTION_LEN + 1), accounts_mapping=[]
        )

    # The whole point of the guard is that the message names the function and
    # the overage, which Domo's own 400 does not.
    message = str(excinfo.value)
    assert "probe" in message
    assert str(MAX_FUNCTION_DESCRIPTION_LEN) in message


def test_read_path_does_not_enforce_the_write_side_cap():
    """validate=False must still parse a package whose docstring is over-long.

    `from_api` uses this path. Refusing to parse an existing package because of
    a constraint that only applies when writing would break inspection of it.
    """
    manifest = CodeEngineManifest.from_python_string(
        _source(MAX_FUNCTION_DESCRIPTION_LEN + 500),
        accounts_mapping=[],
        validate=False,
    )
    assert len(manifest.functions[0].description) == MAX_FUNCTION_DESCRIPTION_LEN + 500


def test_only_the_offending_function_is_named():
    """A short function alongside an over-long one must not be reported."""
    chatty = TEMPLATE.format(doc="b" * 2000).replace("def probe(", "def chatty(")
    source = _source(10) + "\n\n" + chatty

    with pytest.raises(CodeEngine_InvalidPackageError) as excinfo:
        CodeEngineManifest.from_python_string(source, accounts_mapping=[])

    message = str(excinfo.value)
    assert "chatty" in message
    assert "probe is" not in message
