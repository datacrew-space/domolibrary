"""Best-effort paths swallow Domo errors only; unknown errors propagate.

Routes are mocked at the route boundary; no Domo instance is contacted.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from domolibrary.base.exceptions import DomoError
from domolibrary.classes.DomoCard.kpi_definition import KpiDefinition
from domolibrary.classes.DomoCard.manager_definition import DomoCard_DefinitionManager
from domolibrary.classes.DomoDataflow.action.utility import (
    DomoDataflow_Action_SQL,
)
from domolibrary.classes.DomoDataflow.magic_etl import MagicETL_Dataflow
from domolibrary.classes.DomoDataset.manager_formulas import DomoDataset_FormulasManager
from domolibrary.classes.DomoJupyter.Jupyter import DomoJupyterWorkspace
from domolibrary.classes.DomoWorkflow.core import DomoWorkflow
from domolibrary.classes.subentity.lineage import registry
from domolibrary.classes.subentity.lineage.column_lineage import (
    DomoLineage_ColumnMixin,
)
from domolibrary.classes.subentity.lineage.federation import (
    DomoLineage_FederationMixin,
)
from domolibrary.classes.subentity.lineage.publish_resolver import PublishResolver
from domolibrary.client.context import RouteContext
from domolibrary.mcp_server import factory
from domolibrary.routes import (
    beastmode as beastmode_routes,
)
from domolibrary.routes import (
    dataflow as dataflow_routes,
)
from domolibrary.routes import (
    jupyter as jupyter_routes,
)
from domolibrary.routes import (
    publish as publish_routes,
)
from domolibrary.routes import (
    workflows as workflow_routes,
)
from domolibrary.routes.dataflow import (
    magic_etl_tile_documentation as dataflow_routes_magic_etl_tile_documentation,
)
from domolibrary.routes.jupyter import content as jupyter_routes_content
from domolibrary.routes.publish import content as publish_routes_content
from domolibrary.routes.publish import subscriptions as publish_routes_subscriptions

DOMO = DomoError(message="domo said no")
UNKNOWN = RuntimeError("a bug")


async def _expect(coro_fn, error):
    """A DomoError is swallowed; anything else reaches the caller."""
    if isinstance(error, DomoError):
        return await coro_fn()
    with pytest.raises(type(error)):
        await coro_fn()
    return None


@pytest.fixture(params=[DOMO, UNKNOWN], ids=["domo", "unknown"])
def error(request):
    return request.param


async def test_beast_mode_ref_lookup(monkeypatch, error):
    monkeypatch.setattr(
        beastmode_routes, "get_beastmode_by_id", AsyncMock(side_effect=error)
    )
    kpi = SimpleNamespace(formulas=[SimpleNamespace(formula="DOMO_BEAST_MODE(1)")])

    await _expect(
        lambda: KpiDefinition.resolve_domo_beast_mode_refs(kpi, auth=MagicMock()),
        error,
    )


@pytest.mark.parametrize("failing", ["datasets", "formulas"])
async def test_card_dataset_beast_modes(error, failing):
    dataset = SimpleNamespace(id="d1", Formulas=MagicMock())
    dataset.Formulas.get = AsyncMock(side_effect=error)
    datasets_get = (
        AsyncMock(side_effect=error)
        if failing == "datasets"
        else AsyncMock(return_value=[dataset])
    )
    manager = SimpleNamespace(
        parent=SimpleNamespace(id="c1", Datasets=SimpleNamespace(get=datasets_get)),
        kpi=SimpleNamespace(resolve_domo_beast_mode_refs=AsyncMock()),
        auth=MagicMock(),
    )

    await _expect(
        lambda: DomoCard_DefinitionManager._resolve_dataset_beastmodes(manager),
        error,
    )


async def test_dataset_formula_template(monkeypatch, error):
    beast_mode = SimpleNamespace(
        id="1", Template=SimpleNamespace(get=AsyncMock(side_effect=error))
    )
    monkeypatch.setattr(
        "domolibrary.classes.DomoDataset.manager_formulas.DomoBeastModes",
        MagicMock(
            return_value=SimpleNamespace(
                get_by_dataset=AsyncMock(return_value=[beast_mode])
            )
        ),
    )
    manager = SimpleNamespace(auth=MagicMock(), parent=SimpleNamespace(id="d1"))

    await _expect(lambda: DomoDataset_FormulasManager.get(manager), error)


def test_unparsable_sql_is_skipped():
    action = SimpleNamespace(statements=["SELECT (", "SELECT a FROM t"])

    found = DomoDataflow_Action_SQL.extract_tables_and_fields(action)

    assert found == {"tables": ["t"], "fields": ["a"]}


def test_non_parser_error_in_sql_propagates():
    with pytest.raises(TypeError):
        DomoDataflow_Action_SQL.extract_tables_and_fields(
            SimpleNamespace(statements=[1])
        )


async def test_expression_docs_fallback(monkeypatch, error):
    v1 = AsyncMock(return_value=SimpleNamespace(response="v1 docs"))
    monkeypatch.setattr(
        dataflow_routes_magic_etl_tile_documentation,
        "get_magic_etl_tile_documentation",
        AsyncMock(side_effect=error),
    )
    monkeypatch.setattr(
        dataflow_routes_magic_etl_tile_documentation,
        "get_magic_etl_tile_documentation_v1",
        v1,
    )
    dataflow = SimpleNamespace(auth=MagicMock())

    res = await _expect(lambda: MagicETL_Dataflow.instructions(dataflow), error)

    assert res == ("v1 docs" if error is DOMO else None)
    assert v1.await_count == (1 if error is DOMO else 0)


async def test_upload_folder_existence_check(monkeypatch, tmp_path, error):
    (tmp_path / "a.txt").write_text("x")
    monkeypatch.setattr(
        jupyter_routes_content, "get_jupyter_content", AsyncMock(side_effect=error)
    )
    create = AsyncMock()
    monkeypatch.setattr(jupyter_routes_content, "create_jupyter_obj", create)
    monkeypatch.setattr(jupyter_routes_content, "create_folder", AsyncMock())

    await _expect(
        lambda: DomoJupyterWorkspace.upload_folder(
            SimpleNamespace(auth=MagicMock()),
            target_folder=str(tmp_path),
            remote_folder="remote",
        ),
        error,
    )

    assert create.await_count == (1 if error is DOMO else 0)


async def test_domo_workflow_validator(monkeypatch, error):
    version = SimpleNamespace(
        tiles=[1],
        validate_definition=lambda: (True, []),
        validate_with_domo=AsyncMock(side_effect=error),
    )
    monkeypatch.setattr(
        DomoWorkflow,
        "get_entity_by_id",
        AsyncMock(
            return_value=SimpleNamespace(get_version=AsyncMock(return_value=version))
        ),
    )

    res = await _expect(
        lambda: DomoWorkflow.validate_model_version(
            auth=MagicMock(),
            model_id="m",
            version="1",
            use_domo_validator=True,
        ),
        error,
    )

    if error is DOMO:
        assert res[0] is False


async def test_workflow_metadata_lookup_after_403(monkeypatch, error):
    monkeypatch.setattr(
        workflow_routes.gd,
        "get_data",
        AsyncMock(
            return_value=SimpleNamespace(is_success=False, status=403, response="no")
        ),
    )
    monkeypatch.setattr(workflow_routes, "get_workflow", AsyncMock(side_effect=error))
    expected = workflow_routes.Workflow_CRUD_Error if error is DOMO else RuntimeError

    with pytest.raises(expected):
        await workflow_routes.upsert_workflow_version.__wrapped__(
            auth=MagicMock(), model_id="m", version="1", saved_json="{}"
        )


async def test_column_lineage_view_definition(error):
    entity = SimpleNamespace(
        ViewDefinition=SimpleNamespace(get=AsyncMock(side_effect=error))
    )
    lineage = SimpleNamespace(
        lineage=[SimpleNamespace(entity=entity, type="DATA_SOURCE", id="d1")],
        parent=None,
    )

    await _expect(lambda: DomoLineage_ColumnMixin.get_column_lineage(lineage), error)


async def test_column_lineage_action_errors_propagate():
    class Actions:
        @property
        def column_relationships(self):
            raise UNKNOWN

    lineage = SimpleNamespace(
        lineage=[
            SimpleNamespace(
                entity=SimpleNamespace(Actions=Actions()), type="DATAFLOW", id="f1"
            )
        ],
        parent=None,
    )

    with pytest.raises(RuntimeError):
        await DomoLineage_ColumnMixin.get_column_lineage(lineage)


async def test_federated_dataset_trace(error):
    entity = SimpleNamespace(
        is_federated=True,
        Lineage=SimpleNamespace(get_federated_lineage=AsyncMock(side_effect=error)),
    )
    link = SimpleNamespace(entity=entity, type="DATA_SOURCE", id="d1")
    mixin = MagicMock()
    mixin.parent = None
    mixin._extract_publisher_dataset_id.return_value = None
    mixin._trace_subscription_chain.return_value = None

    await _expect(
        lambda: DomoLineage_FederationMixin._connect_federated_entities(
            mixin, [link], parent_auth=MagicMock()
        ),
        error,
    )


def _resolver(auth_fn):
    return PublishResolver(
        subscriber_auth=SimpleNamespace(domo_instance="sub"),
        parent_auth_retrieval_fn=auth_fn,
    )


def _one_subscription(monkeypatch):
    monkeypatch.setattr(
        publish_routes_subscriptions,
        "get_subscription_summaries",
        AsyncMock(
            return_value=SimpleNamespace(
                is_success=True,
                response=[
                    {
                        "subscriptionId": "s",
                        "publicationId": "p",
                        "subscriberDomain": "sub",
                        "publisherDomain": "pub",
                    }
                ],
            )
        ),
    )


async def test_documented_one_argument_auth_function_is_called():
    """The documented signature is ``fn(publisher_domain)``."""
    auth = object()

    def get_parent_auth(publisher_domain: str):
        return auth

    found = await _resolver(get_parent_auth)._get_publisher_auth(
        "pub", context=RouteContext()
    )

    assert found is auth


async def test_auth_function_that_takes_context_still_gets_it():
    context = RouteContext()
    seen = []

    async def get_parent_auth(publisher_domain, context=None):
        seen.append(context)
        return "auth"

    await _resolver(get_parent_auth)._get_publisher_auth("pub", context=context)

    assert seen[0] is not None


async def test_unknown_auth_function_error_propagates(monkeypatch):
    _one_subscription(monkeypatch)

    def get_parent_auth(publisher_domain):
        raise UNKNOWN

    with pytest.raises(RuntimeError, match="a bug"):
        await _resolver(get_parent_auth).get_subscription_for_entity(
            entity_type="CARD", subscriber_entity_id="1"
        )


async def test_unknown_content_details_error_propagates(monkeypatch):
    _one_subscription(monkeypatch)
    monkeypatch.setattr(
        publish_routes_content,
        "get_subscriber_content_details",
        AsyncMock(side_effect=UNKNOWN),
    )

    with pytest.raises(RuntimeError, match="a bug"):
        await _resolver(lambda domain: "auth").get_subscription_for_entity(
            entity_type="CARD", subscriber_entity_id="1"
        )


@pytest.mark.parametrize("raised", [ImportError("gone"), UNKNOWN])
def test_lineage_registration(monkeypatch, raised):
    monkeypatch.setattr(registry, "import_module", MagicMock(side_effect=raised))

    if isinstance(raised, ImportError):
        registry._try_register_lineage("DomoCard")
    else:
        with pytest.raises(RuntimeError):
            registry._try_register_lineage("DomoCard")


def test_bearer_token_absent_without_a_request():
    assert factory._extract_bearer_token(SimpleNamespace(request_context=None)) is None


def test_bearer_token_unknown_error_propagates():
    class Ctx:
        @property
        def request_context(self):
            raise UNKNOWN

    with pytest.raises(RuntimeError):
        factory._extract_bearer_token(Ctx())
