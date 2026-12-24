---
title: Your first script
description: One runnable script that signs in to Domo, lists a few DataSets, fetches one by id and shows you how to read the result.
---

# Your first script

By the end of this page you will have run one script that lists a few of your
DataSets and then fetches one of them by its id. It only reads. It changes nothing in Domo.

!!! warning "Credentials stay in `.env`"
    The script reads your access token from a `.env` file, so the token is never
    written in the code. Do not paste the token into the script, and do not
    commit `.env` to git. If you have not made the `.env` file yet, do steps 1
    and 2 of [Authenticating to Domo](../guides/authenticating-to-domo.md) first.

## The script

You need domolibrary [installed](install.md), and a `.env` file next to the script with
`DOMO_INSTANCE` (the `mycompany` in `mycompany.domo.com`) and
`DOMO_ACCESS_TOKEN`. Save this as `first_script.py`:

```python
import asyncio
import os

from dotenv import load_dotenv

from domolibrary.auth.token import DomoTokenAuth
from domolibrary.routes.dataset import core as dataset_routes_core

load_dotenv()  # copies the lines in .env into environment variables


async def main():
    async with DomoTokenAuth(
        domo_instance=os.environ["DOMO_INSTANCE"],
        domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
    ) as auth:
        # 1. List a few DataSets.
        res = await dataset_routes_core.search_datasets(auth=auth, maximum=3)
        print("search ok:", res.is_success, "- status", res.status)
        if not res.response:
            print("No DataSets found for this user.")
            return
        for ds in res.response:
            print(ds["databaseId"], ds["name"])

        # 2. Fetch the first one by its id.
        dataset_id = res.response[0]["databaseId"]
        res = await dataset_routes_core.get_dataset_by_id(dataset_id=dataset_id, auth=auth)
        print("fetch ok:", res.is_success)
        print(res.response["name"], "-", res.response["rowCount"], "rows")


asyncio.run(main())
```

Run it with `uv run python first_script.py` from the project folder where you
installed domolibrary. (In a virtual environment, activate it and run
`python first_script.py`.)

## What you should see

The ids and names will be your own DataSets. Yours will look like this:

```
search ok: True - status 200
1a2b3c4d-0000-0000-0000-000000000001 Sales by region
1a2b3c4d-0000-0000-0000-000000000002 Customer list
1a2b3c4d-0000-0000-0000-000000000003 Web traffic
fetch ok: True
Sales by region - 5 rows
```

If it prints `No DataSets found for this user.`, the user behind your token cannot
see any DataSets. Try again with a token for a user who can.

!!! tip "See the request"
    Routes accept `debug_api=True`, for example
    `search_datasets(auth=auth, maximum=3, debug_api=True)`. It logs the request and
    response at the DEBUG level, with credentials masked. To see them, call
    `set_domolibrary_logger` (from `domolibrary.utils.logging`) before `main()` runs:

    ```python
    from domolibrary.utils.logging.colored_logger import set_domolibrary_logger

    set_domolibrary_logger(min_level="DEBUG")
    ```

    They print when the `async with` block ends.

## Check it in Domo

Open **Data Center** in Domo and find the first DataSet from your list, either by its name or by
opening `https://mycompany.domo.com/datasources/<id>/details/overview` with the id the script printed. The
name and row count on that page should match the last line of the output. (Menu names and
URLs can differ by Domo version.)

## What just happened

**Authentication.** `DomoTokenAuth` holds your instance and access token. You hand
the same `auth` object to every call, so each call knows who you are. The
`async with` line closes the connection when the block ends.

**Async.** Every Domo call in domolibrary is `async`. That means you write `await`
in front of it, inside an `async def` function, and start the function with
`asyncio.run(main())`. `await` just means "wait here for Domo to answer".

**Routes.** A route is one Python function for one Domo endpoint (one URL in
Domo's API). Here:

- `search_datasets` is the DataSet search, like the search box in the Data
  Center. `maximum=3` caps it at three results.
- `get_dataset_by_id` fetches one DataSet's details.

Both live in `domolibrary.routes.dataset`.

**Reading the result.** A route gives back one response object. Two things on it
matter most:

- `.is_success` is `True` when Domo answered with a success status.
- `.response` holds what Domo sent back. For `search_datasets` that is a list of
  DataSets, each a dictionary (a set of named values, like `ds["name"]`). For
  `get_dataset_by_id` it is one dictionary.

These two DataSet routes raise an error when Domo answers with a failure, so
when the call returns, it worked. An id Domo reports as "Not Found" raises
`DatasetNotFoundError`; any other failure raises `Dataset_GET_Error`. You can
import both from `domolibrary.routes.dataset`. Other routes may behave differently,
so check a route's reference page.

## Next

For the bigger picture, read [How domolibrary is organised](../concepts/how-it-is-organised.md).
If a call fails, see [Errors](../concepts/errors.md).

Routes are the building blocks: one call, one Domo endpoint. Classes such as
`DomoDataset` wrap routes into objects you can ask for things, for example a
DataSet that knows how to fetch its own details. See the
[`DomoDataset` reference](../reference/domolibrary/classes/DomoDataset/core.md) and
the [`dataset` routes reference](../reference/domolibrary/routes/dataset/core.md).

## Stuck?

Upgrade domolibrary to the latest version first, because bugs are fixed often. If
it still fails, open an issue:
[GitHub issues](https://github.com/datacrew-space/domolibrary/issues).
