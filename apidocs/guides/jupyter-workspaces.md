---
title: Managing Jupyter Workspaces
description: List, inspect, and debug Domo Jupyter workspaces with DomoJupyterWorkspace, and when to use domojupyter instead.
---

# Managing Jupyter Workspaces

Two different tasks live under "Jupyter in Domo," and they have two different
tools:

- **Working *in* a notebook** (read/write DataSets, run analyses): Domo's own
  `domojupyter` library, pre-authenticated inside the workspace
  ([Domo KB](https://www.domo.com/docs/s/article/360042935754)). domolibrary is
  not involved.
- **Working *on* workspaces** (list them, pull their config, audit who has
  what, automate lifecycle): the Jupyter server API, which is what this
  guide covers.

For auth setup (workspace token, service location/prefix, or plain access
tokens), start with the [Authenticating to Domo guide](authenticating-to-domo.md).

## The two classes

- `DomoJupyterWorkspace`: one workspace. `get_by_id()` is the entry point.
- `DomoJupyterWorkspaces`: the manager. `.get(maximum=N)` lists workspaces.

```python
import os
from domolibrary.auth.token import DomoTokenAuth
from domolibrary.classes.DomoJupyter.Jupyter import DomoJupyterWorkspace, DomoJupyterWorkspaces

auth = DomoTokenAuth(
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
    domo_instance="mycompany",
)

# One workspace
ws = await DomoJupyterWorkspace.get_by_id(
    auth=auth,
    workspace_id=os.environ["JUPYTER_WORKSPACE_ID"],
)

# List the workspaces the token's user can see
workspaces = await DomoJupyterWorkspaces(auth=auth).get()
for w in workspaces:
    print(w.id, w)
```

## Speeding up repeated lookups

If your script touches the same workspace repeatedly, turn on response caching
via a `RouteContext`; it wraps calls with the SDK's HTTP cache so repeated
`get_by_id` calls don't round-trip:

```python
from domolibrary.classes.DomoJupyter.Jupyter import DomoJupyterWorkspace
from domolibrary.client.context import RouteContext

ws = await DomoJupyterWorkspace.get_by_id(
    auth=auth,
    workspace_id=workspace_id,
    context=RouteContext(use_cache=True),
)
```

## Error handling

A workspace ID that doesn't exist (or that your token's user can't see) raises
`Jupyter_GET_Error`: catch it explicitly so a stale ID in a config file fails
with a useful message instead of a stack trace:

```python
from domolibrary.routes.jupyter.exceptions import Jupyter_GET_Error

try:
    ws = await DomoJupyterWorkspace.get_by_id(auth=auth, workspace_id=workspace_id)
except Jupyter_GET_Error:
    print(f"Workspace {workspace_id} not found — check the ID and the token's user")
```

!!! tip "Debug logging"
    Pass `debug_api=True` (or a `RouteContext` with logging options) to see the
    exact request/response the SDK makes. Invaluable when a workspace call
    behaves differently than the Domo UI suggests it should.

## Further reading

- [Authenticating to Domo](authenticating-to-domo.md): token types, the
  service-account pattern, and the Jupyter auth classes
- [Domo KB: Jupyter Workspaces](https://www.domo.com/docs/s/article/36004740075)
- API reference: [`domolibrary.classes.DomoJupyter`](../reference/domolibrary/classes/DomoJupyter/index.md)
