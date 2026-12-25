# Install

By the end of this page, `python -c "import domolibrary"` runs without an error.

## Before you start

**Python 3.13 or newer.** Check what you have:

```bash
python --version
```

If that prints 3.13 or higher, you're set. If not, uv (next) can install Python
for you.

**uv.** uv installs Python, creates a project folder with its own set of
packages (a "virtual environment"), and installs those packages. Install it by
following the
[uv installation page](https://docs.astral.sh/uv/getting-started/installation/),
then check it:

```bash
uv --version
```

## Install the package

```bash
mkdir my-domo-scripts
cd my-domo-scripts
uv init --python 3.13
uv add domolibrary
```

With pip, inside a Python 3.13 virtual environment: `pip install domolibrary`.

## Optional extras

`analysis` is for the script analyzer and `mcp` for the MCP server:

```bash
uv add "domolibrary[analysis,mcp]"
```

## Check it

```bash
uv run python -c "import domolibrary; print(domolibrary.__version__)"
```

You should see a version number such as `5.0.0`.

## When it doesn't work

| What you see | Likely cause | Fix |
|---|---|---|
| The version number starts with `4.` | Your Python or your project allows Python older than 3.13, so an older release was chosen | Set `requires-python = ">=3.13"` in `pyproject.toml`, run `uv python pin 3.13`, then `uv add "domolibrary>=5"` |
| "requirements are unsatisfiable", or `requires a different Python` | Your project allows Python older than 3.13 | Set `requires-python = ">=3.13"` in `pyproject.toml`, run `uv python pin 3.13`, then `uv sync` |

## Next

[Authenticating to Domo](../guides/authenticating-to-domo.md) covers which Domo
credential to use and how to check it works.
