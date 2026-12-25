---
title: Changelog
description: What changed in domolibrary releases, and how to see which version you have installed.
---

# Changelog

## See which version you have

```bash
uv run python -c "import importlib.metadata as m; print(m.version('domolibrary'))"
```

## 5.0.0

domolibrary 5 is a rewrite of the library. It keeps the name. Code written for
4.x needs changes before it runs on 5.

### What domolibrary is now

An async Python SDK for the Domo platform APIs: DataSets and streams, pages and
cards, dataflows, accounts, groups, users, CodeEngine packages, App Studio apps,
sandboxes, publications, Buzz, Jupyter workspaces, Workflows and semantic
models. It is a community library, not an official Domo product, and it calls
many APIs that Domo does not document.

### Highlights

- Three layers: `domolibrary.auth` for credentials, `domolibrary.routes` for one
  function per Domo API call, and `domolibrary.classes` for typed objects built
  on the routes.
- Auth classes for access tokens, username and password, OAuth client
  credentials and Jupyter workspaces.
- Failed Domo API calls raise errors derived from `DomoError`
  (`domolibrary.base.exceptions`).
- Lineage tracing across DataSets, dataflows, cards, pages and publications.
- A local [MCP server](mcp-server.md), in the `mcp` extra.
- A script analyzer that recommends Magic ETL steps for a Python script, in the
  `analysis` extra.

### What breaks, and how to move from 4.x

There is no compatibility layer. Plan on porting each script.

#### Python 3.13 or newer

4.x ran on Python 3.9 and newer. 5 requires 3.13 or newer. On an older Python,
`pip install domolibrary` installs the last 4.x release without an error.

#### Package layout and imports

The `domolibrary.client` auth module is now the `domolibrary.auth` package. Many
class and route modules are now packages. Import each name from the module that
defines it.

| 4.x | 5.0 |
|---|---|
| `from domolibrary.client.DomoAuth import DomoTokenAuth` | `from domolibrary.auth.token import DomoTokenAuth` |
| `from domolibrary.client.DomoAuth import DomoFullAuth` | `from domolibrary.auth.full import DomoFullAuth` |
| `from domolibrary.client.DomoAuth import DomoDeveloperAuth` | `from domolibrary.auth.developer import DomoDeveloperAuth` |
| `from domolibrary.classes.DomoDataset import DomoDataset` | `from domolibrary.classes.DomoDataset.core import DomoDataset` |
| `from domolibrary.routes import dataset` | `from domolibrary.routes.dataset import core` |

The [API reference](../reference/domolibrary/index.md) lists every module.

#### Calls that changed

Class names, function names and signatures differ. Some changes do not show up
as import errors. For example, `get_by_id` on DataSets, users and cards took the
ID first in 4.x and takes `auth` first in 5:

```python
# 4.x
ds = await DomoDataset.get_by_id(dataset_id, auth)
# 5.0
ds = await DomoDataset.get_by_id(auth, dataset_id)
```

The order is not the same on every class, so pass both by keyword. Check each
call against the API reference.

#### Logging

