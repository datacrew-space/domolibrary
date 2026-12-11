# domolibrary

Async Python SDK for the Domo platform APIs: datasets and streams, pages and
cards (with lineage tracing), dataflows, accounts, groups, users, CodeEngine
packages, App Studio apps, sandboxes, publications, Buzz, Jupyter workspaces,
Workflows and semantic models.

This is a community library. It is not an official Domo product, and it calls
many APIs that Domo does not document.

## 5.0.0 is a rewrite

Version 5.0.0 is a rewrite with **breaking changes from 4.x**. Treat it as a new
library that kept its name:

- Python 3.13 or newer is required (4.x supported older versions).
- Module paths, class names and function signatures changed. For example, the
  auth classes now live in `domolibrary.auth`.
- There is no compatibility layer for 4.x code.

If your scripts depend on 4.x, keep them pinned below 5 until you have ported
them.

## Install

Python 3.13 or newer. Until the packages are on PyPI, install from GitHub with
[uv](https://docs.astral.sh/uv/):

```bash
uv add "cl @ git+https://github.com/datacrew-space/crew-logger@85291f8713ac6881b35c950020ef504f276d28f7" \
       "domolibrary @ git+https://github.com/datacrew-space/domolibrary"
```

**`cl` on PyPI is an unrelated project.** The logger domolibrary needs is
[crew-logger](https://github.com/datacrew-space/crew-logger), whose import and
distribution name is `cl` at the commit pinned below. Always install it from
GitHub, at that commit: later commits renamed the package to `crew_logger`, which
this release does not import yet. With pip:

```bash
pip install "cl @ git+https://github.com/datacrew-space/crew-logger@85291f8713ac6881b35c950020ef504f276d28f7"
pip install "domolibrary @ git+https://github.com/datacrew-space/domolibrary"
```

## Quickstart

```python
import asyncio
import os

from domolibrary.auth.token import DomoTokenAuth
from domolibrary.classes.DomoDataset.core import DomoDataset


async def main():
    auth = DomoTokenAuth(
        domo_instance=os.environ["DOMO_INSTANCE"],  # "mycompany" for mycompany.domo.com
        domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
    )
    ds = await DomoDataset.get_by_id(auth, "your-dataset-id")
    print(ds.name)


asyncio.run(main())
```

`DomoTokenAuth` takes an access token from *Admin > Authentication > Access
tokens*. `DomoFullAuth` (username and password), `DomoDeveloperAuth` (OAuth
client credentials) and Jupyter workspace variants cover the other cases. See
[Authenticating to Domo](apidocs/guides/authenticating-to-domo.md).

Never put a token in code or commit it.

## Optional extras

| Extra | Adds |
|---|---|
| `mcp` | A local [MCP server](apidocs/about/mcp-server.md) exposing a few Domo tools to AI apps |
| `analysis` | The script analyzer, which recommends Magic ETL steps for a Python script |

## Logging

domolibrary logs through crew-logger. See [logging](docs/usage_guides/logging.md).

## Development

```bash
git clone https://github.com/datacrew-space/domolibrary.git
cd domolibrary
uv sync --locked --extra mcp --extra analysis
uv run pytest tests -m "not integration"
uv run ruff check .
uv run ruff format --check .
```

Tests marked `integration` call a real Domo instance; see
[tests/integration](tests/integration/README.md).

API reference docs are built from the source:

```bash
uv sync --group docs --extra mcp --extra analysis
uv run mkdocs serve
```

See also [CODING_STANDARDS.md](CODING_STANDARDS.md), [GLOSSARY.md](GLOSSARY.md)
and [SECURITY.md](SECURITY.md).

## License

Apache-2.0. See [LICENSE](LICENSE).
