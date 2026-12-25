---
title: Requirements and compatibility
description: The Python version domolibrary needs and the main packages it installs.
---

# Requirements and compatibility

## Python 3.13 or newer

domolibrary declares `requires-python = ">=3.13"`. Older versions are not
supported. On an older Python, an unpinned install gets domolibrary 4.x instead.
[Install](../getting-started/install.md) shows how uv fetches Python for you.

## Main runtime packages

| Package | What domolibrary uses it for |
|---|---|
| `httpx` (0.27 or newer) | Sending the HTTP requests to Domo. All calls are async. |
| `pydantic` (2.0 or newer) | Validating and shaping data. |
| `pandas` | Returning tabular data from DataSets. |
| `python-dotenv` | Reading credentials from a `.env` file. |
| `crew-logger` (1.7.0 or newer) | Logging. See [crew-logger](https://github.com/datacrew-space/crew-logger). |

The full list is in `pyproject.toml`.

## Optional extras

- `analysis` adds `langgraph`, for the script analyzer.
- `mcp` adds `fastmcp`, for the MCP server. See [MCP server setup](mcp-server.md).

## What you need on the Domo side

domolibrary calls Domo's web APIs with a credential you provide, such as a Domo
access token. It can do what that credential's Domo role allows, and nothing
more. [Authenticating to Domo](../guides/authenticating-to-domo.md) covers the
choices.

## Operating systems

No list of supported operating systems is published. domolibrary is plain Python
with no compiled parts of its own.
