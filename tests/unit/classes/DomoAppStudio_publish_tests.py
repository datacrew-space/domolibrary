import os

import pytest

from domolibrary.auth.token import DomoTokenAuth
from domolibrary.classes.DomoAppStudio.core import DomoAppStudio

APPSTUDIO_SUBSCRIBER_ID = "804587909"


def _require_env(var_name: str) -> str:
    value = os.getenv(var_name)
    if not value:
        pytest.skip(f"{var_name} must be set for DomoPublishAppStudio integration test")
    return value


async def _get_publisher_auth_for_domain(publisher_domain: str) -> DomoTokenAuth:
    """Resolve publisher auth based on publisher_domain.

    For now, this assumes sandbox-instance is the publisher and uses
    DOMO_SANDBOX_INSTANCE / DOMO_SANDBOX_ACCESS_TOKEN.
    """
    publisher_instance = _require_env("DOMO_SANDBOX_INSTANCE")
    publisher_token = _require_env("DOMO_SANDBOX_ACCESS_TOKEN")

    # Normalize domain for comparison
    expected_domain = f"{publisher_instance}.domo.com"
    if publisher_domain != expected_domain:
        pytest.skip(
            f"Publisher domain {publisher_domain} does not match expected {expected_domain}"
        )

    return DomoTokenAuth(
        domo_instance=publisher_instance,
        domo_access_token=publisher_token,
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_publish_appstudio_can_resolve_parent_in_sandbox_instance():
    """End-to-end test for DomoPublishAppStudio cross-instance behavior.

    Starting from a subscriber AppStudio app in example-instance, verify we can:
    - Construct a DomoPublishAppStudio on the subscriber instance
    - Discover its subscription using publisher-side content via .Federation
    - Resolve the parent publication on sandbox-instance via .Federation
    - Retrieve the publisher-side AppStudio app entity via .Federation
    """
    subscriber_instance = _require_env("DOMO_INSTANCE")
    subscriber_token = _require_env("DOMO_ACCESS_TOKEN")

    subscriber_auth = DomoTokenAuth(
        domo_instance=subscriber_instance,
        domo_access_token=subscriber_token,
    )

    # Create the app with federation support on the subscriber side
    app = await DomoAppStudio.get_by_id(
        appstudio_id=APPSTUDIO_SUBSCRIBER_ID,
        auth=subscriber_auth,
        debug_api=False,
    )

    assert isinstance(app, DomoAppStudio), (
        "Expected DomoAppStudio instance on subscriber side"
    )

    # Discover subscription via .Federation helper
    subscription = await app.Federation.ensure_subscription(
        retrieve_parent_auth_fn=_get_publisher_auth_for_domain,
        entity_type="DATA_APP",
        entity_id=str(app.id),
    )
    assert subscription is not None, "Subscription must be resolved for published app"

    # Resolve parent publication via .Federation helper
    publisher_auth = await app.Federation.get_publisher_auth()
    parent_publication = await app.Federation.get_parent_publication(
        parent_auth=publisher_auth,
    )
    assert parent_publication is not None, "Parent publication must be resolved"
    assert parent_publication.entity_type == "PUBLICATION"

    # Retrieve publisher-side app via .Federation helper
    parent_app = await app.Federation.get_publisher_entity(
        parent_auth=publisher_auth,
    )
    assert parent_app is not None, "Publisher-side AppStudio app must be resolved"
    # Basic sanity: IDs should differ across instances, but types should match AppStudio
    assert hasattr(parent_app, "entity_type")
    assert parent_app.entity_type == "DATA_APP"
