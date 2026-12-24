# domolibrary

The domain language of domolibrary, a Python client for Domo's undocumented API.

## Layers

**Route**: an async function in `routes/` that makes one Domo API call through `get_data` and returns a
`ResponseGetData` or a plain payload. Decorated `@gd.route_function` + `@log_call`.

**Routes module**: one top-level unit under `routes/`: a package (`publish`), or a flat file that has not become one
(`ai`), which counts as a package of one file. A file inside a package
(`publish.content`) is that route's placement, not a routes module; the batch-split `_gaps` files fold into their
parent. When a routes module outgrows one file it becomes a package.
_Avoid_: "routes module" for a file inside a package; "domain" or "service" for the owner.

**Entity**: a `DomoEntity` subclass in `classes/` wrapping one Domo object (dataset, card, page, …). Built from an
API payload with `from_dict()`; identified for dispatch by its `entity_type`.

The next four terms are told apart first by what the class does, then by what `get()` hands back. A class that
edits access, ownership or membership is a Relationship controller, whatever its `get()` returns. Otherwise, a
`get()` that returns many entities makes a Manager; a class that is one facet of the instance (Instance setting) or of
a parent entity (Subentity) has a `get()` that fills in or returns that facet's data, never a list of entities.

**Manager**: a class whose `get()` returns many entities of one type (`DomoDatasets`, `DomoUsers`). Usually an entry
point built from the instance's credentials; may also hang off a parent and list that parent's entities
(`Card.Datasets`, `User.ApiClients`). Usually on `DomoManager`, but the base is not the definition.
_Avoid_: "manager" for a single facet of an entity or of the instance; "service", "helper class".

**Instance setting**: one facet of the Domo instance itself (MFA, SSO, allowlist, password policies, toggles),
reached from `DomoInstanceConfig`. To the instance what a Subentity is to an entity: `get()` fills in or returns the
setting's data, never a list of entities.
_Avoid_: "manager", "config manager", "subentity" for an instance-level facet.

**Subentity**: one facet of a parent entity (schema, definition, tags, certification), built from that parent and
reaching Domo through it. `get()` fills in or returns that facet's data, never a list of entities. Usually on
`DomoSubEntity`.
_Avoid_: "manager", "sub-manager", "sub-domain manager", "helper class".

**Relationship controller**: a parent-scoped class that edits access, ownership or membership between the parent
and other entities (who a card is shared with, who owns it, which pages hold it). Takes precedence over the
`get()` test: a Relationship controller whose `get()` lists the linked users or groups is still a Relationship
controller, not a Manager. Usually on `DomoRelationshipController`.
_Avoid_: "manager", "share manager", "owner manager".

**Integration**: a module in `integrations/` that orchestrates several entities or routes into one workflow
(e.g. `DeployAccount`, `RoleHierarchy`).

**RouteContext**: the per-call options bag (`client/context.py`) threaded from class methods into routes: session,
dry-run, logging flags. Built with `RouteContext.build_context()`.

**`ResponseGetData`**: what every route returns from `get_data`: `.is_success`, `.status`, `.response`. A dry run
returns `status=200, is_success=True` without calling Domo.

## Errors

**TransportError**: the request never got a usable HTTP answer. Raised by `client`.
**AuthError**: credentials or token exchange failed. Raised by `auth`.
**RouteError**: Domo answered and the answer is a failure. Raised by `routes`.
**ClassError**: library-level logic failed in `classes`, independent of any API answer.

## Secrets

**Secret**: one named credential value (a token, password, client secret or API key), read by its name.
_Avoid_: "creds", "auth token" when the value is not a token.

**Secrets provider**: a function that, given a secret's name, returns its value or nothing. Each repo configures one;
with none configured, the process environment and the repo-root `.env` answer.
_Avoid_: "secret store", "credential loader", "vault".

## Domo concepts

**Origin**: where an entity comes from: local, published, federated or unknown.

**Published**: a subscriber's copy of content that a publisher delivered through a publication.
_Avoid_: "federated" for published content.

**Federated**: a dataset that reads data held elsewhere without copying it, outside of any publication.

