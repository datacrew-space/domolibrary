# domolibrary

Async Python SDK for the Domo platform APIs: datasets and streams, pages and
cards (with lineage tracing), dataflows, accounts, groups, users, CodeEngine
packages, App Studio apps, sandboxes, publications, Buzz, Jupyter workspaces,
Workflows and semantic models.

This is a community library. It is not an official Domo product, and it calls
many APIs that Domo does not document.

## Documentation

The documentation is at [domolibrary.datacrew.space](https://domolibrary.datacrew.space):

- [Home](https://domolibrary.datacrew.space/)
- [Install](https://domolibrary.datacrew.space/getting-started/install/)
- [Authenticating to Domo](https://domolibrary.datacrew.space/guides/authenticating-to-domo/)
- [Changelog](https://domolibrary.datacrew.space/about/changelog/)
- [Using an AI agent and reporting bugs](https://domolibrary.datacrew.space/guides/ai-agents/)

## 5.0.0 is a rewrite

Version 5.0.0 has **breaking changes from 4.x**. Treat it as a new library that
kept its name:

- Python 3.13 or newer is required.
- Module paths, class names and function signatures changed. For example, the
  auth classes now live in `domolibrary.auth`.
- There is no compatibility layer for 4.x code.

If your scripts depend on 4.x, keep them on `domolibrary<5` until you have ported
them. The [changelog](https://domolibrary.datacrew.space/about/changelog/) says how to move.

## Install

Python 3.13 or newer. With [uv](https://docs.astral.sh/uv/):

```bash
uv add domolibrary
```

With pip:

```bash
pip install domolibrary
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
[Authenticating to Domo](https://domolibrary.datacrew.space/guides/authenticating-to-domo/).

Never put a token in code or commit it.

## Optional extras

```bash
uv add "domolibrary[analysis,mcp]"
pip install "domolibrary[analysis,mcp]"
```

| Extra | Adds |
|---|---|
| `mcp` | A local [MCP server](https://domolibrary.datacrew.space/about/mcp-server/) exposing a few Domo tools to AI apps |
| `analysis` | The script analyzer, which recommends Magic ETL steps for a Python script |

## Logging

domolibrary logs through crew-logger. See [logging](https://github.com/datacrew-space/domolibrary/blob/main/docs/usage_guides/logging.md).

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
[tests/integration](https://github.com/datacrew-space/domolibrary/blob/main/tests/integration/README.md).

API reference docs are built from the source:

```bash
uv sync --group docs --extra mcp --extra analysis
uv run mkdocs serve
```

See also [CODING_STANDARDS.md](https://github.com/datacrew-space/domolibrary/blob/main/CODING_STANDARDS.md), [GLOSSARY.md](https://github.com/datacrew-space/domolibrary/blob/main/GLOSSARY.md)
and [SECURITY.md](https://github.com/datacrew-space/domolibrary/blob/main/SECURITY.md).

## License

Apache-2.0. See [LICENSE](https://github.com/datacrew-space/domolibrary/blob/main/LICENSE).
