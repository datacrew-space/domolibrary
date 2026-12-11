"""Skip the MCP server suite when the optional [mcp] extra isn't installed.

These tests depend on fastmcp/cryptography (the `mcp` optional-dependency group).
In environments that didn't install the extra, ignore the suite rather than
erroring at import time.
"""

import importlib.util

collect_ignore_glob: list[str] = []
if (
    importlib.util.find_spec("fastmcp") is None
    or importlib.util.find_spec("cryptography") is None
):
    collect_ignore_glob = ["test_*.py"]