`domolibrary.client.Logger` is gone. domolibrary now logs through
[crew-logger](https://github.com/datacrew-space/crew-logger), which is installed
with it. Get the logger with
`from domolibrary.utils.logging.colored_logger import get_colored_logger`.

By default, log lines go to the console and to `/logs/crew_logger.log`. If that
file cannot be opened, crew-logger says so on stderr and carries on. Set
`CREW_LOGGER_DEFAULT_LOG_PATH` before the import to move the file. Set
`DOMOLIBRARY_LOG_STREAM` to `stderr` or a file path to move library logs off
stdout.

### Staying on 4.x

If your scripts depend on 4.x, keep the pin below 5 until you have ported them:

```bash
pip install "domolibrary<5"
uv add "domolibrary<5"
```

### Detailed changes

These entries record changes made while 5.0.0 was being built. Some of them
describe names that existed only in pre-release versions. If you are coming from
4.x, you never had those names.

- Published and federated content are told apart. `entity.origin` is
  `Origin.LOCAL`, `PUBLISHED`, `FEDERATED` or `UNKNOWN` (`Origin` is in
  `domolibrary.classes.subentity.lineage.publish_models`). Removed with no
  alias:
  - `is_federated` on datasets, cards, pages and apps, and `_is_federated`. Use
    `origin`; cards also have `reads_published_data`.
  - the module `domolibrary.utils.federation_utils` and its
    `is_federated_dataset`. Use `is_delivered_type(obj)` in `publish_models`,
    which is true for both published and federated datasets.
  - `Lineage.check_is_federated`. Use `origin`, or `Lineage.check_is_published`.
  - Serialized entities, mermaid diagrams and Neo4j nodes follow `origin`.
- An app in a publication or a subscription's lineage no longer raises
  `ValueError`: it has a link class,
  `subentity.lineage.links.DomoLineageLink_AppStudio` (`DATA_APP`).
- A trace sends each `GET` and each user search once, and at most six requests
  at a time to one instance (`domolibrary.client.trace_scope`). Nothing is kept after the call.
  This covers `Lineage.get`, `get_downstream`, `get_federated_lineage`,
  `trace_publish_lineage`, `check_is_published`, `Layout.get_cards` and
  `get_by_id` of cards, datasets, pages and apps.
- A page trace traces each card once, and no longer loads each card's datasets
  (`card.datasets`) on the way. Use `card.Datasets.get()`.
- A lineage trace lists what it skipped: `Lineage.gaps` (`LineageGap`,
  `GapReason`) and `Lineage.is_complete`. A dictionary passed to
  `Lineage.get(lineage_cache=...)` now holds `(links, gaps)`.
- `Lineage.get` traces to the publisher when the origin is `PUBLISHED`, or
  `UNKNOWN` and publisher auth is given.
- Publication lineage holds the published items, each with its upstream.
- Subscriber objects are matched only within the publication's manifest, by
  Domo ID or by name, and never guessed:
  - new: `DomoPublication.get_manifest` and `match_publisher`,
    `DomoSubscription.status`, `content_counts` and `get_manifest`,
    `PublishManifest`, `ManifestItem`, `PublisherMatch`, and the module
    `subentity.lineage.publish_matching`.
  - `DomoPublication.get_publisher_entity_for_subscriber` loses
    `include_indirect` and takes `match`. It returns `None` when no match is
    proven.
  - cards, pages and datasets are no longer paired by a single candidate, by
    title alone outside the manifest, or by `federatedDatasetId` metadata. A
    publication's pages and cards are no longer all linked to each subscriber
    page and card.
  - a match marks the subscriber entity `PUBLISHED`.
  - `matches_by_name`: a card on local datasets only is never matched by title,
    nor is a page whose loaded cards show no delivered data and which is not
    locked. Domo ID matches are unaffected.
  - `FederationContext.check_if_published` takes `entity_name`, and
    `FederationContext.match` records how it matched.
- A publication content's `customerId` is sent back as read
  (`DomoPublication_Content.customer_id`), no longer set to the domain, and
  left out when unknown.
- Content details join a `DATASET` item to its `DATA_SOURCE` row, and a page
  read by ID carries `is_locked`.
- A lineage trace loads datasets without their connector account, and
  `DomoStream.refresh(is_get_account=False)` no longer reads the account anyway.

- Lineage link classes moved to
  `domolibrary.classes.subentity.lineage.links`. The old names are gone:

  | Removed import | Use |
  |---|---|
  | `from domolibrary.classes.DomoDataset.lineage import DomoLineageLink_Dataset` | `from domolibrary.classes.subentity.lineage.links import DomoLineageLink_Dataset` |
  | `from domolibrary.classes.DomoDataflow.lineage import DomoLineageLink_Dataflow` | `from domolibrary.classes.subentity.lineage.links import DomoLineageLink_Dataflow` |
  | `from domolibrary.classes.DomoCard.lineage import DomoLineageLink_Card` | `from domolibrary.classes.subentity.lineage.links import DomoLineageLink_Card` |
  | `from domolibrary.classes.DomoPage.lineage import DomoLineageLink_Page` | `from domolibrary.classes.subentity.lineage.links import DomoLineageLink_Page` |
  | `from domolibrary.classes.DomoEverywhere.lineage import DomoLineageLink_Publication` | `from domolibrary.classes.subentity.lineage.links import DomoLineageLink_Publication` |
  | `from domolibrary.classes.DomoEverywhere.lineage import DomoLineageLink_Subscription` | `from domolibrary.classes.subentity.lineage.links import DomoLineageLink_Subscription` |

  Code that reached these names through the old modules, for example to patch
  them in a test, has to use the new module too.
- Importing any part of `domolibrary` now loads the dataset, dataflow, card,
  page and publish entity classes (through
  `domolibrary.classes.lineage_entities`), so lineage works whichever one you
  import. An import of only `domolibrary.auth` loads more modules than before.
  The lazy imports behind the lineage and link registries are removed, with
  their private names `_try_register_lineage`, `_LINEAGE_IMPORT_MAP` (in
  `subentity.lineage.base`), `_attempt_lazy_link_import` and
  `_LAZY_LINEAGE_LINK_IMPORTS` (in `subentity.lineage.lineage_link`).
- Building a page from an admin summary with cards no longer raises
  `TypeError`.
- `DomoSubscription.get_by_id` reads the subscription list instead of the
  single-subscription URL, which Domo answers with 405. An unknown ID raises
  `GET_Publish_Error`.
- A publication holding a content type the library does not model (such as
  `ORG_TEMPLATE`) now loads instead of raising `KeyError`. Its `entity` is
  `None`, and lineage skips it.
- Publish lineage fixes:
  - `DomoPublication.Lineage.get` no longer raises `AttributeError` when the
    publication contains a card directly.
  - `DomoSubscription.Lineage.get` lists the publisher entity once; it no
    longer depends on itself or appears twice in the publication's
    dependencies.
  - `Lineage.get_downstream` with `parent_auth` no longer makes a subscriber
    dataset its own dependency and dependent.
- Bug fixes in code that could never have run:
  - `CodeEngineManifest.from_python_file` called two functions that do not
    exist and raised `AttributeError`; it now builds the manifest.
  - `DomoJupyter` account regeneration called `set_target_user_password`,
    `reset_access_token` and `dmac.DAC_NoTargetUser`, none of which exist. It
    now calls `update_target_user_password`,
    `regenerate_target_access_token` and raises `DACNoTargetUserError`, and it
    passes `target_auth` to `DomoAccounts.upsert_target_account`.
  - `DomoCard_OwnerManager.get` assigned to the card's read-only `owners`
    property and raised `AttributeError`. It no longer does; the card reads its
    owners from the manager.
  - `numpy`, imported by `utils.images` and `utils.sample_data`, is now a
    declared dependency.

- The `timeout` parameter is now `timeout_seconds` everywhere it appeared:
  `get_data`, `get_data_stream`, `looper`, the dataset query, instance switcher
  and publish routes, and the matching class methods. The value, its unit
  (seconds) and the defaults are unchanged.
- Search your scripts for `timeout=` before you upgrade. `get_data` and most
  route functions accept extra keyword arguments, so an old `timeout=` can be
  ignored without an error, and the default timeout then applies.
- Best-effort lookups (beast mode formulas, lineage and publish resolution,
  the Jupyter folder upload, the Magic ETL docs fallback, the workflow
  validator and bulk role assignment) now skip only the errors they expect,
  mostly `DomoError`, and log them. Any other error now reaches your code.
- A publisher auth function with the documented signature
  `fn(publisher_domain)` is now called correctly. `context` is passed only to a
  function that accepts it.
- The library no longer catches `Exception` anywhere. `run_with_retry` without
  `errors_to_retry_tp` retries only `DomoError` and `httpx.HTTPError`.
  `ScriptAnalysisError` now wraps only `SyntaxError` and `ValueError`; any
  other error from the analyzer graph reaches your code unwrapped.
- `domolibrary.utils.logging.get_stdlib_logger` is removed. A failed log flush
  is reported on stderr.
- Deprecated aliases and compatibility shims are removed. Use the replacement:
  - `domolibrary.routes.card.update_card_owners` -> `replace_card_owners`.
  - `domolibrary.routes.card.update_card_pages` -> `replace_card_pages`.
  - `domolibrary.routes.enterprise_apps.get_design_permissions` ->
    `get_design_owners`.
  - `DomoFilesetAccessController.add_owners` -> `transfer_owner`. It transfers
    ownership; it never added an owner.
  - `InstanceSwitcher_Mapping.from_obj` -> `from_dict`.
  - `DomoJupyter_Content.schedule_dataflow` -> `update_dataflow`.
  - `DomoWorkflow_Definition.layouts` -> `data_list`.
  - `DomoDataflow_Definition.gui` -> `Canvas.to_dict()`.
  - `DomoCard.datasets` always returned an empty list. Use
    `await card.Datasets.get()` and read `card.Datasets.datasets`.
- Unused parameters are removed:
  `DomoGroup.create_from_name(is_include_manage_groups_role=...)`,
  `get_company_domains(handle_err_fn=...)` and
  `get_colored_logger(force=...)`.
  `env_auth_resolver` renames its unused second parameter to `_bearer_token`.
- Removed with no replacement because they were stubs or had no caller:
  `DomoRelationshipManager.get_entity_relationships` (returned `None`),
  `DomoDataset_Schema._test_missing_columns` and the private helpers
  `DomoEntity._initialize_schedule_from_raw`, `DomoCard_Default._check_if_published`,
  `MagicETL_Dataflow._is_magic_etl`, `DomoGroup._from_grouplist_json` and
  `DomoJupyter_Account._from_account`.

- Package `__init__.py` files no longer re-export names or load them lazily.
  Import each name from the module that defines it. `import domolibrary` loads
  no submodules; `domolibrary.entities` and `domolibrary.exceptions` are the
  modules `domolibrary.base.entities` and `domolibrary.base.exceptions`, so
  import those directly. `DomoFileset` and `DomoBuzz` still define their
  classes in their `__init__.py`. The table at the end of this release lists
  every package-level import and where it moves.
- Lineage classes and registries: `domolibrary.integrations.graphs.graph` is
  removed; `LineageGraph`, `LineageNode` and `LineageEdge` live in
  `domolibrary.classes.subentity.lineage.graph`. `GetDataError` is only in
  `domolibrary.base.exceptions`. `ColumnRef` and `Formula` are only in
  `domolibrary.classes.DomoBeastMode.formula`. The auth types are in
  `domolibrary.integrations.auth.types`.
- `upload_package_version` moves from `domolibrary.routes.codeengine.upload` to
  `domolibrary.classes.DomoCodeEngine.upload`, because it builds a
  `DomoCodeEngine_Package`.
- `DomoPages` moves from `domolibrary.classes.DomoPage.pages` to
  `domolibrary.classes.DomoPage.core`. `MagicETL_Dataflow` moves from
  `domolibrary.classes.DomoDataflow.magic_etl` to
  `domolibrary.classes.DomoDataflow.core`.
- `DomoAccount.upsert_account` is removed (use `DomoAccounts.upsert_account`).
  `DomoAccount_Default.upsert_target_account(...)` is now
  `DomoAccounts.upsert_target_account(account, target_auth, ...)`.
- AppStudio presets move to `domolibrary.classes.DomoAppStudio.style_presets`.
  `apply_preset_to_definition(definition, preset)` is now
  `AppStudioDefinition.apply_preset(preset)`.
- `DomoDataset_AI_Readiness.populate_from_lineage(max_depth)` is now
  `apply_lineage_report(report)`: build the report with
  `generate_lineage_report` first. `DomoDataset_AI_Readiness.from_dict` requires
  `parent`; the `parent_id` and `auth` arguments are removed.
  `DomoDatasetView._is_view` is inherited from `DomoDataset_Default`.
- Registries fill when the module that reads them is imported: account configs
  by `DomoAccount.config`, stream configs by `DomoDataset.stream`, Magic ETL
  action types by `DomoDataflow.action.manager`, workflow tiles by
  `DomoWorkflow.design`. Importing only a registry's own module, for example
  `DomoWorkflow.tile.base`, does not load the others.

#### Package-level imports and where they moved

Each row is an import that worked in a pre-release 5.x build through a package
`__init__.py`, and the import that replaces it. This table is generated from the package exports as
they were before the change.

##### `domolibrary.auth`

| Old import | Import now |
| --- | --- |
| `from domolibrary.auth import DomoAuth` | `from domolibrary.auth.base import DomoAuth` |
| `from domolibrary.auth import DomoDeveloperAuth` | `from domolibrary.auth.developer import DomoDeveloperAuth` |
| `from domolibrary.auth import DomoFullAuth` | `from domolibrary.auth.full import DomoFullAuth` |
| `from domolibrary.auth import DomoJupyterAuth` | `from domolibrary.auth.jupyter import DomoJupyterAuth` |
| `from domolibrary.auth import DomoJupyterFullAuth` | `from domolibrary.auth.jupyter import DomoJupyterFullAuth` |
| `from domolibrary.auth import DomoJupyterTokenAuth` | `from domolibrary.auth.jupyter import DomoJupyterTokenAuth` |
| `from domolibrary.auth import DomoTokenAuth` | `from domolibrary.auth.token import DomoTokenAuth` |
| `from domolibrary.auth import InfisicalCliError` | `from domolibrary.auth.infisical import InfisicalCliError` |
| `from domolibrary.auth import InfisicalCliNotFoundError` | `from domolibrary.auth.infisical import InfisicalCliNotFoundError` |
| `from domolibrary.auth import InfisicalNotLoggedInError` | `from domolibrary.auth.infisical import InfisicalNotLoggedInError` |
| `from domolibrary.auth import RecursiveSecretsProviderError` | `from domolibrary.auth.secrets_provider import RecursiveSecretsProviderError` |
| `from domolibrary.auth import SecretNotFoundError` | `from domolibrary.auth.secrets_provider import SecretNotFoundError` |
| `from domolibrary.auth import SecretsProvider` | `from domolibrary.auth.secrets_provider import SecretsProvider` |
| `from domolibrary.auth import get_secret` | `from domolibrary.auth.secrets_provider import get_secret` |
| `from domolibrary.auth import infisical_provider` | `from domolibrary.auth.infisical import infisical_provider` |
| `from domolibrary.auth import test_is_full_auth` | `from domolibrary.auth.utils import test_is_full_auth` |
| `from domolibrary.auth import test_is_jupyter_auth` | `from domolibrary.auth.utils import test_is_jupyter_auth` |

##### `domolibrary.base`

| Old import | Import now |
| --- | --- |
| `from domolibrary.base import Access` | `from domolibrary.base.entities import Access` |
| `from domolibrary.base import DomoBase` | `from domolibrary.base.base import DomoBase` |
| `from domolibrary.base import DomoEntity` | `from domolibrary.base.entities import DomoEntity` |
| `from domolibrary.base import DomoEntityLineageProtocol` | `from domolibrary.classes.subentity.lineage.protocols import DomoEntityLineageProtocol` |
| `from domolibrary.base import DomoEntity_w_Lineage` | `from domolibrary.base.entities import DomoEntity_w_Lineage` |
| `from domolibrary.base import DomoEnum` | `from domolibrary.base.base import DomoEnum` |
| `from domolibrary.base import DomoEnumMixin` | `from domolibrary.base.base import DomoEnumMixin` |
| `from domolibrary.base import DomoManager` | `from domolibrary.base.entities import DomoManager` |
| `from domolibrary.base import DomoPublicationProtocol` | `from domolibrary.classes.subentity.lineage.protocols import DomoPublicationProtocol` |
| `from domolibrary.base import DomoSubEntity` | `from domolibrary.base.entities import DomoSubEntity` |
| `from domolibrary.base import DomoSubscriptionProtocol` | `from domolibrary.classes.subentity.lineage.protocols import DomoSubscriptionProtocol` |
| `from domolibrary.base import FederationContext` | `from domolibrary.classes.subentity.lineage.federation_context import FederationContext` |
| `from domolibrary.base import FederationContextProtocol` | `from domolibrary.classes.subentity.lineage.protocols import FederationContextProtocol` |
| `from domolibrary.base import PublishResolver` | `from domolibrary.classes.subentity.lineage.publish_resolver import PublishResolver` |

##### `domolibrary.classes`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes import DomoAccount` | `from domolibrary.classes import DomoAccount` |
| `from domolibrary.classes import DomoAppStudio` | `from domolibrary.classes import DomoAppStudio` |
| `from domolibrary.classes import DomoApplication` | `from domolibrary.classes import DomoApplication` |
| `from domolibrary.classes import DomoCard` | `from domolibrary.classes import DomoCard` |
| `from domolibrary.classes import DomoCodeEngine` | `from domolibrary.classes import DomoCodeEngine` |
| `from domolibrary.classes import DomoDataflow` | `from domolibrary.classes import DomoDataflow` |
| `from domolibrary.classes import DomoDataset` | `from domolibrary.classes import DomoDataset` |
| `from domolibrary.classes import DomoEverywhere` | `from domolibrary.classes import DomoEverywhere` |
| `from domolibrary.classes import DomoGroup` | `from domolibrary.classes import DomoGroup` |
| `from domolibrary.classes import DomoInstanceConfig` | `from domolibrary.classes import DomoInstanceConfig` |
| `from domolibrary.classes import DomoJupyter` | `from domolibrary.classes import DomoJupyter` |
| `from domolibrary.classes import DomoPage` | `from domolibrary.classes import DomoPage` |
| `from domolibrary.classes import DomoUser` | `from domolibrary.classes import DomoUser` |
| `from domolibrary.classes import DomoWorkflow` | `from domolibrary.classes import DomoWorkflow` |

##### `domolibrary.classes.DomoAccount`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoAccount import AccountConfig` | `from domolibrary.classes.DomoAccount.config import AccountConfig` |
| `from domolibrary.classes.DomoAccount import AccountConfig_ProviderTypeNotDefinedError` | `from domolibrary.classes.DomoAccount.config import AccountConfig_ProviderTypeNotDefinedError` |
| `from domolibrary.classes.DomoAccount import AccountConfig_UsesOauthError` | `from domolibrary.classes.DomoAccount.config import AccountConfig_UsesOauthError` |
| `from domolibrary.classes.DomoAccount import DomoAccount` | `from domolibrary.classes.DomoAccount.core import DomoAccount` |
| `from domolibrary.classes.DomoAccount import DomoAccountCredential` | `from domolibrary.classes.DomoAccount.account_credential import DomoAccountCredential` |
| `from domolibrary.classes.DomoAccount import DomoAccount_Config` | `from domolibrary.classes.DomoAccount.config import DomoAccount_Config` |
| `from domolibrary.classes.DomoAccount import DomoAccount_Default` | `from domolibrary.classes.DomoAccount.account_default import DomoAccount_Default` |
| `from domolibrary.classes.DomoAccount import DomoAccount_NoConfig_OAuthError` | `from domolibrary.classes.DomoAccount.config import DomoAccount_NoConfig_OAuthError` |
| `from domolibrary.classes.DomoAccount import DomoAccount_OAuth` | `from domolibrary.classes.DomoAccount.account_oauth import DomoAccount_OAuth` |
| `from domolibrary.classes.DomoAccount import DomoAccounts` | `from domolibrary.classes.DomoAccount.core import DomoAccounts` |
| `from domolibrary.classes.DomoAccount import DomoAccounts_NoAccount` | `from domolibrary.classes.DomoAccount.core import DomoAccounts_NoAccount` |

##### `domolibrary.classes.DomoAccount.account_configs`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoAccount.account_configs import AccountConfig_SerializationMismatchError` | `from domolibrary.classes.DomoAccount.account_configs._base import AccountConfig_SerializationMismatchError` |
| `from domolibrary.classes.DomoAccount.account_configs import DomoAccount_Config` | `from domolibrary.classes.DomoAccount.account_configs._base import DomoAccount_Config` |

##### `domolibrary.classes.DomoAppStudio`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoAppStudio import AppStudioDefinition` | `from domolibrary.classes.DomoAppStudio.definition import AppStudioDefinition` |
| `from domolibrary.classes.DomoAppStudio import AppStudioNavigation` | `from domolibrary.classes.DomoAppStudio.definition import AppStudioNavigation` |
| `from domolibrary.classes.DomoAppStudio import AppStudioPersistSettings` | `from domolibrary.classes.DomoAppStudio.definition import AppStudioPersistSettings` |
| `from domolibrary.classes.DomoAppStudio import AppStudioStylePreset` | `from domolibrary.classes.DomoAppStudio.style_presets import AppStudioStylePreset` |
| `from domolibrary.classes.DomoAppStudio import AppStudioViewRef` | `from domolibrary.classes.DomoAppStudio.definition import AppStudioViewRef` |
| `from domolibrary.classes.DomoAppStudio import DomoAppStudio` | `from domolibrary.classes.DomoAppStudio.core import DomoAppStudio` |
| `from domolibrary.classes.DomoAppStudio import DomoAppStudio_DefinitionManager` | `from domolibrary.classes.DomoAppStudio.definition import DomoAppStudio_DefinitionManager` |
| `from domolibrary.classes.DomoAppStudio import DomoAppStudio_ViewsManager` | `from domolibrary.classes.DomoAppStudio.definition import DomoAppStudio_ViewsManager` |
| `from domolibrary.classes.DomoAppStudio import DomoAppStudios` | `from domolibrary.classes.DomoAppStudio.core import DomoAppStudios` |
| `from domolibrary.classes.DomoAppStudio import PRESETS` | `from domolibrary.classes.DomoAppStudio.style_presets import PRESETS` |
| `from domolibrary.classes.DomoAppStudio import apply_preset_to_definition` | removed; use `AppStudioDefinition.apply_preset(preset)` |
| `from domolibrary.classes.DomoAppStudio import apply_preset_to_layout` | `from domolibrary.classes.DomoAppStudio.styling_optimizer import apply_preset_to_layout` |
| `from domolibrary.classes.DomoAppStudio import get_preset_by_name` | `from domolibrary.classes.DomoAppStudio.style_presets import get_preset_by_name` |
| `from domolibrary.classes.DomoAppStudio import optimize_app` | `from domolibrary.classes.DomoAppStudio.styling_optimizer import optimize_app` |

##### `domolibrary.classes.DomoApplication`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoApplication import ApplicationNoJobRetrievedError` | `from domolibrary.routes.application import ApplicationNoJobRetrievedError` |
| `from domolibrary.classes.DomoApplication import Application_CRUD_Error` | `from domolibrary.routes.application import Application_CRUD_Error` |
| `from domolibrary.classes.DomoApplication import Application_GET_Error` | `from domolibrary.routes.application import Application_GET_Error` |
| `from domolibrary.classes.DomoApplication import DomoApplication` | `from domolibrary.classes.DomoApplication.Application import DomoApplication` |
| `from domolibrary.classes.DomoApplication import DomoJob` | `from domolibrary.classes.DomoApplication.Job import DomoJob` |
| `from domolibrary.classes.DomoApplication import DomoJob_Base` | `from domolibrary.classes.DomoApplication.Job_Base import DomoJob_Base` |
| `from domolibrary.classes.DomoApplication import DomoTrigger` | `from domolibrary.classes.DomoApplication.Job_Base import DomoTrigger` |
| `from domolibrary.classes.DomoApplication import DomoTrigger_Schedule` | `from domolibrary.classes.DomoApplication.Job_Base import DomoTrigger_Schedule` |

##### `domolibrary.classes.DomoBeastMode`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoBeastMode import BeastModeTemplate` | `from domolibrary.classes.DomoBeastMode.template_definition import BeastModeTemplate` |
| `from domolibrary.classes.DomoBeastMode import DomoBeastMode` | `from domolibrary.classes.DomoBeastMode.core import DomoBeastMode` |
| `from domolibrary.classes.DomoBeastMode import DomoBeastMode_TemplateManager` | `from domolibrary.classes.DomoBeastMode.core import DomoBeastMode_TemplateManager` |
| `from domolibrary.classes.DomoBeastMode import DomoBeastModes` | `from domolibrary.classes.DomoBeastMode.manager import DomoBeastModes` |

##### `domolibrary.classes.DomoCard`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoCard import BarCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import BarCardBuilder` |
| `from domolibrary.classes.DomoCard import Card_DownloadSourceCodeError` | `from domolibrary.classes.DomoCard.card_default import Card_DownloadSourceCodeError` |
| `from domolibrary.classes.DomoCard import ColumnMapping` | `from domolibrary.classes.DomoCard.kpi_definition import ColumnMapping` |
| `from domolibrary.classes.DomoCard import ColumnRef` | `from domolibrary.classes.DomoBeastMode.formula import ColumnRef` |
| `from domolibrary.classes.DomoCard import ColumnSchema` | `from domolibrary.classes.DomoCard.kpi_definition import ColumnSchema` |
| `from domolibrary.classes.DomoCard import ComboCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import ComboCardBuilder` |
| `from domolibrary.classes.DomoCard import DomoCard` | `from domolibrary.classes.DomoCard.core import DomoCard` |
| `from domolibrary.classes.DomoCard import DomoCardAccessController` | `from domolibrary.classes.DomoCard.access_controller import DomoCardAccessController` |
| `from domolibrary.classes.DomoCard import DomoCard_BeastModesManager` | `from domolibrary.classes.DomoCard.card_default import DomoCard_BeastModesManager` |
| `from domolibrary.classes.DomoCard import DomoCard_DatasetsManager` | `from domolibrary.classes.DomoCard.card_default import DomoCard_DatasetsManager` |
| `from domolibrary.classes.DomoCard import DomoCard_Default` | `from domolibrary.classes.DomoCard.card_default import DomoCard_Default` |
| `from domolibrary.classes.DomoCard import DomoCard_DefinitionManager` | `from domolibrary.classes.DomoCard.manager_definition import DomoCard_DefinitionManager` |
| `from domolibrary.classes.DomoCard import DomoCard_OwnerManager` | `from domolibrary.classes.DomoCard.card_default import DomoCard_OwnerManager` |
| `from domolibrary.classes.DomoCard import DomoCard_PageManager` | `from domolibrary.classes.DomoCard.card_default import DomoCard_PageManager` |
| `from domolibrary.classes.DomoCard import DomoLineageLink_Card` | `from domolibrary.classes.DomoCard.lineage import DomoLineageLink_Card` |
| `from domolibrary.classes.DomoCard import DomoLineage_Card` | `from domolibrary.classes.DomoCard.lineage import DomoLineage_Card` |
| `from domolibrary.classes.DomoCard import DonutCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import DonutCardBuilder` |
| `from domolibrary.classes.DomoCard import Filter` | `from domolibrary.classes.DomoCard.kpi_definition import Filter` |
| `from domolibrary.classes.DomoCard import Formula` | `from domolibrary.classes.DomoCard.kpi_definition import Formula` |
| `from domolibrary.classes.DomoCard import FunnelCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import FunnelCardBuilder` |
| `from domolibrary.classes.DomoCard import GaugeCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import GaugeCardBuilder` |
| `from domolibrary.classes.DomoCard import GroupByColumn` | `from domolibrary.classes.DomoCard.kpi_definition import GroupByColumn` |
| `from domolibrary.classes.DomoCard import GroupedBarCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import GroupedBarCardBuilder` |
| `from domolibrary.classes.DomoCard import HeatmapCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import HeatmapCardBuilder` |
| `from domolibrary.classes.DomoCard import HorizontalBarCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import HorizontalBarCardBuilder` |
| `from domolibrary.classes.DomoCard import HorizontalGroupedBarCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import HorizontalGroupedBarCardBuilder` |
| `from domolibrary.classes.DomoCard import HorizontalStackedBarCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import HorizontalStackedBarCardBuilder` |
| `from domolibrary.classes.DomoCard import KpiCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import KpiCardBuilder` |
| `from domolibrary.classes.DomoCard import KpiDefinition` | `from domolibrary.classes.DomoCard.kpi_definition import KpiDefinition` |
| `from domolibrary.classes.DomoCard import LineCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import LineCardBuilder` |
| `from domolibrary.classes.DomoCard import ParetoCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import ParetoCardBuilder` |
| `from domolibrary.classes.DomoCard import PieCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import PieCardBuilder` |
| `from domolibrary.classes.DomoCard import SingleValueCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import SingleValueCardBuilder` |
| `from domolibrary.classes.DomoCard import SortColumn` | `from domolibrary.classes.DomoCard.kpi_definition import SortColumn` |
| `from domolibrary.classes.DomoCard import StackedBarCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import StackedBarCardBuilder` |
| `from domolibrary.classes.DomoCard import Subscription` | `from domolibrary.classes.DomoCard.kpi_definition import Subscription` |
| `from domolibrary.classes.DomoCard import TableCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import TableCardBuilder` |
| `from domolibrary.classes.DomoCard import TreemapCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import TreemapCardBuilder` |
| `from domolibrary.classes.DomoCard import TrendlineCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import TrendlineCardBuilder` |
| `from domolibrary.classes.DomoCard import WaterfallCardBuilder` | `from domolibrary.classes.DomoCard.kpi_builder import WaterfallCardBuilder` |
| `from domolibrary.classes.DomoCard import build_kpi_card_definition` | `from domolibrary.classes.DomoCard.kpi_builder import build_kpi_card_definition` |
| `from domolibrary.classes.DomoCard import card_type_map` | `from domolibrary.classes.DomoCard.kpi_builder import card_type_map` |
| `from domolibrary.classes.DomoCard import get_card_builder_class` | `from domolibrary.classes.DomoCard.kpi_builder import get_card_builder_class` |
| `from domolibrary.classes.DomoCard import get_registered_card_types` | `from domolibrary.classes.DomoCard.kpi_builder import get_registered_card_types` |
| `from domolibrary.classes.DomoCard import register_card_type` | `from domolibrary.classes.DomoCard.kpi_builder import register_card_type` |

##### `domolibrary.classes.DomoCodeEngine`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoCodeEngine import CodeEngineManifest` | `from domolibrary.classes.DomoCodeEngine.Manifest import CodeEngineManifest` |
| `from domolibrary.classes.DomoCodeEngine import CodeEngineManifest_Argument` | `from domolibrary.classes.DomoCodeEngine.Manifest_Argument import CodeEngineManifest_Argument` |
| `from domolibrary.classes.DomoCodeEngine import CodeEngineManifest_Function` | `from domolibrary.classes.DomoCodeEngine.Manifest_Function import CodeEngineManifest_Function` |
| `from domolibrary.classes.DomoCodeEngine import CodeEngine_CRUD_Error` | `from domolibrary.classes.DomoCodeEngine.CodeEngine import CodeEngine_CRUD_Error` |
| `from domolibrary.classes.DomoCodeEngine import CodeEngine_GET_Error` | `from domolibrary.routes.codeengine.exceptions import CodeEngine_GET_Error` |
| `from domolibrary.classes.DomoCodeEngine import DomoCodeEngine_ConfigError` | `from domolibrary.classes.DomoCodeEngine.CodeEngine import DomoCodeEngine_ConfigError` |
| `from domolibrary.classes.DomoCodeEngine import DomoCodeEngine_Package` | `from domolibrary.classes.DomoCodeEngine.CodeEngine import DomoCodeEngine_Package` |
| `from domolibrary.classes.DomoCodeEngine import DomoCodeEngine_PackageVersion` | `from domolibrary.classes.DomoCodeEngine.CodeEngine import DomoCodeEngine_PackageVersion` |
| `from domolibrary.classes.DomoCodeEngine import DomoCodeEngine_Packages` | `from domolibrary.classes.DomoCodeEngine.CodeEngine import DomoCodeEngine_Packages` |
| `from domolibrary.classes.DomoCodeEngine import ExportExtension` | `from domolibrary.classes.DomoCodeEngine.CodeEngine import ExportExtension` |
| `from domolibrary.classes.DomoCodeEngine import SearchCodeEngineNotFoundError` | `from domolibrary.classes.DomoCodeEngine.CodeEngine import SearchCodeEngineNotFoundError` |

##### `domolibrary.classes.DomoDataflow`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoDataflow import DomoDataflow` | `from domolibrary.classes.DomoDataflow.core import DomoDataflow` |
| `from domolibrary.classes.DomoDataflow import DomoDataflowNotFoundError` | `from domolibrary.classes.DomoDataflow.exceptions import DomoDataflowNotFoundError` |
| `from domolibrary.classes.DomoDataflow import DomoDataflow_ActionResult` | `from domolibrary.classes.DomoDataflow.action.result import DomoDataflow_ActionResult` |
| `from domolibrary.classes.DomoDataflow import DomoDataflow_Actions` | `from domolibrary.classes.DomoDataflow.action.manager import DomoDataflow_Actions` |
| `from domolibrary.classes.DomoDataflow import DomoDataflow_Definition` | `from domolibrary.classes.DomoDataflow.definition import DomoDataflow_Definition` |
| `from domolibrary.classes.DomoDataflow import DomoDataflow_History` | `from domolibrary.classes.DomoDataflow.history import DomoDataflow_History` |
| `from domolibrary.classes.DomoDataflow import DomoDataflows` | `from domolibrary.classes.DomoDataflow.manager import DomoDataflows` |
| `from domolibrary.classes.DomoDataflow import DomoLineageLink_Dataflow` | `from domolibrary.classes.DomoDataflow.lineage import DomoLineageLink_Dataflow` |
| `from domolibrary.classes.DomoDataflow import DomoLineage_Dataflow` | `from domolibrary.classes.DomoDataflow.lineage import DomoLineage_Dataflow` |
| `from domolibrary.classes.DomoDataflow import MagicETL_Dataflow` | `from domolibrary.classes.DomoDataflow.core import MagicETL_Dataflow` |

##### `domolibrary.classes.DomoDataflow.action`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_ActionResult` | `from domolibrary.classes.DomoDataflow.action.result import DomoDataflow_ActionResult` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_Base` | `from domolibrary.classes.DomoDataflow.action.base import DomoDataflow_Action_Base` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_ConcatFields` | `from domolibrary.classes.DomoDataflow.action.text import DomoDataflow_Action_ConcatFields` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_Constant` | `from domolibrary.classes.DomoDataflow.action.utility import DomoDataflow_Action_Constant` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_DateCalculator` | `from domolibrary.classes.DomoDataflow.action.dates_numbers import DomoDataflow_Action_DateCalculator` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_Denormalizer` | `from domolibrary.classes.DomoDataflow.action.pivot import DomoDataflow_Action_Denormalizer` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_ExpressionEvaluator` | `from domolibrary.classes.DomoDataflow.action.utility import DomoDataflow_Action_ExpressionEvaluator` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_Filter` | `from domolibrary.classes.DomoDataflow.action.filter import DomoDataflow_Action_Filter` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_GenerateTable` | `from domolibrary.classes.DomoDataflow.action.datasets import DomoDataflow_Action_GenerateTable` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_GroupBy` | `from domolibrary.classes.DomoDataflow.action.aggregate import DomoDataflow_Action_GroupBy` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_LoadFromVault` | `from domolibrary.classes.DomoDataflow.action.datasets import DomoDataflow_Action_LoadFromVault` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_MLInferenceAction` | `from domolibrary.classes.DomoDataflow.action.data_science import DomoDataflow_Action_MLInferenceAction` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_MergeJoin` | `from domolibrary.classes.DomoDataflow.action.combine import DomoDataflow_Action_MergeJoin` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_Metadata` | `from domolibrary.classes.DomoDataflow.action.utility import DomoDataflow_Action_Metadata` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_NormalizeAll` | `from domolibrary.classes.DomoDataflow.action.pivot import DomoDataflow_Action_NormalizeAll` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_Normalizer` | `from domolibrary.classes.DomoDataflow.action.pivot import DomoDataflow_Action_Normalizer` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_NumericCalculator` | `from domolibrary.classes.DomoDataflow.action.dates_numbers import DomoDataflow_Action_NumericCalculator` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_PublishToVault` | `from domolibrary.classes.DomoDataflow.action.datasets import DomoDataflow_Action_PublishToVault` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_PublishToWriteback` | `from domolibrary.classes.DomoDataflow.action.datasets import DomoDataflow_Action_PublishToWriteback` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_PythonEngine` | `from domolibrary.classes.DomoDataflow.action.scripting import DomoDataflow_Action_PythonEngine` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_ReplaceString` | `from domolibrary.classes.DomoDataflow.action.text import DomoDataflow_Action_ReplaceString` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_SQL` | `from domolibrary.classes.DomoDataflow.action.utility import DomoDataflow_Action_SQL` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_SelectValues` | `from domolibrary.classes.DomoDataflow.action.utility import DomoDataflow_Action_SelectValues` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_SetValueField` | `from domolibrary.classes.DomoDataflow.action.utility import DomoDataflow_Action_SetValueField` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_SplitColumn` | `from domolibrary.classes.DomoDataflow.action.text import DomoDataflow_Action_SplitColumn` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_SplitJoin` | `from domolibrary.classes.DomoDataflow.action.combine import DomoDataflow_Action_SplitJoin` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_TextFormatting` | `from domolibrary.classes.DomoDataflow.action.text import DomoDataflow_Action_TextFormatting` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_TextGeneration` | `from domolibrary.classes.DomoDataflow.action.ai_services import DomoDataflow_Action_TextGeneration` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_UnionAll` | `from domolibrary.classes.DomoDataflow.action.combine import DomoDataflow_Action_UnionAll` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_Unique` | `from domolibrary.classes.DomoDataflow.action.filter import DomoDataflow_Action_Unique` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_Unknown` | `from domolibrary.classes.DomoDataflow.action.base import DomoDataflow_Action_Unknown` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_UserDefined` | `from domolibrary.classes.DomoDataflow.action.data_science import DomoDataflow_Action_UserDefined` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_ValueMapper` | `from domolibrary.classes.DomoDataflow.action.utility import DomoDataflow_Action_ValueMapper` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Action_WindowAction` | `from domolibrary.classes.DomoDataflow.action.aggregate import DomoDataflow_Action_WindowAction` |
| `from domolibrary.classes.DomoDataflow.action import DomoDataflow_Actions` | `from domolibrary.classes.DomoDataflow.action.manager import DomoDataflow_Actions` |
| `from domolibrary.classes.DomoDataflow.action import register_action_type` | `from domolibrary.classes.DomoDataflow.action.base import register_action_type` |

##### `domolibrary.classes.DomoDataset`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoDataset import AIReadinessLineageReport` | `from domolibrary.classes.DomoDataset.ai_readiness_lineage import AIReadinessLineageReport` |
| `from domolibrary.classes.DomoDataset import AI_Readiness_Column` | `from domolibrary.classes.DomoDataset.ai_readiness import AI_Readiness_Column` |
| `from domolibrary.classes.DomoDataset import CONFORMED_PROPERTIES` | `from domolibrary.classes.DomoDataset.stream_configs._conformed import CONFORMED_PROPERTIES` |
| `from domolibrary.classes.DomoDataset import ConformedProperty` | `from domolibrary.classes.DomoDataset.stream_configs._conformed import ConformedProperty` |
| `from domolibrary.classes.DomoDataset import DataModelColumn` | `from domolibrary.classes.DomoDataset.data_model_definition import DataModelColumn` |
| `from domolibrary.classes.DomoDataset import DataModelObject` | `from domolibrary.classes.DomoDataset.data_model_definition import DataModelObject` |
| `from domolibrary.classes.DomoDataset import DataModelRelationship` | `from domolibrary.classes.DomoDataset.data_model_definition import DataModelRelationship` |
| `from domolibrary.classes.DomoDataset import DataModelTemplate` | `from domolibrary.classes.DomoDataset.data_model_definition import DataModelTemplate` |
| `from domolibrary.classes.DomoDataset import DatasetPdpPolicies` | `from domolibrary.classes.DomoDataset.pdp import DatasetPdpPolicies` |
| `from domolibrary.classes.DomoDataset import DatasetSchema_InvalidSchemaError` | `from domolibrary.classes.DomoDataset.schema import DatasetSchema_InvalidSchemaError` |
| `from domolibrary.classes.DomoDataset import DatasetSchema_Types` | `from domolibrary.classes.DomoDataset.schema import DatasetSchema_Types` |
| `from domolibrary.classes.DomoDataset import DomoConnector` | `from domolibrary.classes.DomoDataset.connector import DomoConnector` |
| `from domolibrary.classes.DomoDataset import DomoConnectors` | `from domolibrary.classes.DomoDataset.connector import DomoConnectors` |
| `from domolibrary.classes.DomoDataset import DomoDataset` | `from domolibrary.classes.DomoDataset.core import DomoDataset` |
| `from domolibrary.classes.DomoDataset import DomoDatasetAccessController` | `from domolibrary.classes.DomoDataset.access_controller import DomoDatasetAccessController` |
| `from domolibrary.classes.DomoDataset import DomoDatasetView` | `from domolibrary.classes.DomoDataset.core import DomoDatasetView` |
| `from domolibrary.classes.DomoDataset import DomoDatasetView_DefinitionManager` | `from domolibrary.classes.DomoDataset.manager_view_definition import DomoDatasetView_DefinitionManager` |
| `from domolibrary.classes.DomoDataset import DomoDataset_AI_Readiness` | `from domolibrary.classes.DomoDataset.ai_readiness import DomoDataset_AI_Readiness` |
| `from domolibrary.classes.DomoDataset import DomoDataset_Default` | `from domolibrary.classes.DomoDataset.core import DomoDataset_Default` |
| `from domolibrary.classes.DomoDataset import DomoDataset_FormulasManager` | `from domolibrary.classes.DomoDataset.manager_formulas import DomoDataset_FormulasManager` |
| `from domolibrary.classes.DomoDataset import DomoDataset_Schema` | `from domolibrary.classes.DomoDataset.schema import DomoDataset_Schema` |
| `from domolibrary.classes.DomoDataset import DomoDataset_Schema_Column` | `from domolibrary.classes.DomoDataset.schema import DomoDataset_Schema_Column` |
| `from domolibrary.classes.DomoDataset import DomoDatasets` | `from domolibrary.classes.DomoDataset.manager import DomoDatasets` |
| `from domolibrary.classes.DomoDataset import DomoLineageLink_Dataset` | `from domolibrary.classes.DomoDataset.lineage import DomoLineageLink_Dataset` |
| `from domolibrary.classes.DomoDataset import DomoLineage_Dataset` | `from domolibrary.classes.DomoDataset.lineage import DomoLineage_Dataset` |
| `from domolibrary.classes.DomoDataset import DomoSemanticModel` | `from domolibrary.classes.DomoDataset.semantic_model import DomoSemanticModel` |
| `from domolibrary.classes.DomoDataset import DomoSemanticModel_ModelManager` | `from domolibrary.classes.DomoDataset.manager_data_model import DomoSemanticModel_ModelManager` |
| `from domolibrary.classes.DomoDataset import DomoSemanticModels` | `from domolibrary.classes.DomoDataset.semantic_model import DomoSemanticModels` |
| `from domolibrary.classes.DomoDataset import DomoStream` | `from domolibrary.classes.DomoDataset.stream import DomoStream` |
| `from domolibrary.classes.DomoDataset import DomoStreams` | `from domolibrary.classes.DomoDataset.stream import DomoStreams` |
| `from domolibrary.classes.DomoDataset import JoinValidationResult` | `from domolibrary.classes.DomoDataset.join_validator import JoinValidationResult` |
| `from domolibrary.classes.DomoDataset import LineageEntityInfo` | `from domolibrary.classes.DomoDataset.ai_readiness_lineage import LineageEntityInfo` |
| `from domolibrary.classes.DomoDataset import PDPPolicy` | `from domolibrary.classes.DomoDataset.pdp import PDPPolicy` |
| `from domolibrary.classes.DomoDataset import PdpParameter` | `from domolibrary.classes.DomoDataset.pdp import PdpParameter` |
| `from domolibrary.classes.DomoDataset import ViewColumn` | `from domolibrary.classes.DomoDataset.view_definition import ViewColumn` |
| `from domolibrary.classes.DomoDataset import ViewColumnMapping` | `from domolibrary.classes.DomoDataset.view_definition import ViewColumnMapping` |
| `from domolibrary.classes.DomoDataset import ViewDefinition` | `from domolibrary.classes.DomoDataset.view_definition import ViewDefinition` |
| `from domolibrary.classes.DomoDataset import ViewFromItem` | `from domolibrary.classes.DomoDataset.view_definition import ViewFromItem` |
| `from domolibrary.classes.DomoDataset import ViewJoin` | `from domolibrary.classes.DomoDataset.view_definition import ViewJoin` |
| `from domolibrary.classes.DomoDataset import auto_fill_lineage_context` | `from domolibrary.classes.DomoDataset.ai_readiness_lineage import auto_fill_lineage_context` |
| `from domolibrary.classes.DomoDataset import batch_populate_lineage` | `from domolibrary.classes.DomoDataset.ai_readiness_lineage import batch_populate_lineage` |
| `from domolibrary.classes.DomoDataset import generate_lineage_report` | `from domolibrary.classes.DomoDataset.ai_readiness_lineage import generate_lineage_report` |
| `from domolibrary.classes.DomoDataset import validate_relationships` | `from domolibrary.classes.DomoDataset.join_validator import validate_relationships` |

##### `domolibrary.classes.DomoDataset.stream_configs`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoDataset.stream_configs import AWSAthena_StreamConfig` | `from domolibrary.classes.DomoDataset.stream_configs.aws import AWSAthena_StreamConfig` |
| `from domolibrary.classes.DomoDataset.stream_configs import AdobeAnalyticsV2_StreamConfig` | `from domolibrary.classes.DomoDataset.stream_configs.other import AdobeAnalyticsV2_StreamConfig` |
| `from domolibrary.classes.DomoDataset.stream_configs import AmazonAthenaHighBandwidth_StreamConfig` | `from domolibrary.classes.DomoDataset.stream_configs.aws import AmazonAthenaHighBandwidth_StreamConfig` |
| `from domolibrary.classes.DomoDataset.stream_configs import AmazonS3AssumeRole_StreamConfig` | `from domolibrary.classes.DomoDataset.stream_configs.aws import AmazonS3AssumeRole_StreamConfig` |
| `from domolibrary.classes.DomoDataset.stream_configs import CONFORMED_PROPERTIES` | `from domolibrary.classes.DomoDataset.stream_configs._conformed import CONFORMED_PROPERTIES` |
| `from domolibrary.classes.DomoDataset.stream_configs import ConformedProperty` | `from domolibrary.classes.DomoDataset.stream_configs._conformed import ConformedProperty` |
| `from domolibrary.classes.DomoDataset.stream_configs import ConformedPropertyReprMixin` | `from domolibrary.classes.DomoDataset.stream_configs._repr import ConformedPropertyReprMixin` |
| `from domolibrary.classes.DomoDataset.stream_configs import DatasetCopy_StreamConfig` | `from domolibrary.classes.DomoDataset.stream_configs.domo import DatasetCopy_StreamConfig` |
| `from domolibrary.classes.DomoDataset.stream_configs import Default_StreamConfig` | `from domolibrary.classes.DomoDataset.stream_configs._default import Default_StreamConfig` |
| `from domolibrary.classes.DomoDataset.stream_configs import DomoCSV_StreamConfig` | `from domolibrary.classes.DomoDataset.stream_configs.domo import DomoCSV_StreamConfig` |
| `from domolibrary.classes.DomoDataset.stream_configs import GoogleSheets_StreamConfig` | `from domolibrary.classes.DomoDataset.stream_configs.google import GoogleSheets_StreamConfig` |
| `from domolibrary.classes.DomoDataset.stream_configs import GoogleSpreadsheets_StreamConfig` | `from domolibrary.classes.DomoDataset.stream_configs.google import GoogleSpreadsheets_StreamConfig` |
| `from domolibrary.classes.DomoDataset.stream_configs import PostgreSQL_StreamConfig` | `from domolibrary.classes.DomoDataset.stream_configs.other import PostgreSQL_StreamConfig` |
| `from domolibrary.classes.DomoDataset.stream_configs import Qualtrics_StreamConfig` | `from domolibrary.classes.DomoDataset.stream_configs.other import Qualtrics_StreamConfig` |
| `from domolibrary.classes.DomoDataset.stream_configs import SharePointOnline_StreamConfig` | `from domolibrary.classes.DomoDataset.stream_configs.other import SharePointOnline_StreamConfig` |
| `from domolibrary.classes.DomoDataset.stream_configs import SnowflakeKeyPairAuth_StreamConfig` | `from domolibrary.classes.DomoDataset.stream_configs.snowflake import SnowflakeKeyPairAuth_StreamConfig` |
| `from domolibrary.classes.DomoDataset.stream_configs import Snowflake_StreamConfig` | `from domolibrary.classes.DomoDataset.stream_configs.snowflake import Snowflake_StreamConfig` |
| `from domolibrary.classes.DomoDataset.stream_configs import StreamConfig_Base` | `from domolibrary.classes.DomoDataset.stream_configs._base import StreamConfig_Base` |
| `from domolibrary.classes.DomoDataset.stream_configs import Stream_CRUD_Error` | `from domolibrary.routes.dataset.stream import Stream_CRUD_Error` |
| `from domolibrary.classes.DomoDataset.stream_configs import Stream_GET_Error` | `from domolibrary.routes.dataset.stream import Stream_GET_Error` |
| `from domolibrary.classes.DomoDataset.stream_configs import create_stream_repr` | `from domolibrary.classes.DomoDataset.stream_configs._repr import create_stream_repr` |
| `from domolibrary.classes.DomoDataset.stream_configs import get_available_config_keys` | `from domolibrary.classes.DomoDataset.stream_configs._repr import get_available_config_keys` |
| `from domolibrary.classes.DomoDataset.stream_configs import get_conformed_properties_for_repr` | `from domolibrary.classes.DomoDataset.stream_configs._repr import get_conformed_properties_for_repr` |
| `from domolibrary.classes.DomoDataset.stream_configs import get_missing_mappings` | `from domolibrary.classes.DomoDataset.stream_configs._repr import get_missing_mappings` |
| `from domolibrary.classes.DomoDataset.stream_configs import register_stream_config` | `from domolibrary.classes.DomoDataset.stream_configs._base import register_stream_config` |

##### `domolibrary.classes.DomoEverywhere`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoEverywhere import DomoEverywhere` | `from domolibrary.classes.DomoEverywhere.core import DomoEverywhere` |
| `from domolibrary.classes.DomoEverywhere import DomoLineageLink_Publication` | `from domolibrary.classes.DomoEverywhere.lineage import DomoLineageLink_Publication` |
| `from domolibrary.classes.DomoEverywhere import DomoLineageLink_Subscription` | `from domolibrary.classes.DomoEverywhere.lineage import DomoLineageLink_Subscription` |
| `from domolibrary.classes.DomoEverywhere import DomoLineage_Publication` | `from domolibrary.classes.DomoEverywhere.lineage import DomoLineage_Publication` |
| `from domolibrary.classes.DomoEverywhere import DomoLineage_Subscription` | `from domolibrary.classes.DomoEverywhere.lineage import DomoLineage_Subscription` |
| `from domolibrary.classes.DomoEverywhere import DomoPublication` | `from domolibrary.classes.DomoEverywhere.core import DomoPublication` |
| `from domolibrary.classes.DomoEverywhere import DomoPublication_Content` | `from domolibrary.classes.DomoEverywhere.core import DomoPublication_Content` |
| `from domolibrary.classes.DomoEverywhere import DomoPublication_Content_Enum` | `from domolibrary.classes.DomoEverywhere.core import DomoPublication_Content_Enum` |
| `from domolibrary.classes.DomoEverywhere import DomoPublication_UnexpectedContentType` | `from domolibrary.classes.DomoEverywhere.core import DomoPublication_UnexpectedContentType` |
| `from domolibrary.classes.DomoEverywhere import DomoSubscription` | `from domolibrary.classes.DomoEverywhere.core import DomoSubscription` |
| `from domolibrary.classes.DomoEverywhere import DomoSubscription_NoParent` | `from domolibrary.classes.DomoEverywhere.core import DomoSubscription_NoParent` |
| `from domolibrary.classes.DomoEverywhere import DomoSubscription_NoParentAuth` | `from domolibrary.classes.DomoEverywhere.core import DomoSubscription_NoParentAuth` |

##### `domolibrary.classes.DomoGroup`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoGroup import DomoGroup` | `from domolibrary.classes.DomoGroup.core import DomoGroup` |
| `from domolibrary.classes.DomoGroup import DomoGroupError` | `from domolibrary.classes.DomoGroup.exceptions import DomoGroupError` |
| `from domolibrary.classes.DomoGroup import DomoGroups` | `from domolibrary.classes.DomoGroup.core import DomoGroups` |

##### `domolibrary.classes.DomoInstanceConfig`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoInstanceConfig import DomoInstanceConfig` | `from domolibrary.classes.DomoInstanceConfig.core import DomoInstanceConfig` |
| `from domolibrary.classes.DomoInstanceConfig import access_token` | `from domolibrary.classes.DomoInstanceConfig import access_token` |
| `from domolibrary.classes.DomoInstanceConfig import allowlist` | `from domolibrary.classes.DomoInstanceConfig import allowlist` |
| `from domolibrary.classes.DomoInstanceConfig import api_client` | `from domolibrary.classes.DomoInstanceConfig import api_client` |
| `from domolibrary.classes.DomoInstanceConfig import authentication_policies` | `from domolibrary.classes.DomoInstanceConfig import authentication_policies` |
| `from domolibrary.classes.DomoInstanceConfig import bootstrap` | `from domolibrary.classes.DomoInstanceConfig import bootstrap` |
| `from domolibrary.classes.DomoInstanceConfig import brandkit` | `from domolibrary.classes.DomoInstanceConfig import brandkit` |
| `from domolibrary.classes.DomoInstanceConfig import core` | `from domolibrary.classes.DomoInstanceConfig import core` |
| `from domolibrary.classes.DomoInstanceConfig import instance_switcher` | `from domolibrary.classes.DomoInstanceConfig import instance_switcher` |
| `from domolibrary.classes.DomoInstanceConfig import mfa` | `from domolibrary.classes.DomoInstanceConfig import mfa` |
| `from domolibrary.classes.DomoInstanceConfig import role` | `from domolibrary.classes.DomoInstanceConfig import role` |
| `from domolibrary.classes.DomoInstanceConfig import role_grant` | `from domolibrary.classes.DomoInstanceConfig import role_grant` |
| `from domolibrary.classes.DomoInstanceConfig import scheduler_policies` | `from domolibrary.classes.DomoInstanceConfig import scheduler_policies` |
| `from domolibrary.classes.DomoInstanceConfig import sso` | `from domolibrary.classes.DomoInstanceConfig import sso` |
| `from domolibrary.classes.DomoInstanceConfig import toggle` | `from domolibrary.classes.DomoInstanceConfig import toggle` |
| `from domolibrary.classes.DomoInstanceConfig import user_attributes` | `from domolibrary.classes.DomoInstanceConfig import user_attributes` |

##### `domolibrary.classes.DomoJupyter`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoJupyter import DJW_InvalidClass` | `from domolibrary.classes.DomoJupyter.Jupyter import DJW_InvalidClass` |
| `from domolibrary.classes.DomoJupyter import DJW_Search_Error` | `from domolibrary.classes.DomoJupyter.Jupyter import DJW_Search_Error` |
| `from domolibrary.classes.DomoJupyter import DomoJupyterWorkspace` | `from domolibrary.classes.DomoJupyter.Jupyter import DomoJupyterWorkspace` |
| `from domolibrary.classes.DomoJupyter import DomoJupyterWorkspaces` | `from domolibrary.classes.DomoJupyter.Jupyter import DomoJupyterWorkspaces` |
| `from domolibrary.classes.DomoJupyter import DomoJupyter_Account` | `from domolibrary.classes.DomoJupyter.Account import DomoJupyter_Account` |
| `from domolibrary.classes.DomoJupyter import DomoJupyter_Content` | `from domolibrary.classes.DomoJupyter.Content import DomoJupyter_Content` |
| `from domolibrary.classes.DomoJupyter import DomoJupyter_DataSource` | `from domolibrary.classes.DomoJupyter.DataSource import DomoJupyter_DataSource` |
| `from domolibrary.classes.DomoJupyter import JupyterNotebook` | `from domolibrary.classes.DomoJupyter.Content import JupyterNotebook` |

##### `domolibrary.classes.DomoObjective`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoObjective import DomoKeyResult` | `from domolibrary.classes.DomoObjective.key_result import DomoKeyResult` |
| `from domolibrary.classes.DomoObjective import DomoKeyResults` | `from domolibrary.classes.DomoObjective.key_result import DomoKeyResults` |
| `from domolibrary.classes.DomoObjective import DomoObjective` | `from domolibrary.classes.DomoObjective.core import DomoObjective` |
| `from domolibrary.classes.DomoObjective import DomoObjectiveTag` | `from domolibrary.classes.DomoObjective.tag import DomoObjectiveTag` |
| `from domolibrary.classes.DomoObjective import DomoObjectiveTags` | `from domolibrary.classes.DomoObjective.tag import DomoObjectiveTags` |
| `from domolibrary.classes.DomoObjective import DomoObjective_NoMatchError` | `from domolibrary.classes.DomoObjective.core import DomoObjective_NoMatchError` |
| `from domolibrary.classes.DomoObjective import DomoObjectives` | `from domolibrary.classes.DomoObjective.core import DomoObjectives` |

##### `domolibrary.classes.DomoPage`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoPage import DomoLineageLink_Page` | `from domolibrary.classes.DomoPage.lineage import DomoLineageLink_Page` |
| `from domolibrary.classes.DomoPage import DomoLineage_Page` | `from domolibrary.classes.DomoPage.lineage import DomoLineage_Page` |
| `from domolibrary.classes.DomoPage import DomoPage` | `from domolibrary.classes.DomoPage.core import DomoPage` |
| `from domolibrary.classes.DomoPage import DomoPageAccessController` | `from domolibrary.classes.DomoPage.access_controller import DomoPageAccessController` |
| `from domolibrary.classes.DomoPage import DomoPageLayout` | `from domolibrary.classes.DomoPage.layout import DomoPageLayout` |
| `from domolibrary.classes.DomoPage import DomoPage_Default` | `from domolibrary.classes.DomoPage.core import DomoPage_Default` |
| `from domolibrary.classes.DomoPage import DomoPage_GetRecursive` | `from domolibrary.classes.DomoPage.exceptions import DomoPage_GetRecursive` |
| `from domolibrary.classes.DomoPage import DomoPages` | `from domolibrary.classes.DomoPage.core import DomoPages` |
| `from domolibrary.classes.DomoPage import Page_NoAccess` | `from domolibrary.classes.DomoPage.exceptions import Page_NoAccess` |

##### `domolibrary.classes.DomoSandbox`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoSandbox import DomoRepository` | `from domolibrary.classes.DomoSandbox.core import DomoRepository` |
| `from domolibrary.classes.DomoSandbox import DomoSandbox` | `from domolibrary.classes.DomoSandbox.core import DomoSandbox` |
| `from domolibrary.classes.DomoSandbox import Sandbox_CRUD_Error` | `from domolibrary.routes.sandbox import Sandbox_CRUD_Error` |
| `from domolibrary.classes.DomoSandbox import Sandbox_GET_Error` | `from domolibrary.routes.sandbox import Sandbox_GET_Error` |

##### `domolibrary.classes.DomoVariable`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoVariable import DomoVariable` | `from domolibrary.classes.DomoVariable.core import DomoVariable` |
| `from domolibrary.classes.DomoVariable import DomoVariables` | `from domolibrary.classes.DomoVariable.core import DomoVariables` |

##### `domolibrary.classes.DomoWorkflow`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow` | `from domolibrary.classes.DomoWorkflow.core import DomoWorkflow` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow_Definition` | `from domolibrary.classes.DomoWorkflow.definition import DomoWorkflow_Definition` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow_DeployedVersionError` | `from domolibrary.classes.DomoWorkflow.core import DomoWorkflow_DeployedVersionError` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow_Design` | `from domolibrary.classes.DomoWorkflow.design import DomoWorkflow_Design` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow_Edge` | `from domolibrary.classes.DomoWorkflow.tile.edge import DomoWorkflow_Edge` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow_Parameter` | `from domolibrary.classes.DomoWorkflow.parameter import DomoWorkflow_Parameter` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow_Tile` | `from domolibrary.classes.DomoWorkflow.tile.base import DomoWorkflow_Tile` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow_Tile_CodeEngine` | `from domolibrary.classes.DomoWorkflow.tile.code_engine import DomoWorkflow_Tile_CodeEngine` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow_Tile_Conditional` | `from domolibrary.classes.DomoWorkflow.tile.conditional import DomoWorkflow_Tile_Conditional` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow_Tile_End` | `from domolibrary.classes.DomoWorkflow.tile.end import DomoWorkflow_Tile_End` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow_Tile_ServiceTask` | `from domolibrary.classes.DomoWorkflow.tile.service_task import DomoWorkflow_Tile_ServiceTask` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow_Tile_Start` | `from domolibrary.classes.DomoWorkflow.tile.start import DomoWorkflow_Tile_Start` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow_Tile_Unknown` | `from domolibrary.classes.DomoWorkflow.tile.base import DomoWorkflow_Tile_Unknown` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow_Trigger_Timer` | `from domolibrary.classes.DomoWorkflow.trigger import DomoWorkflow_Trigger_Timer` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow_Version` | `from domolibrary.classes.DomoWorkflow.version import DomoWorkflow_Version` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflow_Versions` | `from domolibrary.classes.DomoWorkflow.version import DomoWorkflow_Versions` |
| `from domolibrary.classes.DomoWorkflow import DomoWorkflows` | `from domolibrary.classes.DomoWorkflow.core import DomoWorkflows` |

##### `domolibrary.classes.DomoWorkflow.tile`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.DomoWorkflow.tile import DomoWorkflow_Edge` | `from domolibrary.classes.DomoWorkflow.tile.edge import DomoWorkflow_Edge` |
| `from domolibrary.classes.DomoWorkflow.tile import DomoWorkflow_Tile` | `from domolibrary.classes.DomoWorkflow.tile.base import DomoWorkflow_Tile` |
| `from domolibrary.classes.DomoWorkflow.tile import DomoWorkflow_Tile_AiAgent` | `from domolibrary.classes.DomoWorkflow.tile.misc import DomoWorkflow_Tile_AiAgent` |
| `from domolibrary.classes.DomoWorkflow.tile import DomoWorkflow_Tile_CodeEngine` | `from domolibrary.classes.DomoWorkflow.tile.code_engine import DomoWorkflow_Tile_CodeEngine` |
| `from domolibrary.classes.DomoWorkflow.tile import DomoWorkflow_Tile_Conditional` | `from domolibrary.classes.DomoWorkflow.tile.conditional import DomoWorkflow_Tile_Conditional` |
| `from domolibrary.classes.DomoWorkflow.tile import DomoWorkflow_Tile_DatasetQuery` | `from domolibrary.classes.DomoWorkflow.tile.misc import DomoWorkflow_Tile_DatasetQuery` |
| `from domolibrary.classes.DomoWorkflow.tile import DomoWorkflow_Tile_Empty` | `from domolibrary.classes.DomoWorkflow.tile.misc import DomoWorkflow_Tile_Empty` |
| `from domolibrary.classes.DomoWorkflow.tile import DomoWorkflow_Tile_End` | `from domolibrary.classes.DomoWorkflow.tile.end import DomoWorkflow_Tile_End` |
| `from domolibrary.classes.DomoWorkflow.tile import DomoWorkflow_Tile_Parallel` | `from domolibrary.classes.DomoWorkflow.tile.misc import DomoWorkflow_Tile_Parallel` |
| `from domolibrary.classes.DomoWorkflow.tile import DomoWorkflow_Tile_ServiceTask` | `from domolibrary.classes.DomoWorkflow.tile.service_task import DomoWorkflow_Tile_ServiceTask` |
| `from domolibrary.classes.DomoWorkflow.tile import DomoWorkflow_Tile_Start` | `from domolibrary.classes.DomoWorkflow.tile.start import DomoWorkflow_Tile_Start` |
| `from domolibrary.classes.DomoWorkflow.tile import DomoWorkflow_Tile_Unknown` | `from domolibrary.classes.DomoWorkflow.tile.base import DomoWorkflow_Tile_Unknown` |
| `from domolibrary.classes.DomoWorkflow.tile import DomoWorkflow_Tile_UserTask` | `from domolibrary.classes.DomoWorkflow.tile.misc import DomoWorkflow_Tile_UserTask` |
| `from domolibrary.classes.DomoWorkflow.tile import register_tile_type` | `from domolibrary.classes.DomoWorkflow.tile.base import register_tile_type` |

##### `domolibrary.classes.subentity`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.subentity import ColumnDirectness` | `from domolibrary.classes.subentity.column_relationship import ColumnDirectness` |
| `from domolibrary.classes.subentity import ColumnRelationship` | `from domolibrary.classes.subentity.column_relationship import ColumnRelationship` |
| `from domolibrary.classes.subentity import ColumnTransformationType` | `from domolibrary.classes.subentity.column_relationship import ColumnTransformationType` |
| `from domolibrary.classes.subentity import DomoAccessRelationshipController` | `from domolibrary.classes.subentity.Relationships import DomoAccessRelationshipController` |
| `from domolibrary.classes.subentity import DomoCertification` | `from domolibrary.classes.subentity.certification import DomoCertification` |
| `from domolibrary.classes.subentity import DomoLineage` | `from domolibrary.classes.subentity.lineage.base import DomoLineage` |
| `from domolibrary.classes.subentity import DomoLineage_Link` | `from domolibrary.classes.subentity.lineage.lineage_link import DomoLineage_Link` |
| `from domolibrary.classes.subentity import DomoMembershipRelationshipController` | `from domolibrary.classes.subentity.Relationships import DomoMembershipRelationshipController` |
| `from domolibrary.classes.subentity import DomoRelationshipController` | `from domolibrary.classes.subentity.Relationships import DomoRelationshipController` |
| `from domolibrary.classes.subentity import DomoRelationshipManager` | `from domolibrary.classes.subentity.Relationships import DomoRelationshipManager` |
| `from domolibrary.classes.subentity import DomoSchedule_Base` | `from domolibrary.classes.subentity.schedule import DomoSchedule_Base` |
| `from domolibrary.classes.subentity import DomoTags` | `from domolibrary.classes.subentity.tags import DomoTags` |
| `from domolibrary.classes.subentity import DomoTrigger` | `from domolibrary.classes.subentity.trigger import DomoTrigger` |
| `from domolibrary.classes.subentity import DomoTriggerCondition` | `from domolibrary.classes.subentity.trigger import DomoTriggerCondition` |
| `from domolibrary.classes.subentity import DomoTriggerEvent_Base` | `from domolibrary.classes.subentity.trigger import DomoTriggerEvent_Base` |
| `from domolibrary.classes.subentity import DomoTriggerEvent_DatasetUpdated` | `from domolibrary.classes.subentity.trigger import DomoTriggerEvent_DatasetUpdated` |
| `from domolibrary.classes.subentity import DomoTriggerEvent_Schedule` | `from domolibrary.classes.subentity.trigger import DomoTriggerEvent_Schedule` |
| `from domolibrary.classes.subentity import DomoTriggerSettings` | `from domolibrary.classes.subentity.trigger import DomoTriggerSettings` |
| `from domolibrary.classes.subentity import EntityType` | `from domolibrary.classes.subentity.Relationships import EntityType` |
| `from domolibrary.classes.subentity import FederatedLineageAuthRequiredError` | `from domolibrary.classes.subentity.lineage.base import FederatedLineageAuthRequiredError` |
| `from domolibrary.classes.subentity import FederationContext` | `from domolibrary.classes.subentity.lineage.federation_context import FederationContext` |
| `from domolibrary.classes.subentity import PublishResolver` | `from domolibrary.classes.subentity.lineage.publish_resolver import PublishResolver` |
| `from domolibrary.classes.subentity import Relationship` | `from domolibrary.classes.subentity.Relationships import Relationship` |
| `from domolibrary.classes.subentity import RelationshipSummary` | `from domolibrary.classes.subentity.Relationships import RelationshipSummary` |
| `from domolibrary.classes.subentity import RelationshipType` | `from domolibrary.classes.subentity.Relationships import RelationshipType` |
| `from domolibrary.classes.subentity import TriggerEventType` | `from domolibrary.classes.subentity.trigger import TriggerEventType` |
| `from domolibrary.classes.subentity import get_lineage_type` | `from domolibrary.classes.subentity.lineage.base import get_lineage_type` |
| `from domolibrary.classes.subentity import register_lineage` | `from domolibrary.classes.subentity.lineage.base import register_lineage` |
| `from domolibrary.classes.subentity import register_lineage_link` | `from domolibrary.classes.subentity.lineage.lineage_link import register_lineage_link` |
| `from domolibrary.classes.subentity import register_lineage_type` | `from domolibrary.classes.subentity.lineage.base import register_lineage_type` |

##### `domolibrary.classes.subentity.lineage`

| Old import | Import now |
| --- | --- |
| `from domolibrary.classes.subentity.lineage import DomoLineage` | `from domolibrary.classes.subentity.lineage.base import DomoLineage` |
| `from domolibrary.classes.subentity.lineage import DomoLineage_Link` | `from domolibrary.classes.subentity.lineage.lineage_link import DomoLineage_Link` |
| `from domolibrary.classes.subentity.lineage import FederatedLineageAuthRequiredError` | `from domolibrary.classes.subentity.lineage.base import FederatedLineageAuthRequiredError` |
| `from domolibrary.classes.subentity.lineage import FederationContext` | `from domolibrary.classes.subentity.lineage.federation_context import FederationContext` |
| `from domolibrary.classes.subentity.lineage import LineageEdge` | `from domolibrary.classes.subentity.lineage.graph import LineageEdge` |
| `from domolibrary.classes.subentity.lineage import LineageGraph` | `from domolibrary.classes.subentity.lineage.graph import LineageGraph` |
| `from domolibrary.classes.subentity.lineage import LineageNode` | `from domolibrary.classes.subentity.lineage.graph import LineageNode` |
| `from domolibrary.classes.subentity.lineage import PublishResolver` | `from domolibrary.classes.subentity.lineage.publish_resolver import PublishResolver` |
| `from domolibrary.classes.subentity.lineage import PublisherResolution` | `from domolibrary.classes.subentity.lineage.base import PublisherResolution` |
| `from domolibrary.classes.subentity.lineage import _LINEAGE_IMPORT_MAP` | removed (lineage classes are found through the entity module that registers them) |
| `from domolibrary.classes.subentity.lineage import _get_lineage_link_class` | `from domolibrary.classes.subentity.lineage.lineage_link import _get_lineage_link_class` |
| `from domolibrary.classes.subentity.lineage import _map_entity_type` | `from domolibrary.classes.subentity.lineage.lineage_link import _map_entity_type` |
| `from domolibrary.classes.subentity.lineage import get_lineage_type` | `from domolibrary.classes.subentity.lineage.base import get_lineage_type` |
| `from domolibrary.classes.subentity.lineage import lineage_link` | `from domolibrary.classes.subentity.lineage import lineage_link` |
| `from domolibrary.classes.subentity.lineage import register_lineage` | `from domolibrary.classes.subentity.lineage.base import register_lineage` |
| `from domolibrary.classes.subentity.lineage import register_lineage_link` | `from domolibrary.classes.subentity.lineage.lineage_link import register_lineage_link` |
| `from domolibrary.classes.subentity.lineage import register_lineage_type` | `from domolibrary.classes.subentity.lineage.base import register_lineage_type` |

##### `domolibrary.client`

| Old import | Import now |
| --- | --- |
| `from domolibrary.client import RouteContext` | `from domolibrary.client.context import RouteContext` |

##### `domolibrary.integrations`

| Old import | Import now |
| --- | --- |
| `from domolibrary.integrations import Automation` | `from domolibrary.integrations import Automation` |
| `from domolibrary.integrations import DeployAccount` | `from domolibrary.integrations.DeployAccount import DeployAccount` |
| `from domolibrary.integrations import DescribeDataflowArtifactError` | `from domolibrary.integrations.DescribeDataflowArtifacts import DescribeDataflowArtifactError` |
| `from domolibrary.integrations import DescribeDataflowArtifactNotFoundError` | `from domolibrary.integrations.DescribeDataflowArtifacts import DescribeDataflowArtifactNotFoundError` |
| `from domolibrary.integrations import DescribeDataflowArtifactPermissionError` | `from domolibrary.integrations.DescribeDataflowArtifacts import DescribeDataflowArtifactPermissionError` |
| `from domolibrary.integrations import DescribeDataflowArtifactService` | `from domolibrary.integrations.DescribeDataflowArtifacts import DescribeDataflowArtifactService` |
| `from domolibrary.integrations import DomoDataflowAnalyzer` | `from domolibrary.integrations.DomoDataflowAnalyzer import DomoDataflowAnalyzer` |
| `from domolibrary.integrations import MermaidDiagram` | `from domolibrary.integrations.graphs.mermaid.mermaid_diagram import MermaidDiagram` |
| `from domolibrary.integrations import MermaidNode` | `from domolibrary.integrations.graphs.mermaid.mermaid_node import MermaidNode` |
| `from domolibrary.integrations import MermaidRelationship` | `from domolibrary.integrations.graphs.mermaid.mermaid_relationship import MermaidRelationship` |
| `from domolibrary.integrations import RoleHierarchy` | `from domolibrary.integrations import RoleHierarchy` |
| `from domolibrary.integrations import auth` | `from domolibrary.integrations import auth` |
| `from domolibrary.integrations import auth_utils` | `from domolibrary.integrations import auth_utils` |
| `from domolibrary.integrations import get_auth_from_codeengine` | `from domolibrary.integrations.auth_utils import get_auth_from_codeengine` |
| `from domolibrary.integrations import get_auth_with_providers` | `from domolibrary.integrations.auth.core import get_auth_with_providers` |
| `from domolibrary.integrations import shortcut_fn` | `from domolibrary.integrations import shortcut_fn` |

##### `domolibrary.integrations.auth`

| Old import | Import now |
| --- | --- |
| `from domolibrary.integrations.auth import AuthMethod` | `from domolibrary.integrations.auth.types import AuthMethod` |
| `from domolibrary.integrations.auth import AuthProvider` | `from domolibrary.integrations.auth.core import AuthProvider` |
| `from domolibrary.integrations.auth import AuthResult` | `from domolibrary.integrations.auth.core import AuthResult` |
| `from domolibrary.integrations.auth import CodeEngineAuthProvider` | `from domolibrary.integrations.auth.providers import CodeEngineAuthProvider` |
| `from domolibrary.integrations.auth import EnvironmentAuthProvider` | `from domolibrary.integrations.auth.providers import EnvironmentAuthProvider` |
| `from domolibrary.integrations.auth import OnePasswordAuthProvider` | `from domolibrary.integrations.auth.providers import OnePasswordAuthProvider` |
| `from domolibrary.integrations.auth import get_auth_with_providers` | `from domolibrary.integrations.auth.core import get_auth_with_providers` |

##### `domolibrary.integrations.graphs`

| Old import | Import now |
| --- | --- |
| `from domolibrary.integrations.graphs import GraphConverter` | `from domolibrary.integrations.graphs.converter import GraphConverter` |
| `from domolibrary.integrations.graphs import LineageEdge` | `from domolibrary.classes.subentity.lineage.graph import LineageEdge` |
| `from domolibrary.integrations.graphs import LineageGraph` | `from domolibrary.classes.subentity.lineage.graph import LineageGraph` |
| `from domolibrary.integrations.graphs import LineageNode` | `from domolibrary.classes.subentity.lineage.graph import LineageNode` |
| `from domolibrary.integrations.graphs import MermaidConverter` | `from domolibrary.integrations.graphs.mermaid.mermaid_converter import MermaidConverter` |
| `from domolibrary.integrations.graphs import MermaidDiagram` | `from domolibrary.integrations.graphs.mermaid.mermaid_diagram import MermaidDiagram` |
| `from domolibrary.integrations.graphs import MermaidNode` | `from domolibrary.integrations.graphs.mermaid.mermaid_node import MermaidNode` |
| `from domolibrary.integrations.graphs import MermaidRelationship` | `from domolibrary.integrations.graphs.mermaid.mermaid_relationship import MermaidRelationship` |
| `from domolibrary.integrations.graphs import Neo4jConverter` | `from domolibrary.integrations.graphs.neo4j_converter import Neo4jConverter` |

##### `domolibrary.integrations.graphs.mermaid`

| Old import | Import now |
| --- | --- |
| `from domolibrary.integrations.graphs.mermaid import ColumnRelationshipERConverter` | `from domolibrary.integrations.graphs.mermaid.column_relationship_erd_converter import ColumnRelationshipERConverter` |
| `from domolibrary.integrations.graphs.mermaid import MermaidConverter` | `from domolibrary.integrations.graphs.mermaid.mermaid_converter import MermaidConverter` |
| `from domolibrary.integrations.graphs.mermaid import MermaidDiagram` | `from domolibrary.integrations.graphs.mermaid.mermaid_diagram import MermaidDiagram` |
| `from domolibrary.integrations.graphs.mermaid import MermaidERColumn` | `from domolibrary.integrations.graphs.mermaid.mermaid_erd import MermaidERColumn` |
| `from domolibrary.integrations.graphs.mermaid import MermaidERDiagram` | `from domolibrary.integrations.graphs.mermaid.mermaid_erd import MermaidERDiagram` |
| `from domolibrary.integrations.graphs.mermaid import MermaidEREntity` | `from domolibrary.integrations.graphs.mermaid.mermaid_erd import MermaidEREntity` |
| `from domolibrary.integrations.graphs.mermaid import MermaidERRelationship` | `from domolibrary.integrations.graphs.mermaid.mermaid_erd import MermaidERRelationship` |
| `from domolibrary.integrations.graphs.mermaid import MermaidNode` | `from domolibrary.integrations.graphs.mermaid.mermaid_node import MermaidNode` |
| `from domolibrary.integrations.graphs.mermaid import MermaidRelationship` | `from domolibrary.integrations.graphs.mermaid.mermaid_relationship import MermaidRelationship` |
| `from domolibrary.integrations.graphs.mermaid import _resolve_entity_name` | `from domolibrary.integrations.graphs.mermaid.mermaid_node import _resolve_entity_name` |

##### `domolibrary.integrations.osi`

| Old import | Import now |
| --- | --- |
| `from domolibrary.integrations.osi import DataModelConverter` | `from domolibrary.integrations.osi.data_model_converter import DataModelConverter` |
| `from domolibrary.integrations.osi import DsvConverter` | `from domolibrary.integrations.osi.dsv_converter import DsvConverter` |
| `from domolibrary.integrations.osi import OsiDimension` | `from domolibrary.integrations.osi.models import OsiDimension` |
| `from domolibrary.integrations.osi import OsiEntity` | `from domolibrary.integrations.osi.models import OsiEntity` |
| `from domolibrary.integrations.osi import OsiMermaidConverter` | `from domolibrary.integrations.osi.mermaid_converter import OsiMermaidConverter` |
| `from domolibrary.integrations.osi import OsiMetric` | `from domolibrary.integrations.osi.models import OsiMetric` |
| `from domolibrary.integrations.osi import OsiRelationship` | `from domolibrary.integrations.osi.models import OsiRelationship` |
| `from domolibrary.integrations.osi import OsiSemanticModel` | `from domolibrary.integrations.osi.models import OsiSemanticModel` |
| `from domolibrary.integrations.osi import SemanticConverter` | `from domolibrary.integrations.osi.converter import SemanticConverter` |
| `from domolibrary.integrations.osi import UnresolvedBeastModeReferenceError` | `from domolibrary.integrations.osi.base_converter import UnresolvedBeastModeReferenceError` |
| `from domolibrary.integrations.osi import from_domo_semantic_model` | `from domolibrary.integrations.osi.from_domo import from_domo_semantic_model` |

##### `domolibrary.models`

| Old import | Import now |
| --- | --- |
| `from domolibrary.models import AccountResponse` | `from domolibrary.models.account import AccountResponse` |
| `from domolibrary.models import ActivityLogTypeResponse` | `from domolibrary.models.activity_log import ActivityLogTypeResponse` |
| `from domolibrary.models import AiSettingsResponse` | `from domolibrary.models.ai import AiSettingsResponse` |
| `from domolibrary.models import AppDbDatastoreResponse` | `from domolibrary.models.appdb import AppDbDatastoreResponse` |
| `from domolibrary.models import ApplicationResponse` | `from domolibrary.models.application import ApplicationResponse` |
| `from domolibrary.models import CardResponse` | `from domolibrary.models.card import CardResponse` |
| `from domolibrary.models import CodeEnginePackageResponse` | `from domolibrary.models.codeengine import CodeEnginePackageResponse` |
| `from domolibrary.models import DataflowResponse` | `from domolibrary.models.dataflow import DataflowResponse` |
| `from domolibrary.models import DatasetColumnResponse` | `from domolibrary.models.dataset import DatasetColumnResponse` |
| `from domolibrary.models import DatasetPermissionEntryResponse` | `from domolibrary.models.dataset import DatasetPermissionEntryResponse` |
| `from domolibrary.models import DatasetPermissionsResponse` | `from domolibrary.models.dataset import DatasetPermissionsResponse` |
| `from domolibrary.models import DatasetSchemaResponse` | `from domolibrary.models.dataset import DatasetSchemaResponse` |
| `from domolibrary.models import DatasetTableResponse` | `from domolibrary.models.dataset import DatasetTableResponse` |
| `from domolibrary.models import FilesetResponse` | `from domolibrary.models.fileset import FilesetResponse` |
| `from domolibrary.models import GrantResponse` | `from domolibrary.models.grant import GrantResponse` |
| `from domolibrary.models import GroupResponse` | `from domolibrary.models.group import GroupResponse` |
| `from domolibrary.models import JupyterSettingsResponse` | `from domolibrary.models.jupyter import JupyterSettingsResponse` |
| `from domolibrary.models import PageResponse` | `from domolibrary.models.page import PageResponse` |
| `from domolibrary.models import PdpPolicyResponse` | `from domolibrary.models.pdp import PdpPolicyResponse` |
| `from domolibrary.models import PublicationResponse` | `from domolibrary.models.publication import PublicationResponse` |
| `from domolibrary.models import RoleResponse` | `from domolibrary.models.role import RoleResponse` |
| `from domolibrary.models import SandboxConfigResponse` | `from domolibrary.models.sandbox import SandboxConfigResponse` |
| `from domolibrary.models import StreamResponse` | `from domolibrary.models.stream import StreamResponse` |
| `from domolibrary.models import UserResponse` | `from domolibrary.models.user import UserResponse` |
| `from domolibrary.models import WorkflowResponse` | `from domolibrary.models.workflow import WorkflowResponse` |

##### `domolibrary.routes.account`

| Old import | Import now |
| --- | --- |
| `from domolibrary.routes.account import Access` | `from domolibrary.routes.account.access import Access` |
| `from domolibrary.routes.account import AccountAccess` | `from domolibrary.routes.account.access import AccountAccess` |
| `from domolibrary.routes.account import AccountAccess_v1` | `from domolibrary.routes.account.access import AccountAccess_v1` |
| `from domolibrary.routes.account import AccountNoMatchError` | `from domolibrary.routes.account.exceptions import AccountNoMatchError` |
| `from domolibrary.routes.account import AccountSharing_Error` | `from domolibrary.routes.account.exceptions import AccountSharing_Error` |
| `from domolibrary.routes.account import Account_CRUD_Error` | `from domolibrary.routes.account.exceptions import Account_CRUD_Error` |
| `from domolibrary.routes.account import Account_Config_Error` | `from domolibrary.routes.account.exceptions import Account_Config_Error` |
| `from domolibrary.routes.account import Account_CreateParams_Error` | `from domolibrary.routes.account.exceptions import Account_CreateParams_Error` |
| `from domolibrary.routes.account import Account_GET_Error` | `from domolibrary.routes.account.exceptions import Account_GET_Error` |
| `from domolibrary.routes.account import SearchAccountNotFoundError` | `from domolibrary.routes.account.exceptions import SearchAccountNotFoundError` |
| `from domolibrary.routes.account import create_account` | `from domolibrary.routes.account.crud import create_account` |
| `from domolibrary.routes.account import create_oauth_account` | `from domolibrary.routes.account.crud import create_oauth_account` |
| `from domolibrary.routes.account import delete_account` | `from domolibrary.routes.account.crud import delete_account` |
| `from domolibrary.routes.account import delete_oauth_account` | `from domolibrary.routes.account.crud import delete_oauth_account` |
| `from domolibrary.routes.account import generate_create_account_body` | `from domolibrary.routes.account.crud import generate_create_account_body` |
| `from domolibrary.routes.account import generate_create_oauth_account_body` | `from domolibrary.routes.account.crud import generate_create_oauth_account_body` |
| `from domolibrary.routes.account import generate_share_account_payload` | `from domolibrary.routes.account.access import generate_share_account_payload` |
| `from domolibrary.routes.account import generate_share_account_v1_payload` | `from domolibrary.routes.account.access import generate_share_account_v1_payload` |
| `from domolibrary.routes.account import generate_share_account_v2_payload` | `from domolibrary.routes.account.access import generate_share_account_v2_payload` |
| `from domolibrary.routes.account import get_account_accesslist` | `from domolibrary.routes.account.access import get_account_accesslist` |
| `from domolibrary.routes.account import get_account_by_id` | `from domolibrary.routes.account.core import get_account_by_id` |
| `from domolibrary.routes.account import get_account_config` | `from domolibrary.routes.account.config import get_account_config` |
| `from domolibrary.routes.account import get_accounts` | `from domolibrary.routes.account.core import get_accounts` |
| `from domolibrary.routes.account import get_available_data_providers` | `from domolibrary.routes.account.core import get_available_data_providers` |
| `from domolibrary.routes.account import get_oauth_account_accesslist` | `from domolibrary.routes.account.access import get_oauth_account_accesslist` |
| `from domolibrary.routes.account import get_oauth_account_by_id` | `from domolibrary.routes.account.oauth import get_oauth_account_by_id` |
| `from domolibrary.routes.account import get_oauth_account_config` | `from domolibrary.routes.account.config import get_oauth_account_config` |
| `from domolibrary.routes.account import get_oauth_accounts` | `from domolibrary.routes.account.oauth import get_oauth_accounts` |
| `from domolibrary.routes.account import share_account` | `from domolibrary.routes.account.access import share_account` |
| `from domolibrary.routes.account import share_account_v1` | `from domolibrary.routes.account.access import share_account_v1` |
| `from domolibrary.routes.account import share_oauth_account` | `from domolibrary.routes.account.access import share_oauth_account` |
| `from domolibrary.routes.account import update_account_config` | `from domolibrary.routes.account.config import update_account_config` |
| `from domolibrary.routes.account import update_account_name` | `from domolibrary.routes.account.crud import update_account_name` |
| `from domolibrary.routes.account import update_oauth_account_config` | `from domolibrary.routes.account.config import update_oauth_account_config` |
| `from domolibrary.routes.account import update_oauth_account_name` | `from domolibrary.routes.account.crud import update_oauth_account_name` |

##### `domolibrary.routes.alerts`

| Old import | Import now |
| --- | --- |
| `from domolibrary.routes.alerts import Alert_CRUD_Error` | `from domolibrary.routes.alerts.exceptions import Alert_CRUD_Error` |
| `from domolibrary.routes.alerts import Alert_GET_Error` | `from domolibrary.routes.alerts.exceptions import Alert_GET_Error` |
| `from domolibrary.routes.alerts import create_alert` | `from domolibrary.routes.alerts.crud import create_alert` |
| `from domolibrary.routes.alerts import delete_alert` | `from domolibrary.routes.alerts.crud import delete_alert` |
| `from domolibrary.routes.alerts import get_alert` | `from domolibrary.routes.alerts.core import get_alert` |
| `from domolibrary.routes.alerts import get_alert_evaluations` | `from domolibrary.routes.alerts.core import get_alert_evaluations` |
| `from domolibrary.routes.alerts import get_owned_alerts` | `from domolibrary.routes.alerts.ownership import get_owned_alerts` |
| `from domolibrary.routes.alerts import list_alerts` | `from domolibrary.routes.alerts.core import list_alerts` |
| `from domolibrary.routes.alerts import share_alert` | `from domolibrary.routes.alerts.crud import share_alert` |
| `from domolibrary.routes.alerts import transfer_alerts` | `from domolibrary.routes.alerts.ownership import transfer_alerts` |
| `from domolibrary.routes.alerts import update_alert` | `from domolibrary.routes.alerts.crud import update_alert` |
| `from domolibrary.routes.alerts import update_alert_message_template` | `from domolibrary.routes.alerts.crud import update_alert_message_template` |
| `from domolibrary.routes.alerts import update_alert_owner` | `from domolibrary.routes.alerts.ownership import update_alert_owner` |
| `from domolibrary.routes.alerts import update_alert_rules` | `from domolibrary.routes.alerts.crud import update_alert_rules` |

##### `domolibrary.routes.appdb`

| Old import | Import now |
| --- | --- |
| `from domolibrary.routes.appdb import AppDb_CRUD_Error` | `from domolibrary.routes.appdb.exceptions import AppDb_CRUD_Error` |
| `from domolibrary.routes.appdb import AppDb_GET_Error` | `from domolibrary.routes.appdb.exceptions import AppDb_GET_Error` |
| `from domolibrary.routes.appdb import Collection_Permission_Enum` | `from domolibrary.routes.appdb.collections import Collection_Permission_Enum` |
| `from domolibrary.routes.appdb import SearchAppDbNotFoundError` | `from domolibrary.routes.appdb.exceptions import SearchAppDbNotFoundError` |
| `from domolibrary.routes.appdb import check_user_edit_permission` | `from domolibrary.routes.appdb.collections import check_user_edit_permission` |
| `from domolibrary.routes.appdb import create_collection` | `from domolibrary.routes.appdb.collections import create_collection` |
| `from domolibrary.routes.appdb import create_collection_and_datastore` | `from domolibrary.routes.appdb.collections import create_collection_and_datastore` |
| `from domolibrary.routes.appdb import create_datastore` | `from domolibrary.routes.appdb.datastores import create_datastore` |
| `from domolibrary.routes.appdb import create_document` | `from domolibrary.routes.appdb.documents import create_document` |
| `from domolibrary.routes.appdb import create_documents_bulk` | `from domolibrary.routes.appdb.documents import create_documents_bulk` |
| `from domolibrary.routes.appdb import delete_collection` | `from domolibrary.routes.appdb.collections import delete_collection` |
| `from domolibrary.routes.appdb import delete_datastore` | `from domolibrary.routes.appdb.datastores import delete_datastore` |
| `from domolibrary.routes.appdb import delete_document` | `from domolibrary.routes.appdb.documents import delete_document` |
| `from domolibrary.routes.appdb import delete_documents_bulk` | `from domolibrary.routes.appdb.documents import delete_documents_bulk` |
| `from domolibrary.routes.appdb import download_documents` | `from domolibrary.routes.appdb.documents import download_documents` |
| `from domolibrary.routes.appdb import get_collection_by_id` | `from domolibrary.routes.appdb.collections import get_collection_by_id` |
| `from domolibrary.routes.appdb import get_collection_document_by_id` | `from domolibrary.routes.appdb.documents import get_collection_document_by_id` |
| `from domolibrary.routes.appdb import get_collection_permissions` | `from domolibrary.routes.appdb.collections import get_collection_permissions` |
| `from domolibrary.routes.appdb import get_collections` | `from domolibrary.routes.appdb.collections import get_collections` |
| `from domolibrary.routes.appdb import get_collections_from_datastore` | `from domolibrary.routes.appdb.datastores import get_collections_from_datastore` |
| `from domolibrary.routes.appdb import get_datastore_by_id` | `from domolibrary.routes.appdb.datastores import get_datastore_by_id` |
| `from domolibrary.routes.appdb import get_datastore_cards` | `from domolibrary.routes.appdb.datastores import get_datastore_cards` |
| `from domolibrary.routes.appdb import get_datastores` | `from domolibrary.routes.appdb.datastores import get_datastores` |
| `from domolibrary.routes.appdb import get_documents_from_collection` | `from domolibrary.routes.appdb.documents import get_documents_from_collection` |
| `from domolibrary.routes.appdb import import_documents` | `from domolibrary.routes.appdb.documents import import_documents` |
| `from domolibrary.routes.appdb import modify_collection_permissions` | `from domolibrary.routes.appdb.collections import modify_collection_permissions` |
| `from domolibrary.routes.appdb import remove_collection_access` | `from domolibrary.routes.appdb.collections import remove_collection_access` |
| `from domolibrary.routes.appdb import search_collections` | `from domolibrary.routes.appdb.collections import search_collections` |
| `from domolibrary.routes.appdb import set_single_collection_permission` | `from domolibrary.routes.appdb.collections import set_single_collection_permission` |
| `from domolibrary.routes.appdb import update_collection` | `from domolibrary.routes.appdb.collections import update_collection` |
| `from domolibrary.routes.appdb import update_datastore` | `from domolibrary.routes.appdb.datastores import update_datastore` |
| `from domolibrary.routes.appdb import update_document` | `from domolibrary.routes.appdb.documents import update_document` |
| `from domolibrary.routes.appdb import update_documents_bulk` | `from domolibrary.routes.appdb.documents import update_documents_bulk` |
| `from domolibrary.routes.appdb import upsert_documents_bulk` | `from domolibrary.routes.appdb.documents import upsert_documents_bulk` |
| `from domolibrary.routes.appdb import validate_collection` | `from domolibrary.routes.appdb.collections import validate_collection` |

##### `domolibrary.routes.cloud_amplifier`

| Old import | Import now |
| --- | --- |
| `from domolibrary.routes.cloud_amplifier import CloudAmplifier_CRUD_Error` | `from domolibrary.routes.cloud_amplifier.exceptions import CloudAmplifier_CRUD_Error` |
| `from domolibrary.routes.cloud_amplifier import CloudAmplifier_GET_Error` | `from domolibrary.routes.cloud_amplifier.exceptions import CloudAmplifier_GET_Error` |
| `from domolibrary.routes.cloud_amplifier import ENGINES` | `from domolibrary.routes.cloud_amplifier.utils import ENGINES` |
| `from domolibrary.routes.cloud_amplifier import SearchCloudAmplifierNotFoundError` | `from domolibrary.routes.cloud_amplifier.exceptions import SearchCloudAmplifierNotFoundError` |
| `from domolibrary.routes.cloud_amplifier import check_for_colliding_datasources` | `from domolibrary.routes.cloud_amplifier.metadata import check_for_colliding_datasources` |
| `from domolibrary.routes.cloud_amplifier import convert_federated_to_cloud_amplifier` | `from domolibrary.routes.cloud_amplifier.core import convert_federated_to_cloud_amplifier` |
| `from domolibrary.routes.cloud_amplifier import create_integration` | `from domolibrary.routes.cloud_amplifier.core import create_integration` |
| `from domolibrary.routes.cloud_amplifier import create_integration_body` | `from domolibrary.routes.cloud_amplifier.utils import create_integration_body` |
| `from domolibrary.routes.cloud_amplifier import delete_integration` | `from domolibrary.routes.cloud_amplifier.core import delete_integration` |
| `from domolibrary.routes.cloud_amplifier import get_databases` | `from domolibrary.routes.cloud_amplifier.metadata import get_databases` |
| `from domolibrary.routes.cloud_amplifier import get_federated_source_metadata` | `from domolibrary.routes.cloud_amplifier.metadata import get_federated_source_metadata` |
| `from domolibrary.routes.cloud_amplifier import get_integration_by_id` | `from domolibrary.routes.cloud_amplifier.core import get_integration_by_id` |
| `from domolibrary.routes.cloud_amplifier import get_integration_permissions` | `from domolibrary.routes.cloud_amplifier.core import get_integration_permissions` |
| `from domolibrary.routes.cloud_amplifier import get_integration_warehouses` | `from domolibrary.routes.cloud_amplifier.core import get_integration_warehouses` |
| `from domolibrary.routes.cloud_amplifier import get_integrations` | `from domolibrary.routes.cloud_amplifier.core import get_integrations` |
| `from domolibrary.routes.cloud_amplifier import get_schemas` | `from domolibrary.routes.cloud_amplifier.metadata import get_schemas` |
| `from domolibrary.routes.cloud_amplifier import get_tables` | `from domolibrary.routes.cloud_amplifier.metadata import get_tables` |
| `from domolibrary.routes.cloud_amplifier import update_integration` | `from domolibrary.routes.cloud_amplifier.core import update_integration` |
| `from domolibrary.routes.cloud_amplifier import update_integration_warehouses` | `from domolibrary.routes.cloud_amplifier.core import update_integration_warehouses` |

##### `domolibrary.routes.codeengine`

| Old import | Import now |
| --- | --- |
| `from domolibrary.routes.codeengine import CodeEnginePackageBuilder` | `from domolibrary.routes.codeengine.crud import CodeEnginePackageBuilder` |
| `from domolibrary.routes.codeengine import CodeEngine_CRUD_Error` | `from domolibrary.routes.codeengine.exceptions import CodeEngine_CRUD_Error` |
| `from domolibrary.routes.codeengine import CodeEngine_FunctionCallError` | `from domolibrary.routes.codeengine.exceptions import CodeEngine_FunctionCallError` |
| `from domolibrary.routes.codeengine import CodeEngine_GET_Error` | `from domolibrary.routes.codeengine.exceptions import CodeEngine_GET_Error` |
| `from domolibrary.routes.codeengine import CodeEngine_InvalidPackageError` | `from domolibrary.routes.codeengine.exceptions import CodeEngine_InvalidPackageError` |
| `from domolibrary.routes.codeengine import CodeEngine_Package_Parts` | `from domolibrary.routes.codeengine.core import CodeEngine_Package_Parts` |
| `from domolibrary.routes.codeengine import SearchCodeEngineNotFoundError` | `from domolibrary.routes.codeengine.exceptions import SearchCodeEngineNotFoundError` |
| `from domolibrary.routes.codeengine import core` | `from domolibrary.routes.codeengine import core` |
| `from domolibrary.routes.codeengine import create_codeengine_package` | `from domolibrary.routes.codeengine.crud import create_codeengine_package` |
| `from domolibrary.routes.codeengine import crud` | `from domolibrary.routes.codeengine import crud` |
| `from domolibrary.routes.codeengine import delete_codeengine_package` | `from domolibrary.routes.codeengine.core import delete_codeengine_package` |
| `from domolibrary.routes.codeengine import delete_codeengine_package_version` | `from domolibrary.routes.codeengine.core import delete_codeengine_package_version` |
| `from domolibrary.routes.codeengine import deploy_codeengine_package` | `from domolibrary.routes.codeengine.crud import deploy_codeengine_package` |
| `from domolibrary.routes.codeengine import execute_codeengine_function` | `from domolibrary.routes.codeengine.core import execute_codeengine_function` |
| `from domolibrary.routes.codeengine import generate_share_account_package` | `from domolibrary.routes.codeengine.packages import generate_share_account_package` |
| `from domolibrary.routes.codeengine import get_codeengine_package_by_id` | `from domolibrary.routes.codeengine.core import get_codeengine_package_by_id` |
| `from domolibrary.routes.codeengine import get_codeengine_package_by_id_and_version` | `from domolibrary.routes.codeengine.core import get_codeengine_package_by_id_and_version` |
| `from domolibrary.routes.codeengine import get_current_package_version` | `from domolibrary.routes.codeengine.core import get_current_package_version` |
| `from domolibrary.routes.codeengine import get_package_versions` | `from domolibrary.routes.codeengine.core import get_package_versions` |
| `from domolibrary.routes.codeengine import get_packages` | `from domolibrary.routes.codeengine.core import get_packages` |
| `from domolibrary.routes.codeengine import increment_version` | `from domolibrary.routes.codeengine.crud import increment_version` |
| `from domolibrary.routes.codeengine import packages` | `from domolibrary.routes.codeengine import packages` |
| `from domolibrary.routes.codeengine import share_accounts_with_package` | `from domolibrary.routes.codeengine.crud import share_accounts_with_package` |
| `from domolibrary.routes.codeengine import test_package_is_identical` | `from domolibrary.routes.codeengine.core import test_package_is_identical` |
| `from domolibrary.routes.codeengine import test_package_is_released` | `from domolibrary.routes.codeengine.core import test_package_is_released` |
| `from domolibrary.routes.codeengine import update_codeengine_package_owner` | `from domolibrary.routes.codeengine.core import update_codeengine_package_owner` |
| `from domolibrary.routes.codeengine import upload` | `from domolibrary.classes.DomoCodeEngine import upload` |
| `from domolibrary.routes.codeengine import upload_package_version` | `from domolibrary.classes.DomoCodeEngine.upload import upload_package_version` |
| `from domolibrary.routes.codeengine import upsert_codeengine_package_version` | `from domolibrary.routes.codeengine.crud import upsert_codeengine_package_version` |
| `from domolibrary.routes.codeengine import upsert_package` | `from domolibrary.routes.codeengine.crud import upsert_package` |

##### `domolibrary.routes.datacenter`

| Old import | Import now |
| --- | --- |
| `from domolibrary.routes.datacenter import DatacenterGetError` | `from domolibrary.routes.datacenter.exceptions import DatacenterGetError` |
| `from domolibrary.routes.datacenter import Datacenter_Enum` | `from domolibrary.routes.datacenter.core import Datacenter_Enum` |
| `from domolibrary.routes.datacenter import Datacenter_Filter_Field_Certification_Enum` | `from domolibrary.routes.datacenter.core import Datacenter_Filter_Field_Certification_Enum` |
| `from domolibrary.routes.datacenter import Datacenter_Filter_Field_Enum` | `from domolibrary.routes.datacenter.core import Datacenter_Filter_Field_Enum` |
| `from domolibrary.routes.datacenter import Dataflow_Type_Filter_Enum` | `from domolibrary.routes.datacenter.core import Dataflow_Type_Filter_Enum` |
| `from domolibrary.routes.datacenter import LineageNode` | `from domolibrary.routes.datacenter.core import LineageNode` |
| `from domolibrary.routes.datacenter import Lineage_Entity_Type_Enum` | `from domolibrary.routes.datacenter.core import Lineage_Entity_Type_Enum` |
| `from domolibrary.routes.datacenter import SearchDatacenterNoResultsFoundError` | `from domolibrary.routes.datacenter.exceptions import SearchDatacenterNoResultsFoundError` |
| `from domolibrary.routes.datacenter import ShareResourceError` | `from domolibrary.routes.datacenter.exceptions import ShareResourceError` |
| `from domolibrary.routes.datacenter import ShareResource_Enum` | `from domolibrary.routes.datacenter.core import ShareResource_Enum` |
| `from domolibrary.routes.datacenter import generate_data_center_profile_body` | `from domolibrary.routes.datacenter.core import generate_data_center_profile_body` |
| `from domolibrary.routes.datacenter import generate_search_datacenter_account_body` | `from domolibrary.routes.datacenter.core import generate_search_datacenter_account_body` |
| `from domolibrary.routes.datacenter import generate_search_datacenter_body` | `from domolibrary.routes.datacenter.core import generate_search_datacenter_body` |
| `from domolibrary.routes.datacenter import generate_search_datacenter_filter` | `from domolibrary.routes.datacenter.core import generate_search_datacenter_filter` |
| `from domolibrary.routes.datacenter import generate_search_datacenter_filter_search_term` | `from domolibrary.routes.datacenter.core import generate_search_datacenter_filter_search_term` |
| `from domolibrary.routes.datacenter import generate_search_datacenter_filters` | `from domolibrary.routes.datacenter.core import generate_search_datacenter_filters` |
| `from domolibrary.routes.datacenter import generate_semantic_model_search_body` | `from domolibrary.routes.datacenter.core import generate_semantic_model_search_body` |
| `from domolibrary.routes.datacenter import get_connectors` | `from domolibrary.routes.datacenter.core import get_connectors` |
| `from domolibrary.routes.datacenter import get_lineage_upstream` | `from domolibrary.routes.datacenter.core import get_lineage_upstream` |
| `from domolibrary.routes.datacenter import search_datacenter` | `from domolibrary.routes.datacenter.core import search_datacenter` |
| `from domolibrary.routes.datacenter import search_semantic_models` | `from domolibrary.routes.datacenter.core import search_semantic_models` |
| `from domolibrary.routes.datacenter import share_resource` | `from domolibrary.routes.datacenter.core import share_resource` |

##### `domolibrary.routes.dataflow`

| Old import | Import now |
| --- | --- |
| `from domolibrary.routes.dataflow import CRUD_Dataflow_Error` | `from domolibrary.routes.dataflow.exceptions import CRUD_Dataflow_Error` |
| `from domolibrary.routes.dataflow import GET_Dataflow_Error` | `from domolibrary.routes.dataflow.exceptions import GET_Dataflow_Error` |
| `from domolibrary.routes.dataflow import MagicETLTileDocumentation_GET_Error` | `from domolibrary.routes.dataflow.exceptions import MagicETLTileDocumentation_GET_Error` |
| `from domolibrary.routes.dataflow import execute_dataflow` | `from domolibrary.routes.dataflow.core import execute_dataflow` |
| `from domolibrary.routes.dataflow import generate_search_dataflows_to_jupyter_workspaces_body` | `from domolibrary.routes.dataflow.jupyter import generate_search_dataflows_to_jupyter_workspaces_body` |
| `from domolibrary.routes.dataflow import generate_tag_body` | `from domolibrary.routes.dataflow.tags import generate_tag_body` |
| `from domolibrary.routes.dataflow import get_dataflow_by_id` | `from domolibrary.routes.dataflow.core import get_dataflow_by_id` |
| `from domolibrary.routes.dataflow import get_dataflow_by_id_and_version` | `from domolibrary.routes.dataflow.core import get_dataflow_by_id_and_version` |
| `from domolibrary.routes.dataflow import get_dataflow_execution_by_id` | `from domolibrary.routes.dataflow.core import get_dataflow_execution_by_id` |
| `from domolibrary.routes.dataflow import get_dataflow_execution_history` | `from domolibrary.routes.dataflow.core import get_dataflow_execution_history` |
| `from domolibrary.routes.dataflow import get_dataflow_tags_by_id` | `from domolibrary.routes.dataflow.tags import get_dataflow_tags_by_id` |
| `from domolibrary.routes.dataflow import get_dataflow_versions` | `from domolibrary.routes.dataflow.core import get_dataflow_versions` |
| `from domolibrary.routes.dataflow import get_dataflows` | `from domolibrary.routes.dataflow.core import get_dataflows` |
| `from domolibrary.routes.dataflow import get_magic_etl_tile_documentation` | `from domolibrary.routes.dataflow.magic_etl_tile_documentation import get_magic_etl_tile_documentation` |
| `from domolibrary.routes.dataflow import get_magic_etl_tile_documentation_v1` | `from domolibrary.routes.dataflow.magic_etl_tile_documentation import get_magic_etl_tile_documentation_v1` |
| `from domolibrary.routes.dataflow import put_dataflow_tags_by_id` | `from domolibrary.routes.dataflow.tags import put_dataflow_tags_by_id` |
| `from domolibrary.routes.dataflow import search_dataflows_to_jupyter_workspaces` | `from domolibrary.routes.dataflow.jupyter import search_dataflows_to_jupyter_workspaces` |
| `from domolibrary.routes.dataflow import update_dataflow_definition` | `from domolibrary.routes.dataflow.core import update_dataflow_definition` |

##### `domolibrary.routes.dataset`

| Old import | Import now |
| --- | --- |
| `from domolibrary.routes.dataset import DatasetNotFoundError` | `from domolibrary.routes.dataset.exceptions import DatasetNotFoundError` |
| `from domolibrary.routes.dataset import Dataset_CRUD_Error` | `from domolibrary.routes.dataset.exceptions import Dataset_CRUD_Error` |
| `from domolibrary.routes.dataset import Dataset_GET_Error` | `from domolibrary.routes.dataset.exceptions import Dataset_GET_Error` |
| `from domolibrary.routes.dataset import QueryRequestError` | `from domolibrary.routes.dataset.exceptions import QueryRequestError` |
| `from domolibrary.routes.dataset import ShareDataset_AccessLevelEnum` | `from domolibrary.routes.dataset.sharing import ShareDataset_AccessLevelEnum` |
| `from domolibrary.routes.dataset import ShareDataset_Error` | `from domolibrary.routes.dataset.exceptions import ShareDataset_Error` |
| `from domolibrary.routes.dataset import UploadDataError` | `from domolibrary.routes.dataset.exceptions import UploadDataError` |
| `from domolibrary.routes.dataset import alter_schema` | `from domolibrary.routes.dataset.schema import alter_schema` |
| `from domolibrary.routes.dataset import alter_schema_descriptions` | `from domolibrary.routes.dataset.schema import alter_schema_descriptions` |
| `from domolibrary.routes.dataset import create` | `from domolibrary.routes.dataset.core import create` |
| `from domolibrary.routes.dataset import create_dataset_enterprise_tookit` | `from domolibrary.routes.dataset.core import create_dataset_enterprise_tookit` |
| `from domolibrary.routes.dataset import create_semantic_model` | `from domolibrary.routes.dataset.dataset_views import create_semantic_model` |
| `from domolibrary.routes.dataset import delete` | `from domolibrary.routes.dataset.core import delete` |
| `from domolibrary.routes.dataset import delete_data_version` | `from domolibrary.routes.dataset.upload import delete_data_version` |
| `from domolibrary.routes.dataset import delete_partition_stage_1` | `from domolibrary.routes.dataset.core import delete_partition_stage_1` |
| `from domolibrary.routes.dataset import delete_partition_stage_2` | `from domolibrary.routes.dataset.core import delete_partition_stage_2` |
| `from domolibrary.routes.dataset import generate_create_dataset_body` | `from domolibrary.routes.dataset.core import generate_create_dataset_body` |
| `from domolibrary.routes.dataset import generate_enterprise_toolkit_body` | `from domolibrary.routes.dataset.core import generate_enterprise_toolkit_body` |
| `from domolibrary.routes.dataset import generate_list_partitions_body` | `from domolibrary.routes.dataset.upload import generate_list_partitions_body` |
| `from domolibrary.routes.dataset import generate_remote_domostats_body` | `from domolibrary.routes.dataset.core import generate_remote_domostats_body` |
| `from domolibrary.routes.dataset import generate_schema_from_dataframe` | `from domolibrary.routes.dataset.convenience import generate_schema_from_dataframe` |
| `from domolibrary.routes.dataset import generate_share_dataset_payload` | `from domolibrary.routes.dataset.sharing import generate_share_dataset_payload` |
| `from domolibrary.routes.dataset import get_dataset_by_id` | `from domolibrary.routes.dataset.core import get_dataset_by_id` |
| `from domolibrary.routes.dataset import get_dataset_view_schema_indexed` | `from domolibrary.routes.dataset.dataset_views import get_dataset_view_schema_indexed` |
| `from domolibrary.routes.dataset import get_datasets_by_ids` | `from domolibrary.routes.dataset.core import get_datasets_by_ids` |
| `from domolibrary.routes.dataset import get_permissions` | `from domolibrary.routes.dataset.sharing import get_permissions` |
| `from domolibrary.routes.dataset import get_schema` | `from domolibrary.routes.dataset.schema import get_schema` |
| `from domolibrary.routes.dataset import index_dataset` | `from domolibrary.routes.dataset.upload import index_dataset` |
| `from domolibrary.routes.dataset import index_status` | `from domolibrary.routes.dataset.upload import index_status` |
| `from domolibrary.routes.dataset import list_data_versions` | `from domolibrary.routes.dataset.upload import list_data_versions` |
| `from domolibrary.routes.dataset import list_partitions` | `from domolibrary.routes.dataset.upload import list_partitions` |
| `from domolibrary.routes.dataset import query_dataset_private` | `from domolibrary.routes.dataset.query import query_dataset_private` |
| `from domolibrary.routes.dataset import query_dataset_public` | `from domolibrary.routes.dataset.query import query_dataset_public` |
| `from domolibrary.routes.dataset import search_datasets` | `from domolibrary.routes.dataset.core import search_datasets` |
| `from domolibrary.routes.dataset import set_dataset_tags` | `from domolibrary.routes.dataset.schema import set_dataset_tags` |
| `from domolibrary.routes.dataset import share_dataset` | `from domolibrary.routes.dataset.sharing import share_dataset` |
| `from domolibrary.routes.dataset import update_dataset_properties` | `from domolibrary.routes.dataset.core import update_dataset_properties` |
| `from domolibrary.routes.dataset import update_semantic_model` | `from domolibrary.routes.dataset.dataset_views import update_semantic_model` |
| `from domolibrary.routes.dataset import update_view` | `from domolibrary.routes.dataset.dataset_views import update_view` |
| `from domolibrary.routes.dataset import upload_dataframe` | `from domolibrary.routes.dataset.convenience import upload_dataframe` |
| `from domolibrary.routes.dataset import upload_dataset_stage_1` | `from domolibrary.routes.dataset.upload import upload_dataset_stage_1` |
| `from domolibrary.routes.dataset import upload_dataset_stage_2_df` | `from domolibrary.routes.dataset.upload import upload_dataset_stage_2_df` |
| `from domolibrary.routes.dataset import upload_dataset_stage_2_file` | `from domolibrary.routes.dataset.upload import upload_dataset_stage_2_file` |
| `from domolibrary.routes.dataset import upload_dataset_stage_3` | `from domolibrary.routes.dataset.upload import upload_dataset_stage_3` |

##### `domolibrary.routes.instance_config`

| Old import | Import now |
| --- | --- |
| `from domolibrary.routes.instance_config import allowlist` | `from domolibrary.routes.instance_config import allowlist` |
| `from domolibrary.routes.instance_config import api_client` | `from domolibrary.routes.instance_config import api_client` |
| `from domolibrary.routes.instance_config import authentication_policies` | `from domolibrary.routes.instance_config import authentication_policies` |
| `from domolibrary.routes.instance_config import authorized_domains` | `from domolibrary.routes.instance_config import authorized_domains` |
| `from domolibrary.routes.instance_config import exceptions` | `from domolibrary.routes.instance_config import exceptions` |
| `from domolibrary.routes.instance_config import instance_switcher` | `from domolibrary.routes.instance_config import instance_switcher` |
| `from domolibrary.routes.instance_config import mfa` | `from domolibrary.routes.instance_config import mfa` |
| `from domolibrary.routes.instance_config import scheduler_policies` | `from domolibrary.routes.instance_config import scheduler_policies` |
| `from domolibrary.routes.instance_config import sso` | `from domolibrary.routes.instance_config import sso` |
| `from domolibrary.routes.instance_config import toggle` | `from domolibrary.routes.instance_config import toggle` |

##### `domolibrary.routes.jupyter`

| Old import | Import now |
| --- | --- |
| `from domolibrary.routes.jupyter import JupyterCheckpoint` | `from domolibrary.routes.jupyter.content import JupyterCheckpoint` |
| `from domolibrary.routes.jupyter import JupyterContentItem` | `from domolibrary.routes.jupyter.content import JupyterContentItem` |
| `from domolibrary.routes.jupyter import JupyterCreateBody` | `from domolibrary.routes.jupyter.content import JupyterCreateBody` |
| `from domolibrary.routes.jupyter import JupyterRenameBody` | `from domolibrary.routes.jupyter.content import JupyterRenameBody` |
| `from domolibrary.routes.jupyter import JupyterUpdateBody` | `from domolibrary.routes.jupyter.content import JupyterUpdateBody` |
| `from domolibrary.routes.jupyter import JupyterWorkspace_Error` | `from domolibrary.routes.jupyter.exceptions import JupyterWorkspace_Error` |
| `from domolibrary.routes.jupyter import Jupyter_CRUD_Error` | `from domolibrary.routes.jupyter.exceptions import Jupyter_CRUD_Error` |
| `from domolibrary.routes.jupyter import Jupyter_GET_Error` | `from domolibrary.routes.jupyter.exceptions import Jupyter_GET_Error` |
| `from domolibrary.routes.jupyter import SearchJupyterNotFoundError` | `from domolibrary.routes.jupyter.exceptions import SearchJupyterNotFoundError` |
| `from domolibrary.routes.jupyter import create_checkpoint` | `from domolibrary.routes.jupyter.content import create_checkpoint` |
| `from domolibrary.routes.jupyter import create_folder` | `from domolibrary.routes.jupyter.content import create_folder` |
| `from domolibrary.routes.jupyter import create_jupyter_obj` | `from domolibrary.routes.jupyter.content import create_jupyter_obj` |
| `from domolibrary.routes.jupyter import delete_jupyter_content` | `from domolibrary.routes.jupyter.content import delete_jupyter_content` |
| `from domolibrary.routes.jupyter import generate_update_jupyter_body` | `from domolibrary.routes.jupyter.content import generate_update_jupyter_body` |
| `from domolibrary.routes.jupyter import get_checkpoints` | `from domolibrary.routes.jupyter.content import get_checkpoints` |
| `from domolibrary.routes.jupyter import get_content` | `from domolibrary.routes.jupyter.content import get_content` |
| `from domolibrary.routes.jupyter import get_content_recursive` | `from domolibrary.routes.jupyter.content import get_content_recursive` |
| `from domolibrary.routes.jupyter import get_jupyter_content` | `from domolibrary.routes.jupyter.content import get_jupyter_content` |
| `from domolibrary.routes.jupyter import get_jupyter_settings` | `from domolibrary.routes.jupyter.config import get_jupyter_settings` |
| `from domolibrary.routes.jupyter import get_jupyter_user_namespace` | `from domolibrary.routes.jupyter.config import get_jupyter_user_namespace` |
| `from domolibrary.routes.jupyter import get_jupyter_workspace_by_id` | `from domolibrary.routes.jupyter.core import get_jupyter_workspace_by_id` |
| `from domolibrary.routes.jupyter import get_jupyter_workspaces` | `from domolibrary.routes.jupyter.core import get_jupyter_workspaces` |
| `from domolibrary.routes.jupyter import get_notebook_dataflow` | `from domolibrary.routes.jupyter.content import get_notebook_dataflow` |
| `from domolibrary.routes.jupyter import get_workspace_auth_token_params` | `from domolibrary.routes.jupyter.core import get_workspace_auth_token_params` |
| `from domolibrary.routes.jupyter import parse_instance_service_location_and_prefix` | `from domolibrary.routes.jupyter.core import parse_instance_service_location_and_prefix` |
| `from domolibrary.routes.jupyter import rename_jupyter_content` | `from domolibrary.routes.jupyter.content import rename_jupyter_content` |
| `from domolibrary.routes.jupyter import resolve_compute_tier` | `from domolibrary.routes.jupyter.config import resolve_compute_tier` |
| `from domolibrary.routes.jupyter import resolve_python_version` | `from domolibrary.routes.jupyter.config import resolve_python_version` |
| `from domolibrary.routes.jupyter import start_jupyter_workspace` | `from domolibrary.routes.jupyter.core import start_jupyter_workspace` |
| `from domolibrary.routes.jupyter import update_jupyter_file` | `from domolibrary.routes.jupyter.content import update_jupyter_file` |
| `from domolibrary.routes.jupyter import update_jupyter_workspace_config` | `from domolibrary.routes.jupyter.config import update_jupyter_workspace_config` |
| `from domolibrary.routes.jupyter import update_notebook_dataflow` | `from domolibrary.routes.jupyter.content import update_notebook_dataflow` |

##### `domolibrary.routes.objectives`

| Old import | Import now |
| --- | --- |
| `from domolibrary.routes.objectives import Category_CRUD_Error` | `from domolibrary.routes.objectives.exceptions import Category_CRUD_Error` |
| `from domolibrary.routes.objectives import KeyResult_CRUD_Error` | `from domolibrary.routes.objectives.exceptions import KeyResult_CRUD_Error` |
| `from domolibrary.routes.objectives import KeyResult_GET_Error` | `from domolibrary.routes.objectives.exceptions import KeyResult_GET_Error` |
| `from domolibrary.routes.objectives import Objectives_CRUD_Error` | `from domolibrary.routes.objectives.exceptions import Objectives_CRUD_Error` |
| `from domolibrary.routes.objectives import Objectives_CreateParams_Error` | `from domolibrary.routes.objectives.exceptions import Objectives_CreateParams_Error` |
| `from domolibrary.routes.objectives import Objectives_GET_Error` | `from domolibrary.routes.objectives.exceptions import Objectives_GET_Error` |
| `from domolibrary.routes.objectives import Tag_CRUD_Error` | `from domolibrary.routes.objectives.exceptions import Tag_CRUD_Error` |
| `from domolibrary.routes.objectives import create_category` | `from domolibrary.routes.objectives.tags import create_category` |
| `from domolibrary.routes.objectives import create_key_result` | `from domolibrary.routes.objectives.key_results import create_key_result` |
| `from domolibrary.routes.objectives import create_objective` | `from domolibrary.routes.objectives.crud import create_objective` |
| `from domolibrary.routes.objectives import create_tag` | `from domolibrary.routes.objectives.tags import create_tag` |
| `from domolibrary.routes.objectives import delete_category` | `from domolibrary.routes.objectives.tags import delete_category` |
| `from domolibrary.routes.objectives import delete_key_result` | `from domolibrary.routes.objectives.key_results import delete_key_result` |
| `from domolibrary.routes.objectives import delete_objective` | `from domolibrary.routes.objectives.crud import delete_objective` |
| `from domolibrary.routes.objectives import delete_tag` | `from domolibrary.routes.objectives.tags import delete_tag` |
| `from domolibrary.routes.objectives import generate_create_category_body` | `from domolibrary.routes.objectives.tags import generate_create_category_body` |
| `from domolibrary.routes.objectives import generate_create_key_result_body` | `from domolibrary.routes.objectives.key_results import generate_create_key_result_body` |
| `from domolibrary.routes.objectives import generate_create_objective_body` | `from domolibrary.routes.objectives.crud import generate_create_objective_body` |
| `from domolibrary.routes.objectives import generate_create_tag_body` | `from domolibrary.routes.objectives.tags import generate_create_tag_body` |
| `from domolibrary.routes.objectives import get_events` | `from domolibrary.routes.objectives.core import get_events` |
| `from domolibrary.routes.objectives import get_key_result_chart` | `from domolibrary.routes.objectives.key_results import get_key_result_chart` |
| `from domolibrary.routes.objectives import get_key_result_values` | `from domolibrary.routes.objectives.key_results import get_key_result_values` |
| `from domolibrary.routes.objectives import get_objective_drafts` | `from domolibrary.routes.objectives.core import get_objective_drafts` |
| `from domolibrary.routes.objectives import get_objectives` | `from domolibrary.routes.objectives.core import get_objectives` |
| `from domolibrary.routes.objectives import get_objectives_needing_update` | `from domolibrary.routes.objectives.core import get_objectives_needing_update` |
| `from domolibrary.routes.objectives import get_objectives_report` | `from domolibrary.routes.objectives.core import get_objectives_report` |
| `from domolibrary.routes.objectives import get_periods` | `from domolibrary.routes.objectives.core import get_periods` |
| `from domolibrary.routes.objectives import get_personal_objectives` | `from domolibrary.routes.objectives.core import get_personal_objectives` |
| `from domolibrary.routes.objectives import get_tag_categories` | `from domolibrary.routes.objectives.tags import get_tag_categories` |
| `from domolibrary.routes.objectives import get_tags` | `from domolibrary.routes.objectives.tags import get_tags` |
| `from domolibrary.routes.objectives import get_team_objectives` | `from domolibrary.routes.objectives.core import get_team_objectives` |
| `from domolibrary.routes.objectives import update_category` | `from domolibrary.routes.objectives.tags import update_category` |
| `from domolibrary.routes.objectives import update_key_result` | `from domolibrary.routes.objectives.key_results import update_key_result` |
| `from domolibrary.routes.objectives import update_key_result_tags` | `from domolibrary.routes.objectives.key_results import update_key_result_tags` |
| `from domolibrary.routes.objectives import update_objective` | `from domolibrary.routes.objectives.crud import update_objective` |
| `from domolibrary.routes.objectives import update_tag` | `from domolibrary.routes.objectives.tags import update_tag` |

##### `domolibrary.routes.page`

| Old import | Import now |
| --- | --- |
| `from domolibrary.routes.page import PageAccess` | `from domolibrary.routes.page.access import PageAccess` |
| `from domolibrary.routes.page import PageSharing_Error` | `from domolibrary.routes.page.exceptions import PageSharing_Error` |
| `from domolibrary.routes.page import Page_CRUD_Error` | `from domolibrary.routes.page.exceptions import Page_CRUD_Error` |
| `from domolibrary.routes.page import Page_GET_Error` | `from domolibrary.routes.page.exceptions import Page_GET_Error` |
| `from domolibrary.routes.page import SearchPageNotFoundError` | `from domolibrary.routes.page.exceptions import SearchPageNotFoundError` |
| `from domolibrary.routes.page import add_page_owner` | `from domolibrary.routes.page.access import add_page_owner` |
| `from domolibrary.routes.page import bulk_add_cards_to_pages` | `from domolibrary.routes.page.crud import bulk_add_cards_to_pages` |
| `from domolibrary.routes.page import create_page` | `from domolibrary.routes.page.crud import create_page` |
| `from domolibrary.routes.page import create_page_layout` | `from domolibrary.routes.page.crud import create_page_layout` |
| `from domolibrary.routes.page import delete_page` | `from domolibrary.routes.page.crud import delete_page` |
| `from domolibrary.routes.page import delete_writelock` | `from domolibrary.routes.page.crud import delete_writelock` |
| `from domolibrary.routes.page import get_page_access_list` | `from domolibrary.routes.page.access import get_page_access_list` |
| `from domolibrary.routes.page import get_page_access_test` | `from domolibrary.routes.page.access import get_page_access_test` |
| `from domolibrary.routes.page import get_page_by_id` | `from domolibrary.routes.page.core import get_page_by_id` |
| `from domolibrary.routes.page import get_page_definition` | `from domolibrary.routes.page.core import get_page_definition` |
| `from domolibrary.routes.page import get_page_layout` | `from domolibrary.routes.page.crud import get_page_layout` |
| `from domolibrary.routes.page import get_pages_adminsummary` | `from domolibrary.routes.page.core import get_pages_adminsummary` |
| `from domolibrary.routes.page import put_writelock` | `from domolibrary.routes.page.crud import put_writelock` |
| `from domolibrary.routes.page import update_page` | `from domolibrary.routes.page.crud import update_page` |
| `from domolibrary.routes.page import update_page_layout` | `from domolibrary.routes.page.crud import update_page_layout` |

##### `domolibrary.routes.pdp`

| Old import | Import now |
| --- | --- |
| `from domolibrary.routes.pdp import PDP_CRUD_Error` | `from domolibrary.routes.pdp.exceptions import PDP_CRUD_Error` |
| `from domolibrary.routes.pdp import PDP_GET_Error` | `from domolibrary.routes.pdp.exceptions import PDP_GET_Error` |
| `from domolibrary.routes.pdp import SearchPDPNotFoundError` | `from domolibrary.routes.pdp.exceptions import SearchPDPNotFoundError` |
| `from domolibrary.routes.pdp import create_policy` | `from domolibrary.routes.pdp.crud import create_policy` |
| `from domolibrary.routes.pdp import delete_policy` | `from domolibrary.routes.pdp.crud import delete_policy` |
| `from domolibrary.routes.pdp import generate_policy_body` | `from domolibrary.routes.pdp.core import generate_policy_body` |
| `from domolibrary.routes.pdp import generate_policy_parameter_simple` | `from domolibrary.routes.pdp.core import generate_policy_parameter_simple` |
| `from domolibrary.routes.pdp import get_pdp_policies` | `from domolibrary.routes.pdp.core import get_pdp_policies` |
| `from domolibrary.routes.pdp import search_pdp_policies_by_name` | `from domolibrary.routes.pdp.core import search_pdp_policies_by_name` |
| `from domolibrary.routes.pdp import toggle_pdp` | `from domolibrary.routes.pdp.crud import toggle_pdp` |
| `from domolibrary.routes.pdp import update_policy` | `from domolibrary.routes.pdp.crud import update_policy` |

##### `domolibrary.routes.publish`

| Old import | Import now |
| --- | --- |
| `from domolibrary.routes.publish import CRUD_Publish_Error` | `from domolibrary.routes.publish.exceptions import CRUD_Publish_Error` |
| `from domolibrary.routes.publish import GET_PublishContent_Error` | `from domolibrary.routes.publish.exceptions import GET_PublishContent_Error` |
| `from domolibrary.routes.publish import GET_PublishStatus_Error` | `from domolibrary.routes.publish.exceptions import GET_PublishStatus_Error` |
| `from domolibrary.routes.publish import GET_PublishSubscriptions_Error` | `from domolibrary.routes.publish.exceptions import GET_PublishSubscriptions_Error` |
| `from domolibrary.routes.publish import GET_Publish_Error` | `from domolibrary.routes.publish.exceptions import GET_Publish_Error` |
| `from domolibrary.routes.publish import accept_invite_by_id` | `from domolibrary.routes.publish.subscriptions import accept_invite_by_id` |
| `from domolibrary.routes.publish import accept_invite_by_id_v2` | `from domolibrary.routes.publish.subscriptions import accept_invite_by_id_v2` |
| `from domolibrary.routes.publish import add_subscriber_domain` | `from domolibrary.routes.publish.subscriptions import add_subscriber_domain` |
| `from domolibrary.routes.publish import count_subscription_invites` | `from domolibrary.routes.publish.subscriptions import count_subscription_invites` |
| `from domolibrary.routes.publish import count_subscription_summaries` | `from domolibrary.routes.publish.subscriptions import count_subscription_summaries` |
| `from domolibrary.routes.publish import create_publish_job` | `from domolibrary.routes.publish.publications import create_publish_job` |
| `from domolibrary.routes.publish import generate_publish_body` | `from domolibrary.routes.publish.publications import generate_publish_body` |
| `from domolibrary.routes.publish import get_all_publications_status` | `from domolibrary.routes.publish.publications import get_all_publications_status` |
| `from domolibrary.routes.publish import get_email_configs` | `from domolibrary.routes.publish.content import get_email_configs` |
| `from domolibrary.routes.publish import get_embed_content` | `from domolibrary.routes.publish.content import get_embed_content` |
| `from domolibrary.routes.publish import get_file` | `from domolibrary.routes.publish.content import get_file` |
| `from domolibrary.routes.publish import get_file_details` | `from domolibrary.routes.publish.content import get_file_details` |
| `from domolibrary.routes.publish import get_filter_view` | `from domolibrary.routes.publish.content import get_filter_view` |
| `from domolibrary.routes.publish import get_form_definition` | `from domolibrary.routes.publish.content import get_form_definition` |
| `from domolibrary.routes.publish import get_org_templates` | `from domolibrary.routes.publish.content import get_org_templates` |
| `from domolibrary.routes.publish import get_page_associations` | `from domolibrary.routes.publish.content import get_page_associations` |
| `from domolibrary.routes.publish import get_page_embed` | `from domolibrary.routes.publish.content import get_page_embed` |
| `from domolibrary.routes.publish import get_page_navigations` | `from domolibrary.routes.publish.content import get_page_navigations` |
| `from domolibrary.routes.publish import get_publication_app_collections` | `from domolibrary.routes.publish.content import get_publication_app_collections` |
| `from domolibrary.routes.publish import get_publication_app_templates` | `from domolibrary.routes.publish.content import get_publication_app_templates` |
| `from domolibrary.routes.publish import get_publication_beastmode_templates` | `from domolibrary.routes.publish.content import get_publication_beastmode_templates` |
| `from domolibrary.routes.publish import get_publication_by_id` | `from domolibrary.routes.publish.publications import get_publication_by_id` |
| `from domolibrary.routes.publish import get_publication_card_calc_dspub_map` | `from domolibrary.routes.publish.content import get_publication_card_calc_dspub_map` |
| `from domolibrary.routes.publish import get_publication_card_union` | `from domolibrary.routes.publish.content import get_publication_card_union` |
| `from domolibrary.routes.publish import get_publication_card_union_v2` | `from domolibrary.routes.publish.content import get_publication_card_union_v2` |
| `from domolibrary.routes.publish import get_publication_chart_color_palettes` | `from domolibrary.routes.publish.content import get_publication_chart_color_palettes` |
| `from domolibrary.routes.publish import get_publication_custom_map` | `from domolibrary.routes.publish.content import get_publication_custom_map` |
| `from domolibrary.routes.publish import get_publication_custom_roles` | `from domolibrary.routes.publish.content import get_publication_custom_roles` |
| `from domolibrary.routes.publish import get_publication_datasource` | `from domolibrary.routes.publish.content import get_publication_datasource` |
| `from domolibrary.routes.publish import get_publication_doc_preview_file` | `from domolibrary.routes.publish.content import get_publication_doc_preview_file` |
| `from domolibrary.routes.publish import get_publication_doc_preview_metadata` | `from domolibrary.routes.publish.content import get_publication_doc_preview_metadata` |
| `from domolibrary.routes.publish import get_publication_history` | `from domolibrary.routes.publish.publications import get_publication_history` |
| `from domolibrary.routes.publish import get_publication_orchestration_entity` | `from domolibrary.routes.publish.content import get_publication_orchestration_entity` |
| `from domolibrary.routes.publish import get_publication_page` | `from domolibrary.routes.publish.content import get_publication_page` |
| `from domolibrary.routes.publish import get_publication_shared_beastmode_map` | `from domolibrary.routes.publish.content import get_publication_shared_beastmode_map` |
| `from domolibrary.routes.publish import get_publication_status` | `from domolibrary.routes.publish.publications import get_publication_status` |
| `from domolibrary.routes.publish import get_publication_status_by_id` | `from domolibrary.routes.publish.publications import get_publication_status_by_id` |
| `from domolibrary.routes.publish import get_publication_summary_counts` | `from domolibrary.routes.publish.publications import get_publication_summary_counts` |
| `from domolibrary.routes.publish import get_publications_status` | `from domolibrary.routes.publish.publications import get_publications_status` |
| `from domolibrary.routes.publish import get_publish_subscriptions` | `from domolibrary.routes.publish.publications import get_publish_subscriptions` |
| `from domolibrary.routes.publish import get_subscriber_content_details` | `from domolibrary.routes.publish.content import get_subscriber_content_details` |
| `from domolibrary.routes.publish import get_subscriber_domains` | `from domolibrary.routes.publish.subscriptions import get_subscriber_domains` |
| `from domolibrary.routes.publish import get_subscription_by_id` | `from domolibrary.routes.publish.subscriptions import get_subscription_by_id` |
| `from domolibrary.routes.publish import get_subscription_invitations` | `from domolibrary.routes.publish.subscriptions import get_subscription_invitations` |
| `from domolibrary.routes.publish import get_subscription_invite_counts` | `from domolibrary.routes.publish.subscriptions import get_subscription_invite_counts` |
| `from domolibrary.routes.publish import get_subscription_share` | `from domolibrary.routes.publish.subscriptions import get_subscription_share` |
| `from domolibrary.routes.publish import get_subscription_share_groups` | `from domolibrary.routes.publish.subscriptions import get_subscription_share_groups` |
| `from domolibrary.routes.publish import get_subscription_status` | `from domolibrary.routes.publish.subscriptions import get_subscription_status` |
| `from domolibrary.routes.publish import get_subscription_summaries` | `from domolibrary.routes.publish.subscriptions import get_subscription_summaries` |
| `from domolibrary.routes.publish import get_subscription_summaries_by_pub_id` | `from domolibrary.routes.publish.subscriptions import get_subscription_summaries_by_pub_id` |
| `from domolibrary.routes.publish import get_subscription_summary_counts` | `from domolibrary.routes.publish.subscriptions import get_subscription_summary_counts` |
| `from domolibrary.routes.publish import get_subscription_with_share` | `from domolibrary.routes.publish.subscriptions import get_subscription_with_share` |
| `from domolibrary.routes.publish import get_variable_definition` | `from domolibrary.routes.publish.content import get_variable_definition` |
| `from domolibrary.routes.publish import list_all_subscriptions` | `from domolibrary.routes.publish.subscriptions import list_all_subscriptions` |
| `from domolibrary.routes.publish import list_public_subscription_invites` | `from domolibrary.routes.publish.subscriptions import list_public_subscription_invites` |
| `from domolibrary.routes.publish import list_subscription_invites` | `from domolibrary.routes.publish.subscriptions import list_subscription_invites` |
| `from domolibrary.routes.publish import list_subscription_summaries` | `from domolibrary.routes.publish.subscriptions import list_subscription_summaries` |
| `from domolibrary.routes.publish import refresh_publish_jobs` | `from domolibrary.routes.publish.publications import refresh_publish_jobs` |
| `from domolibrary.routes.publish import search_publications` | `from domolibrary.routes.publish.publications import search_publications` |
| `from domolibrary.routes.publish import update_publish_job` | `from domolibrary.routes.publish.publications import update_publish_job` |

##### `domolibrary.routes.user`

| Old import | Import now |
| --- | --- |
| `from domolibrary.routes.user import DeleteUserError` | `from domolibrary.routes.user.exceptions import DeleteUserError` |
| `from domolibrary.routes.user import DownloadAvatar_Error` | `from domolibrary.routes.user.exceptions import DownloadAvatar_Error` |
| `from domolibrary.routes.user import ResetPasswordPasswordUsedError` | `from domolibrary.routes.user.exceptions import ResetPasswordPasswordUsedError` |
| `from domolibrary.routes.user import SearchUserNotFoundError` | `from domolibrary.routes.user.exceptions import SearchUserNotFoundError` |
| `from domolibrary.routes.user import UserAttributes_CRUD_Error` | `from domolibrary.routes.user.exceptions import UserAttributes_CRUD_Error` |
| `from domolibrary.routes.user import UserAttributes_GET_Error` | `from domolibrary.routes.user.exceptions import UserAttributes_GET_Error` |
| `from domolibrary.routes.user import UserAttributes_IssuerType` | `from domolibrary.routes.instance_config.user_attributes import UserAttributes_IssuerType` |
| `from domolibrary.routes.user import UserProperty` | `from domolibrary.routes.user.properties import UserProperty` |
| `from domolibrary.routes.user import UserProperty_Type` | `from domolibrary.routes.user.properties import UserProperty_Type` |
| `from domolibrary.routes.user import UserSharing_Error` | `from domolibrary.routes.user.exceptions import UserSharing_Error` |
| `from domolibrary.routes.user import User_CRUD_Error` | `from domolibrary.routes.user.exceptions import User_CRUD_Error` |
| `from domolibrary.routes.user import User_GET_Error` | `from domolibrary.routes.user.exceptions import User_GET_Error` |
| `from domolibrary.routes.user import clean_attribute_id` | `from domolibrary.routes.instance_config.user_attributes import clean_attribute_id` |
| `from domolibrary.routes.user import create_user` | `from domolibrary.routes.user.core import create_user` |
| `from domolibrary.routes.user import create_user_attribute` | `from domolibrary.routes.instance_config.user_attributes import create_user_attribute` |
| `from domolibrary.routes.user import delete_user` | `from domolibrary.routes.user.core import delete_user` |
| `from domolibrary.routes.user import delete_user_attribute` | `from domolibrary.routes.instance_config.user_attributes import delete_user_attribute` |
| `from domolibrary.routes.user import download_avatar` | `from domolibrary.routes.user.properties import download_avatar` |
| `from domolibrary.routes.user import generate_avatar_bytestr` | `from domolibrary.routes.user.properties import generate_avatar_bytestr` |
| `from domolibrary.routes.user import generate_create_user_attribute_body` | `from domolibrary.routes.instance_config.user_attributes import generate_create_user_attribute_body` |
| `from domolibrary.routes.user import generate_patch_user_property_body` | `from domolibrary.routes.user.properties import generate_patch_user_property_body` |
| `from domolibrary.routes.user import get_all_users` | `from domolibrary.routes.user.core import get_all_users` |
| `from domolibrary.routes.user import get_by_id` | `from domolibrary.routes.user.core import get_by_id` |
| `from domolibrary.routes.user import get_user_attribute_by_id` | `from domolibrary.routes.instance_config.user_attributes import get_user_attribute_by_id` |
| `from domolibrary.routes.user import get_user_attributes` | `from domolibrary.routes.instance_config.user_attributes import get_user_attributes` |
| `from domolibrary.routes.user import process_v1_search_users` | `from domolibrary.routes.user.core import process_v1_search_users` |
| `from domolibrary.routes.user import request_password_reset` | `from domolibrary.routes.user.properties import request_password_reset` |
| `from domolibrary.routes.user import reset_password` | `from domolibrary.routes.user.properties import reset_password` |
| `from domolibrary.routes.user import search_users` | `from domolibrary.routes.user.core import search_users` |
| `from domolibrary.routes.user import search_users_by_email` | `from domolibrary.routes.user.core import search_users_by_email` |
| `from domolibrary.routes.user import search_users_by_id` | `from domolibrary.routes.user.core import search_users_by_id` |
| `from domolibrary.routes.user import search_virtual_user_by_subscriber_instance` | `from domolibrary.routes.user.core import search_virtual_user_by_subscriber_instance` |
| `from domolibrary.routes.user import set_user_landing_page` | `from domolibrary.routes.user.properties import set_user_landing_page` |
| `from domolibrary.routes.user import update_user` | `from domolibrary.routes.user.properties import update_user` |
| `from domolibrary.routes.user import update_user_attribute` | `from domolibrary.routes.instance_config.user_attributes import update_user_attribute` |
| `from domolibrary.routes.user import upload_avatar` | `from domolibrary.routes.user.properties import upload_avatar` |
| `from domolibrary.routes.user import user_is_allowed_direct_signon` | `from domolibrary.routes.user.properties import user_is_allowed_direct_signon` |

##### `domolibrary.utils`

| Old import | Import now |
| --- | --- |
| `from domolibrary.utils import ConcatDataframeError` | `from domolibrary.utils.exceptions import ConcatDataframeError` |
| `from domolibrary.utils import CredentialsError` | `from domolibrary.utils.exceptions import CredentialsError` |
| `from domolibrary.utils import DictDot` | `from domolibrary.utils import DictDot` |
| `from domolibrary.utils import FileOperationError` | `from domolibrary.utils.exceptions import FileOperationError` |
| `from domolibrary.utils import ImageProcessingError` | `from domolibrary.utils.exceptions import ImageProcessingError` |
| `from domolibrary.utils import InvalidEmailError` | `from domolibrary.utils.exceptions import InvalidEmailError` |
| `from domolibrary.utils import UtilityError` | `from domolibrary.utils.exceptions import UtilityError` |
| `from domolibrary.utils import chunk_execution` | `from domolibrary.utils import chunk_execution` |
| `from domolibrary.utils import compare` | `from domolibrary.utils import compare` |
| `from domolibrary.utils import convert` | `from domolibrary.utils import convert` |
| `from domolibrary.utils import enums` | `from domolibrary.utils import enums` |
| `from domolibrary.utils import files` | `from domolibrary.utils import files` |
| `from domolibrary.utils import images` | `from domolibrary.utils import images` |
| `from domolibrary.utils import logging` | `from domolibrary.utils import logging` |
| `from domolibrary.utils import read_creds_from_dotenv` | `from domolibrary.utils import read_creds_from_dotenv` |
| `from domolibrary.utils import xkcd_password` | `from domolibrary.utils import xkcd_password` |

##### `domolibrary.utils.logging`

| Old import | Import now |
| --- | --- |
| `from domolibrary.utils.logging import ColoredLogger` | `from domolibrary.utils.logging.colored_logger import ColoredLogger` |
| `from domolibrary.utils.logging import DomoEntityExtractor` | `from domolibrary.utils.logging.processors import DomoEntityExtractor` |
| `from domolibrary.utils.logging import DomoEntityObjectProcessor` | `from domolibrary.utils.logging.processors import DomoEntityObjectProcessor` |
| `from domolibrary.utils.logging import DomoEntityProcessor` | `from domolibrary.utils.logging.processors import DomoEntityProcessor` |
| `from domolibrary.utils.logging import DomoEntityResultProcessor` | `from domolibrary.utils.logging.processors import DomoEntityResultProcessor` |
| `from domolibrary.utils.logging import LogDecoratorConfig` | `from domolibrary.utils.logging.colored_logger import LogDecoratorConfig` |
| `from domolibrary.utils.logging import LogStreamConfigError` | `from domolibrary.utils.logging.colored_logger import LogStreamConfigError` |
| `from domolibrary.utils.logging import Logger` | `from domolibrary.utils.logging.colored_logger import Logger` |
| `from domolibrary.utils.logging import NoOpEntityExtractor` | `from domolibrary.utils.logging.processors import NoOpEntityExtractor` |
| `from domolibrary.utils.logging import ResponseGetDataProcessor` | `from domolibrary.utils.logging.processors import ResponseGetDataProcessor` |
| `from domolibrary.utils.logging import expected_statuses` | `from domolibrary.utils.logging.expected_status import expected_statuses` |
| `from domolibrary.utils.logging import flush_logs` | `from domolibrary.utils.logging.colored_logger import flush_logs` |
| `from domolibrary.utils.logging import get_colored_logger` | `from domolibrary.utils.logging.colored_logger import get_colored_logger` |
| `from domolibrary.utils.logging import log_call` | `from domolibrary.utils.logging.colored_logger import log_call` |
| `from domolibrary.utils.logging import set_domolibrary_logger` | `from domolibrary.utils.logging.colored_logger import set_domolibrary_logger` |

#### Removed: duplicate lineage modules

`DomoLineage` never inherited these; the live code is in `lineage.base`.

- `classes.subentity.lineage.federation` (`DomoLineage_FederationMixin`)
- `classes.subentity.lineage.publish_lineage` (`DomoLineage_PublishMixin`)
- `classes.subentity.lineage.registry`; import `PublisherResolution` and
  `FederatedLineageAuthRequiredError` from `lineage.base`
- `DomoLineage.get_publish_lineage()`; use `trace_publish_lineage()`

#### The rewrite from 4.x

A rewrite with breaking changes from 4.x.

- Python 3.13 or newer.
- New package layout: `domolibrary.auth`, `domolibrary.routes`,
  `domolibrary.classes`, `domolibrary.integrations`.
- Module paths, class names and signatures differ from 4.x. There is no
  compatibility layer.
- Logging goes through [crew-logger](https://github.com/datacrew-space/crew-logger).
