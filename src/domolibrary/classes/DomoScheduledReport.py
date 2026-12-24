from __future__ import annotations

__all__ = ["DomoScheduledReport", "RecipientType", "ReportRecipient"]

from dataclasses import dataclass, field
from enum import Enum

from ..auth.base import DomoAuth
from ..client.context import RouteContext
from ..routes import scheduled_reports as routes


class RecipientType(Enum):
    EMAIL = "EMAIL"
    USER_ID = "USER_ID"
    GROUP_ID = "GROUP_ID"


@dataclass
class ReportRecipient:
    """A single recipient for a Report Builder distribution."""

    type: RecipientType
    value: str

    def to_dict(self) -> dict:
        return {"type": self.type.value, "value": self.value}

    @classmethod
    def email(cls, address: str) -> ReportRecipient:
        return cls(type=RecipientType.EMAIL, value=address)

    @classmethod
    def user(cls, user_id: str) -> ReportRecipient:
        return cls(type=RecipientType.USER_ID, value=user_id)

    @classmethod
    def group(cls, group_id: str) -> ReportRecipient:
        return cls(type=RecipientType.GROUP_ID, value=group_id)


@dataclass
class DomoScheduledReport:
    """
    Represents a Domo Report Builder schedule.

    Wraps the Scheduled Reports API to allow programmatic triggering of
    App Studio Report Builder distributions — useful for bridging the gap
    between Domo Workflows (which lack a native Report Builder tile) and
    report delivery.

    Usage:
        auth = DomoTokenAuth(domo_instance="mycompany", domo_access_token="...")

        # By schedule ID
        report = DomoScheduledReport(schedule_id="abc123", auth=auth)
        await report.send_now([ReportRecipient.email("user@example.com")])

        # By view ID
        report = DomoScheduledReport(view_id="def456", auth=auth)
        await report.send_now([ReportRecipient.email("user@example.com")])

        # Using the factory (populates metadata from the API)
        report = await DomoScheduledReport.get_by_id(auth=auth, schedule_id="abc123")
    """

    auth: DomoAuth
    schedule_id: str | None = None
    view_id: str | None = None
    name: str | None = None
    enabled: bool | None = None
    raw: dict = field(default_factory=dict, repr=False)

    def __post_init__(self):
        if not self.schedule_id and not self.view_id:
            raise ValueError("DomoScheduledReport requires schedule_id or view_id")

    @classmethod
    def _from_api_response(cls, data: dict, auth: DomoAuth) -> DomoScheduledReport:
        return cls(
            auth=auth,
            schedule_id=str(data.get("id", "")),
            view_id=str(data.get("viewId", "")) if data.get("viewId") else None,
            name=data.get("name"),
            enabled=data.get("enabled"),
            raw=data,
        )

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        schedule_id: str,
        context: RouteContext | None = None,
    ) -> DomoScheduledReport:
        res = await routes.get_report_schedule_by_id(
            auth=auth,
            schedule_id=schedule_id,
            context=context,
        )
        return cls._from_api_response(res.response, auth=auth)

    @classmethod
    async def get_all(
        cls,
        auth: DomoAuth,
        context: RouteContext | None = None,
    ) -> list[DomoScheduledReport]:
        res = await routes.get_report_schedules(auth=auth, context=context)
        schedules = res.response if isinstance(res.response, list) else []
        return [cls._from_api_response(s, auth=auth) for s in schedules]

    async def send_now(
        self,
        recipients: list[ReportRecipient],
        context: RouteContext | None = None,
    ):
        """
        Immediately trigger this report's distribution to the given recipients.

        Args:
            recipients: List of ReportRecipient objects
            context: Optional RouteContext

        Returns:
            ResponseGetData — 202 Accepted on success

        Raises:
            ReportSchedule_SEND_Error: If the send operation fails
            ValueError: If neither schedule_id nor view_id is set
        """
        body = [r.to_dict() for r in recipients]

        if self.schedule_id:
            return await routes.send_report_now_by_schedule_id(
                auth=self.auth,
                schedule_id=self.schedule_id,
                recipients=body,
                context=context,
            )

        return await routes.send_report_now_by_view_id(
            auth=self.auth,
            view_id=self.view_id,
            recipients=body,
            context=context,
        )
