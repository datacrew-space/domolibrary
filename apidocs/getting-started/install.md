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

domolibrary 5 is not on PyPI yet, so you install it from GitHub:

```bash
mkdir my-domo-scripts
cd my-domo-scripts
uv init --python 3.13
uv add "cl @ git+https://github.com/datacrew-space/crew-logger@85291f8713ac6881b35c950020ef504f276d28f7" \
       "domolibrary @ git+https://github.com/datacrew-space/domolibrary"
```

On Windows PowerShell, put the `uv add` command on one line.

!!! warning "There is a different `cl` on PyPI"
    The name `cl` on PyPI belongs to an unrelated project. The logger
    domolibrary needs is
    [crew-logger](https://github.com/datacrew-space/crew-logger). Install it from
    GitHub as above, at the commit shown: later commits renamed the package to
    `crew_logger`, which this release does not import yet.

## Optional extras

`analysis` is for the script analyzer and `mcp` for the MCP server:

```bash
uv add "domolibrary[analysis,mcp] @ git+https://github.com/datacrew-space/domolibrary"
```

## Check it

```bash
uv run python -c "import domolibrary; print(domolibrary.__version__)"
```

You should see a version number such as `5.0.0`.

## When it doesn't work

| What you see | Likely cause | Fix |
|---|---|---|
| `ImportError` mentioning `cl` | The unrelated `cl` from PyPI got installed | `uv remove cl`, then run the `uv add` command above again |
| "requirements are unsatisfiable", or `requires a different Python` | Your project allows Python older than 3.13 | Set `requires-python = ">=3.13"` in `pyproject.toml`, run `uv python pin 3.13`, then `uv sync` |

## Next

[Authenticating to Domo](../guides/authenticating-to-domo.md) covers which Domo
credential to use and how to check it works.
