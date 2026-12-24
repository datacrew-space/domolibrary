# Logging

domolibrary logs through one async, colored logger. Entry points live in `domolibrary.utils.logging`. Two things are lint errors in `src/`: importing `crew_logger`
directly (ruff `TID251`) and `print` (ruff `T201`; use the logger, or `warnings.warn` in sync code).

## Get a logger

```python
from domolibrary.utils.logging.colored_logger import get_colored_logger

logger = get_colored_logger()
await logger.info("Dataset uploaded", dataset_id=ds.id)
```

- Logger methods (`debug`, `info`, `warning`, `error`, `critical`) are coroutines: always `await`.
- Importing `domolibrary` already installs the colored logger globally, so `get_colored_logger()` with
  no arguments returns that instance.
- Do not log from `__init__`, `__post_init__`, properties or other sync code. Use `warnings.warn`.
- Include entity ids in the message or as keyword context.

## Levels

| Level | Use for |
|-------|---------|
| DEBUG | API calls and internals. `@log_call` on route functions logs here by default |
| INFO | Business decisions and progress, written as the reason: "Creating user 123 because user_id not found" |
| WARNING | Recoverable surprises: retries, fallbacks |
| ERROR / CRITICAL | Failed operations. Log, then re-raise |

INFO is the default. Change it at runtime, in scripts or notebooks:

```python
logger.set_level("WARNING")   # quiet batch runs
logger.set_level("DEBUG")     # troubleshooting
logger.get_level()
```

To debug one section, raise the level, run it, and restore the previous value.

## Decorating route functions

`@log_call(level_name="route", config=LogDecoratorConfig(...))` logs entry, exit and failures.
`DomoEntityExtractor` pulls entity ids (user_id, dataset_id) from the arguments, and
`DomoEntityResultProcessor` logs the response status. Class methods log by hand at their decision
points instead.

## Custom logger at an entry point

`set_domolibrary_logger(logger=None, set_as_global=True, **kwargs)` replaces the global logger, for
scripts that need other handlers or a different `min_level`.

## Tests

Use `domolibrary.utils.logging` in tests too. Set the level to `WARNING` to keep test output quiet.
