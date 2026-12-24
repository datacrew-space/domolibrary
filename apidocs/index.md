# Automate Domo administration from Python

domolibrary is a Python library for people who run Domo and are tired of
clicking. It calls the same APIs the Domo UI calls, so you can script the things
you now do by hand: look up DataSets, manage users and groups, trigger
dataflows, and repeat them across hundreds of objects or several instances.

## A first look

This prints the name of one DataSet. Swap in your own instance, access token and
DataSet ID:

```python
import asyncio
import os

from domolibrary.auth.token import DomoTokenAuth
from domolibrary.routes.dataset import core as dataset_routes_core


async def main():
    auth = DomoTokenAuth(
        domo_instance="mycompany",  # mycompany.domo.com
        domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
    )
    res = await dataset_routes_core.get_dataset_by_id(
        dataset_id="your-dataset-id", auth=auth
    )
    print(res.response["name"])


asyncio.run(main())
```

- A **route** is a function that makes one Domo API call, here
  `get_dataset_by_id`. Classes such as `DomoDataset` sit on top of routes.
- `res.response` is what Domo sent back, as a Python dictionary.
- Every call is **async**: it runs inside `async def main()` and gets started by
  `asyncio.run(main())`.
- The access token is read from an environment variable. Never commit it.

## Requirements

- Python 3.13 or newer.
- Async only. There is no blocking version of any call.
- A Domo instance and a credential you can use on it.

## Where to go next

- [Install](getting-started/install.md)
- [Authenticating to Domo](guides/authenticating-to-domo.md)
- [API reference](reference/domolibrary/index.md): every route and class, built
  from the code.
- [Using domolibrary with an AI agent](guides/ai-agents.md)

## Where to ask

Stuck, or want to see something added?
[Open an issue](https://github.com/datacrew-space/domolibrary/issues/new/choose),
or [let your AI agent report it](guides/ai-agents.md#let-your-agent-report-bugs).
