"""
Unit tests for objectives (goals) body generator functions.

These tests do not call the live API - they verify the payload shape
produced by the generate_* helper functions in domolibrary.routes.objectives.
"""

from domolibrary.routes.objectives.crud import generate_create_objective_body
from domolibrary.routes.objectives.key_results import generate_create_key_result_body
from domolibrary.routes.objectives.tags import (
    generate_create_category_body,
    generate_create_tag_body,
)


def test_generate_create_objective_body_minimal():
    body = generate_create_objective_body(name="My Goal", period_id=2)

    assert body["name"] == "My Goal"
    assert body["periodId"] == 2
    assert body["status"] == "NOT_STARTED"
    assert body["type"] == "PERSONAL"
    assert body["writeAccess"] is True
    assert body["owners"] == []
    assert body["assignees"] == []
    assert body["keyResults"] == []
    assert body["tags"] == []
    assert body["ownerId"] is None
    assert body["parentId"] is None


def test_generate_create_objective_body_full():
    owners = [{"ownerId": 12345, "ownerType": "USER", "primary": True}]

    body = generate_create_objective_body(
        name="My Goal",
        period_id=2,
        description="A description",
        starts_at="2025-01-01T12:00:00",
        expires_at="2025-06-01T12:00:00",
        status="GOOD",
        owner_id=12345,
        owners=owners,
        assignees=[],
        parent_id=None,
        key_results=[],
        tags=[],
        write_access=True,
        type="TEAM",
    )

    assert body == {
        "name": "My Goal",
        "description": "A description",
        "startsAt": "2025-01-01T12:00:00",
        "expiresAt": "2025-06-01T12:00:00",
        "status": "GOOD",
        "ownerId": 12345,
        "owners": owners,
        "assignees": [],
        "periodId": 2,
        "parentId": None,
        "keyResults": [],
        "tags": [],
        "writeAccess": True,
        "type": "TEAM",
    }


def test_generate_create_key_result_body_minimal():
    body = generate_create_key_result_body(name="Key Result 1", owner_id=12345)

    key_result = body["keyResult"]
    assert key_result["name"] == "Key Result 1"
    assert key_result["ownerId"] == 12345
    assert key_result["ownerType"] == "USER"
    assert key_result["owners"] == [{"ownerId": 12345, "ownerType": "USER"}]
    assert key_result["state"] == "OPEN"
    assert key_result["status"] == "NOT_STARTED"
    assert key_result["operator"] == "GREATER_THAN_EQUALS_TO"
    assert key_result["colorValue"] == "#F34847"


def test_generate_create_key_result_body_full():
    owners = [{"ownerId": 12345, "ownerType": "USER", "primary": True}]

    body = generate_create_key_result_body(
        name="Key Result 1",
        owner_id=12345,
        owner_type="USER",
        owners=owners,
        state="OPEN",
        description="desc",
        alert_id=213,
        resource_id="12345",
        resource_type="CARD",
        data_achievement_score=0.0,
        measurement="",
        start_value=1,
        current_value=1,
        target_value=1,
        status="POOR",
        color_value="#F34847",
        operator="GREATER_THAN_EQUALS_TO",
    )

    assert body == {
        "keyResult": {
            "state": "OPEN",
            "ownerId": 12345,
            "ownerType": "USER",
            "owners": owners,
            "alertId": 213,
            "resourceId": "12345",
            "resourceType": "CARD",
            "name": "Key Result 1",
            "description": "desc",
            "dataAchievementScore": 0.0,
            "measurement": "",
            "startValue": 1,
            "currentValue": 1,
            "targetValue": 1,
            "status": "POOR",
            "colorValue": "#F34847",
            "operator": "GREATER_THAN_EQUALS_TO",
        }
    }


def test_generate_create_tag_body_without_category():
    body = generate_create_tag_body(name="My Tag")

    assert body == {"name": "My Tag"}


def test_generate_create_tag_body_with_category():
    body = generate_create_tag_body(name="My Tag", category_id=1, category_name="Sales")

    assert body == {
        "name": "My Tag",
        "category": {"id": 1, "name": "Sales"},
    }


def test_generate_create_category_body():
    body = generate_create_category_body(name="My Category")

    assert body == {"name": "My Category"}