**Manifest**: everything one publication delivers, including items nested inside its pages and apps.

**Gap**: something a lineage trace had to leave out, and why.

**Lineage**: upstream/downstream relationships between entities. `Lineage.get()` uses Domo's datacenter API;
federated traversal is a separate, explicit path.

**Stream**: the connector configuration that feeds a dataset (`DomoStream`). Provider-specific keys are surfaced
through **conformed properties**: one name (`stream.sql`, `stream.database`) for a value each provider stores under
its own key. Defined in `classes/DomoDataset/stream_configs/_conformed.py`; `is_repr` controls whether one appears in
`repr` (credential-adjacent ones like host and port stay out).

**Data version (`dataId`)**: the integer id of one committed batch of a dataset's rows (a REPLACE and a tagged upload
each create one). `list_data_versions` lists them all and `delete_data_version` removes one by id (`routes/dataset/upload.py`).

**Data tag / partition**: a string key (for example `2025-01`) a data version is stored under, set by uploading with
`partition_key`. Tagged versions are what `list_partitions` returns and what `delete_partition` removes by tag.

**Untagged data**: the data version(s) committed without a tag, as a plain REPLACE does. It counts toward the
dataset total but is absent from `list_partitions`; it shows in `list_data_versions` with `partitionId` None and can
only be deleted by its `dataId`.

**Account**: a stored Domo credential set used by connectors. `DomoAccount` (credential) and `DomoAccount_OAuth` are
distinct classes chosen by `credentialsType`.

**Magic ETL action**: one tile in a dataflow definition; a typed subclass of `DomoDataflow_Action_Base`, registered
by type.

**api_semantics proof**: an integration test in `tests/integration/api_semantics/` that demonstrates one claim about
how a Domo endpoint behaves. Every such claim in the repo cites one.

## Semantic-model export (`integrations/osi/`)

**Semantic layer**: the metadata that defines business concepts (entities, dimensions, metrics) above physical data,
distinct from the transformation layer (dataflows) and the visualization layer (cards). In Domo it is Data Models,
Schema Tab metadata and Beast Modes.

**OSI semantic model**: one `OsiSemanticModel` per source table, with its entities, dimensions and metrics. A Data
Model or Dataset View over N datasets produces N of them, linked by entity references.
_Avoid_: confusing it with `DomoSemanticModel`, the Domo API entity for a multi-table data model.

**Data Model export**: `DomoSemanticModel` + `DataModelTemplate` → one `OsiSemanticModel` per `DataModelObject`;
relationships become OSI entity join paths.

**DSV export**: `DomoDatasetView` + `ViewDefinition` → one `OsiSemanticModel` for the base `ViewFromItem` and one
per `ViewJoin`. Cardinality is left unset because Domo's view schema does not expose it.

**Entity (OSI)**: a field that joins two semantic models, from `DataModelRelationship.left_keys`/`right_keys` or
`ViewJoin.left_column`/`right_column`. A column can be both an entity and a dimension.
_Avoid_: confusing it with an Entity in the Layers sense (`DomoEntity`).

**Dimension (OSI)**: a non-aggregatable field for grouping or filtering. Classified by `AI_Readiness_Column.subType`
when present; otherwise any non-join column, with `DATE`/`DATETIME` as time dimensions.

**Metric (OSI)**: an aggregatable field: `AI_Readiness_Column.subType == "METRIC"`, else a Beast Mode with
`BeastModeTemplate.aggregated`. Raw numeric columns are never promoted automatically.

**AI Readiness enrichment**: `DomoDataset_AI_Readiness` as the data dictionary for OSI fields: description,
synonyms, `subType` (primary classification signal), `agentEnabled`, and `unit_of_analysis` → model description.
Optional; classification falls back to the rules above when a dataset has none.

**DOMO vendor extension**: the OSI `custom_extensions` block with `vendor_name: "DOMO"` carrying Domo-only metadata
(`dataset_id`, `agent_enabled`, `sub_type`, Beast Mode `legacy_id`). Tools that don't know it ignore it.
