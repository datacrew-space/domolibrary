"""A class-based approach for interpreting Domo schedule configurations"""

__all__ = [
    "DomoCronSchedule",
    "DomoManualSchedule",
    "DomoSchedule",
    "DomoSchedule_Base",
    "ScheduleFrequencyEnum",
    "ScheduleType",
]

import datetime as dt
import json
import re
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

# from ...auth import DomoAuth
from ...base.base import DomoBase, DomoEnumMixin
from ...utils import quartz_cron


class ScheduleFrequencyEnum(DomoEnumMixin, Enum):
    """Common schedule frequency types"""

    MANUAL = "MANUAL"
    ONCE = "ONCE"
    MINUTELY = "MINUTELY"
    HOURLY = "HOURLY"
    DAILY = "DAILY"
    WEEKLY = "WEEKLY"
    MONTHLY = "MONTHLY"
    YEARLY = "YEARLY"
    CUSTOM_CRON = "CUSTOM_CRON"


class ScheduleType(DomoEnumMixin, Enum):
    """Schedule configuration types"""

    MANUAL = "MANUAL"
    CRON = "CRON"


@dataclass
class DomoSchedule_Base(DomoBase, ABC):
    """Base class for interpreting and managing Domo schedule configurations"""

    # Raw schedule data
    schedule_start_date: dt.datetime | None = None

    # Interpreted schedule information
    frequency: ScheduleFrequencyEnum = ScheduleFrequencyEnum.MANUAL
    schedule_type: ScheduleType = ScheduleType.MANUAL

    # Detailed frequency information
    interval: int = 1
    minute: int | None = None
    hour: int | None = None
    day_of_week: list[int] | None = None  # 0=Sunday, 6=Saturday
    day_of_month: list[int] | None = None
    month: list[int] | None = None

    # Schedule metadata
    timezone: str | None = None
    is_active: bool = True
    next_run_time: dt.datetime | None = None

    # Raw data for reference
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    parent: Any = field(
        default=None, repr=None
    )  # DomoDataset, DomoStream, DomoDataflow

    def __post_init__(self):
        """Post-initialization to interpret the schedule configuration"""
        self._interpret_schedule()

    @property
    def is_manual(self) -> bool:
        """True when this schedule resolves to manual execution.

        Checks `advanced_schedule_json["type"]` when present, before falling
        back to `schedule_expression` — a schedule built entirely from
        `advancedScheduleJson` (no plain cron string) has no
        `schedule_expression`, and that field defaulting to `""` used to
        match the manual-marker set below unconditionally, so a dataset
        scheduled via `advancedScheduleJson` always read as MANUAL
        regardless of what `type` it actually carried (issue #1505).
        """
        if self.frequency == ScheduleFrequencyEnum.MANUAL:
            return True

        advanced = getattr(self, "advanced_schedule_json", None)
        if advanced:
            advanced_type = str(advanced.get("type", "")).strip().upper()
            return advanced_type == "MANUAL"

        expression = str(getattr(self, "schedule_expression", "") or "").strip().upper()
        return expression in {"", "MANUAL", "NONE"}

    @property
    def is_scheduled(self) -> bool:
        """True when this schedule is not manual execution."""
        return not self.is_manual

    @abstractmethod
    def _interpret_schedule(self):
        """Interpret the schedule configuration from raw data - implemented by subclasses"""

    @staticmethod
    def _extract_schedule_components(schedule_data: dict[str, Any]) -> dict[str, Any]:
        """Extract schedule components from advanced JSON configuration"""
        components = {
            "timezone": schedule_data.get("timezone"),
            "interval": schedule_data.get("interval", 1),
            "minute": schedule_data.get("minute"),
            "hour": schedule_data.get("hour"),
            "day_of_week": schedule_data.get("daysOfWeek"),
            "day_of_month": schedule_data.get("daysOfMonth"),
            "month": schedule_data.get("months"),
        }

        # Extended parsing for 'type' and 'at' fields
        # "MANUAL" is a real value Domo sends here (not just MINUTE..YEAR) —
        # without it, an advancedScheduleJson with type "MANUAL" fell through
        # to the CUSTOM_CRON default instead. Found alongside issue #1505's
        # is_manual gap; same root cause (advancedScheduleJson.type ignored).
        type_map = {
            "MANUAL": ScheduleFrequencyEnum.MANUAL,
            "MINUTE": ScheduleFrequencyEnum.MINUTELY,
            "HOUR": ScheduleFrequencyEnum.HOURLY,
            "DAY": ScheduleFrequencyEnum.DAILY,
            "WEEK": ScheduleFrequencyEnum.WEEKLY,
            "MONTH": ScheduleFrequencyEnum.MONTHLY,
            "YEAR": ScheduleFrequencyEnum.YEARLY,
        }
        if "type" in schedule_data:
            type_str = str(schedule_data["type"]).upper()
            components["frequency"] = type_map.get(
                type_str, ScheduleFrequencyEnum.CUSTOM_CRON
            )
        else:
            components["frequency"] = ScheduleFrequencyEnum.CUSTOM_CRON

        # Parse 'at' field for hour and minute
        at_str = schedule_data.get("at")
        if at_str:
            # Expect format like '09:02 AM' or '14:30'
            import re

            match = re.match(
                r"(\d{1,2}):(\d{2})\s*(AM|PM)?", at_str.strip(), re.IGNORECASE
            )
            if match:
                hour = int(match.group(1))
                minute = int(match.group(2))
                ampm = match.group(3)
                if ampm:
                    if ampm.upper() == "PM" and hour < 12:
                        hour += 12
                    elif ampm.upper() == "AM" and hour == 12:
                        hour = 0
                components["hour"] = hour
                components["minute"] = minute

        # Determine frequency from explicit 'frequency' field if present
        if schedule_data.get("frequency"):
            freq_str = schedule_data["frequency"].upper()
            if freq_str in [f.value for f in ScheduleFrequencyEnum]:
                components["frequency"] = ScheduleFrequencyEnum(freq_str)

        return components

    @staticmethod
    def _normalize_expression(expression: str) -> str:
        """Normalize schedule expression for parsing"""
        return expression.upper().strip() if expression else ""

    @staticmethod
    def _detect_expression_type(
        expr: str,
    ) -> tuple[ScheduleFrequencyEnum, ScheduleType]:
        """Detect the type and frequency from expression"""
        # Manual execution
        if expr in ["MANUAL", "NONE", ""]:
            return ScheduleFrequencyEnum.MANUAL, ScheduleType.MANUAL

        # Once execution
        if expr in ["ONCE", "RUN_ONCE"]:
            return ScheduleFrequencyEnum.ONCE, ScheduleType.CRON

        # Default for expressions that need further parsing
        return ScheduleFrequencyEnum.CUSTOM_CRON, ScheduleType.CRON

    def _is_cron_expression(self, expr: str) -> bool:
        """True when `expr` has the field count of a Quartz cron expression.

        Domo's real trigger expressions are 6- or 7-field Quartz cron
        (second minute hour day-of-month month day-of-week [year]), not
        5-field Unix cron — see issue #1505. This only checks shape;
        `_parse_cron_expression` does the real parsing and raises loudly
        on a value that looks like Quartz cron but isn't valid.
        """
        return len(expr.split()) in (6, 7)

    def _parse_cron_expression(self, expr: str) -> None:
        """Parse a Quartz-style cron expression (6 or 7 fields).

        Raises `QuartzCronParseError` on a malformed expression instead of
        silently leaving frequency/fields unset — an unparseable schedule
        must not read as "no schedule" (issue #1505).
        """
        cron = quartz_cron.parse_quartz_cron(expr)

        # Quartz day-of-week is 1=SUN..7=SAT; this class's day_of_week is
        # 0=Sunday..6=Saturday (see the dataclass field comment).
        self.day_of_week = (
            sorted(value - 1 for value in cron.days_of_week)
            if cron.days_of_week is not None
            else None
        )
        self.day_of_month = (
            sorted(cron.days_of_month) if cron.days_of_month is not None else None
        )
        self.month = sorted(cron.months) if cron.months is not None else None
        # hour/minute are single ints on this class; a multi-value Quartz
        # field (a list, a range, a `*/n` step) is represented by its
        # earliest value — good enough for get_human_readable_schedule(),
        # not used for next_run_time (computed straight from the parsed
        # expression by compute_next_run_time(), not from these fields).
        self.hour = min(cron.hours) if cron.hours is not None else None
        self.minute = min(cron.minutes) if cron.minutes is not None else None

        self._infer_frequency_from_components()

    @staticmethod
    def _parse_simple_expression_components(expr: str) -> dict[str, Any]:
        """Parse simple schedule expression and return components"""
        expr_lower = expr.lower()

        # Define patterns for different time units
        patterns = [
            (r"(\d+)\s*minute", ScheduleFrequencyEnum.MINUTELY),
            (r"(\d+)\s*hour", ScheduleFrequencyEnum.HOURLY),
            (r"(\d+)\s*day", ScheduleFrequencyEnum.DAILY),
            (r"(\d+)\s*week", ScheduleFrequencyEnum.WEEKLY),
            (r"(\d+)\s*month", ScheduleFrequencyEnum.MONTHLY),
        ]

        # Check for daily patterns
        if "daily" in expr_lower:
            match = re.search(r"(\d+)\s*daily", expr_lower)
            interval = int(match.group(1)) if match else 1
            return {"frequency": ScheduleFrequencyEnum.DAILY, "interval": interval}

        # Check other patterns
        for pattern, frequency in patterns:
            if frequency.value.lower()[:-2] in expr_lower:  # Remove 'LY' suffix
                match = re.search(pattern, expr_lower)
                interval = int(match.group(1)) if match else 1
                return {"frequency": frequency, "interval": interval}

        return {"frequency": ScheduleFrequencyEnum.CUSTOM_CRON, "interval": 1}

    def _parse_simple_expression(self, expr: str):
        """Parse simple schedule expressions"""
        components = self._parse_simple_expression_components(expr)

        self.frequency = components["frequency"]
        self.interval = components["interval"]

    def _infer_frequency_from_components(self):
        """Infer frequency based on available time components"""
        if self.day_of_week is not None:
            self.frequency = ScheduleFrequencyEnum.WEEKLY
        elif self.day_of_month is not None:
            self.frequency = ScheduleFrequencyEnum.MONTHLY
        elif self.month is not None:
            self.frequency = ScheduleFrequencyEnum.YEARLY
        elif self.hour is not None:
            self.frequency = ScheduleFrequencyEnum.DAILY
        elif self.minute is not None:
            self.frequency = ScheduleFrequencyEnum.HOURLY
        else:
            self.frequency = ScheduleFrequencyEnum.CUSTOM_CRON

    @staticmethod
    def _extract_field_mappings(obj: dict[str, Any]) -> dict[str, Any]:
        """Extract and map field names from input dictionary"""
        return {
            "start_date_raw": obj.get("scheduleStartDate") or obj.get("startDate"),
            "schedule_expr": obj.get("scheduleExpression") or obj.get("expression"),
            "advanced_json": obj.get("advancedScheduleJson")
            or obj.get("advancedSchedule"),
            "timezone": obj.get("timezone"),
            "is_active": obj.get("isActive", True),
        }

    @staticmethod
    def _extract_scheduler_fields(obj: dict[str, Any]) -> dict[str, Any]:
        """Extract all scheduler-relevant fields for raw storage"""
        scheduler_fields = {}

        # Common scheduler field names to capture
        scheduler_field_names = [
            "scheduleExpression",
            "scheduleStartDate",
            "advancedScheduleJson",
            "scheduleRetryExpression",
            "scheduleRetryCount",
            "timezone",
            "isActive",
            "nextRunTime",
            "lastRunTime",
            "scheduleActive",
            "expression",
            "startDate",
            "advancedSchedule",
            "retryExpression",
            "retryCount",
        ]

        # Extract any scheduler-related fields that exist in obj
        for field_name in scheduler_field_names:
            if field_name in obj:
                scheduler_fields[field_name] = obj[field_name]

        return scheduler_fields

    @staticmethod
    def _parse_datetime_input(date_input: Any) -> dt.datetime | None:
        """Parse various datetime input formats into datetime object"""
        if not date_input:
            return None

        # String formats
        if isinstance(date_input, str):
            # Try ISO format first
            try:
                return dt.datetime.fromisoformat(date_input.replace("Z", "+00:00"))
            except ValueError:
                pass

            # Try standard format
            try:
                return dt.datetime.strptime(date_input, "%Y-%m-%dT%H:%M:%S")
            except ValueError:
                pass

            # Try other common formats
            formats_to_try = [
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d",
                "%m/%d/%Y %H:%M:%S",
                "%m/%d/%Y",
            ]

            for fmt in formats_to_try:
                try:
                    return dt.datetime.strptime(date_input, fmt)
                except ValueError:
                    continue

        # Numeric timestamp (assuming milliseconds)
        elif isinstance(date_input, int | float):
            try:
                # Handle both seconds and milliseconds timestamps
                if date_input > 1e10:  # Likely milliseconds
                    return dt.datetime.fromtimestamp(date_input / 1000)
                # Likely seconds
                return dt.datetime.fromtimestamp(date_input)
            except (ValueError, OSError):
                pass

        return None

    @staticmethod
    def _parse_json_input(json_input: Any) -> dict[str, Any] | None:
        """Parse JSON input that might be string or dict"""
        if not json_input:
            return None

        if isinstance(json_input, dict):
            return json_input

        if isinstance(json_input, str):
            try:
                return json.loads(json_input)
            except json.JSONDecodeError:
                return None

        return None

    def to_dict(
        self, override_fn: Callable | None = None, return_snake_case: bool = False
    ) -> dict[str, Any]:
        """Convert schedule to dictionary format."""
        if override_fn:
            return override_fn(self)

        result = super().to_dict(return_snake_case=return_snake_case)

        schedule_type_key = "schedule_type" if return_snake_case else "scheduleType"
        is_active_key = "is_active" if return_snake_case else "isActive"

        result.update(
            {
                "frequency": self.frequency.value,
                schedule_type_key: self.schedule_type.value,
                "interval": self.interval,
                is_active_key: self.is_active,
            }
        )

        schedule_start_date_key = (
            "schedule_start_date" if return_snake_case else "scheduleStartDate"
        )
        if self.schedule_start_date:
            result[schedule_start_date_key] = self.schedule_start_date.isoformat()

        day_of_week_key = "day_of_week" if return_snake_case else "dayOfWeek"
        if self.day_of_week is not None:
            result[day_of_week_key] = self.day_of_week

        day_of_month_key = "day_of_month" if return_snake_case else "dayOfMonth"
        if self.day_of_month is not None:
            result[day_of_month_key] = self.day_of_month

        next_run_time_key = "next_run_time" if return_snake_case else "nextRunTime"
        if self.next_run_time:
            result[next_run_time_key] = self.next_run_time.isoformat()

        return result

    def get_human_readable_schedule(self) -> str:  # noqa: C901
        """Get a human-readable description of the schedule"""
        # Check if advanced_schedule_json indicates a different actual type
        if hasattr(self, "advanced_schedule_json") and self.advanced_schedule_json:
            actual_type = self.advanced_schedule_json.get("type", "").upper()
            if (
                actual_type == "MANUAL"
                and self.frequency != ScheduleFrequencyEnum.MANUAL
            ):
                return f"Manual execution (configured as {self.frequency.value})"

        if self.frequency == ScheduleFrequencyEnum.MANUAL:
            return "Manual execution"

        if self.frequency == ScheduleFrequencyEnum.ONCE:
            if self.schedule_start_date:
                return (
                    f"Run once on {self.schedule_start_date.strftime('%Y-%m-%d %H:%M')}"
                )
            return "Run once"

        base_desc = ""

        if self.frequency == ScheduleFrequencyEnum.MINUTELY:
            base_desc = f"Every {self.interval} minute(s)"
        elif self.frequency == ScheduleFrequencyEnum.HOURLY:
            base_desc = f"Every {self.interval} hour(s)"
            if self.minute is not None:
                base_desc += f" at {self.minute:02d} minutes past the hour"
        elif self.frequency == ScheduleFrequencyEnum.DAILY:
            base_desc = f"Every {self.interval} day(s)"
            if self.hour is not None and self.minute is not None:
                base_desc += f" at {self.hour:02d}:{self.minute:02d}"
        elif self.frequency == ScheduleFrequencyEnum.WEEKLY:
            base_desc = f"Every {self.interval} week(s)"
            if self.day_of_week:
                days = [
                    "Sunday",
                    "Monday",
                    "Tuesday",
                    "Wednesday",
                    "Thursday",
                    "Friday",
                    "Saturday",
                ]
                day_names = [days[day] for day in self.day_of_week if 0 <= day <= 6]
                base_desc += f" on {', '.join(day_names)}"
            if self.hour is not None and self.minute is not None:
                base_desc += f" at {self.hour:02d}:{self.minute:02d}"
        elif self.frequency == ScheduleFrequencyEnum.MONTHLY:
            base_desc = f"Every {self.interval} month(s)"
            if self.day_of_month:
                base_desc += f" on day(s) {', '.join(map(str, self.day_of_month))}"
            if self.hour is not None and self.minute is not None:
                base_desc += f" at {self.hour:02d}:{self.minute:02d}"
        elif self.frequency == ScheduleFrequencyEnum.YEARLY:
            base_desc = f"Every {self.interval} year(s)"
            if self.month:
                month_names = [
                    "Jan",
                    "Feb",
                    "Mar",
                    "Apr",
                    "May",
                    "Jun",
                    "Jul",
                    "Aug",
                    "Sep",
                    "Oct",
                    "Nov",
                    "Dec",
                ]
                month_names_list = [
                    month_names[m - 1] for m in self.month if 1 <= m <= 12
                ]
                base_desc += f" in {', '.join(month_names_list)}"
            if self.day_of_month:
                base_desc += f" on day(s) {', '.join(map(str, self.day_of_month))}"
        elif self.frequency == ScheduleFrequencyEnum.CUSTOM_CRON:
            base_desc = "Custom schedule"

        if self.timezone:
            base_desc += f" ({self.timezone})"

        if not self.is_active:
            base_desc += " [INACTIVE]"

        return base_desc

    def compute_next_run_time(
        self, after_utc: dt.datetime | None = None
    ) -> dt.datetime | None:
        """Compute the next fire time for this schedule's cron expression.

        Domo does not populate `nextRunTime` on live triggers (issue
        #1505), so this computes it from `schedule_expression` instead of
        reading a field Domo never sends. Only a plain Quartz-shaped
        `schedule_expression` (6 or 7 whitespace-separated fields) is
        parsed here; a schedule with no expression, a non-cron simple
        expression (e.g. `"DAILY"`), or an advanced-JSON-only schedule
        returns `None` — `advancedScheduleJson` is a different, non-cron
        -string shape this parser does not attempt to guess at.

        Returns a timezone-aware UTC `datetime`, computed DST-correctly via
        `zoneinfo` against `self.timezone` (defaulting to UTC).

        Raises:
            QuartzCronParseError: `schedule_expression` looks like Quartz
                cron (right field count) but fails to parse — a malformed
                schedule must fail loudly, not silently read as unscheduled.
        """
        expression = getattr(self, "schedule_expression", None)
        if not expression:
            return None
        if len(expression.split()) not in (6, 7):
            return None

        return quartz_cron.compute_next_run_time(
            expression, self.timezone, after_utc=after_utc
        )

    def is_due_now(self, current_time: dt.datetime | None = None) -> bool:
        """Check if the schedule is due to run now (simplified logic)"""
        if not self.is_active or self.frequency == ScheduleFrequencyEnum.MANUAL:
            return False

        if current_time is None:
            current_time = dt.datetime.now()

        if self.schedule_start_date and current_time < self.schedule_start_date:
            return False

        # This is a simplified check - real implementation would need more complex logic
        # based on the specific schedule configuration
        return False  # Placeholder

    def __str__(self) -> str:
        return self.get_human_readable_schedule()

    def __repr__(self) -> str:
        return f"DomoSchedule(frequency={self.frequency.value}, type={self.schedule_type.value})"

    def export_as_dict(
        self, override_fn: Callable | None = None, return_snake_case: bool = False
    ) -> dict[str, Any]:
        """
        Export the schedule as a unified dictionary format.
        Args:
            override_fn: Optional function to override export logic.
            return_snake_case: If True, return keys in snake_case format.
        Returns:
            dict: Unified schedule dictionary.
        """
        if override_fn:
            return override_fn(self)

        # Unified schedule dict
        result = {
            "humanReadable": self.get_human_readable_schedule(),
            "frequency": self.frequency.value if self.frequency else None,
            "scheduleType": (self.schedule_type.value if self.schedule_type else None),
            "interval": self.interval,
            "minute": self.minute,
            "hour": self.hour,
            "dayOfWeek": self.day_of_week,
            "dayOfMonth": self.day_of_month,
            "month": self.month,
            "scheduleStartDate": (
                self.schedule_start_date.isoformat()
                if self.schedule_start_date
                else None
            ),
            "timezone": self.timezone,
            "isActive": self.is_active,
            "nextRunTime": (
                self.next_run_time.isoformat() if self.next_run_time else None
            ),
        }

        # Optionally include raw expression or advanced config if present
        if hasattr(self, "schedule_expression") and self.schedule_expression:
            result["expression"] = self.schedule_expression
        if hasattr(self, "advanced_schedule_json") and self.advanced_schedule_json:
            result["advancedScheduleJson"] = self.advanced_schedule_json

        # Convert to snake_case if requested
        if return_snake_case:
            from ...utils.convert import convert_str_to_snake_case

            result = {
                convert_str_to_snake_case(k, is_pascal=True): v
                for k, v in result.items()
            }

        return result

    async def refresh(
        self,
        session: Any | None = None,
        debug_api: bool = False,
        is_suppress_no_config: bool = False,
        **kwargs,
    ) -> "DomoSchedule_Base":
        """Refresh schedule data by refreshing the parent entity.

        This method calls the parent entity's refresh() method, which updates
        the parent's raw data. The schedule then re-initializes itself from
        the updated parent data.

        Note: If the schedule type changes (e.g., Manual to Cron), this method
        updates the instance in place. The parent entity should recreate the
        Schedule subentity if type safety is critical.

        Args:
            session: Optional httpx.AsyncClient session for API requests
            debug_api: Enable debug output for API calls
            is_suppress_no_config: Suppress errors for missing configs

        Returns:
            Self (with updated schedule data)

        Raises:
            AttributeError: If parent is None or doesn't support refresh
        """
        if not self.parent:
            raise AttributeError("Cannot refresh schedule: parent entity is not set")

        # Refresh the parent entity
        if hasattr(self.parent, "refresh") and callable(self.parent.refresh):
            await self.parent.refresh(
                session=session,
                debug_api=debug_api,
                is_suppress_no_config=is_suppress_no_config,
                **kwargs,
            )
        else:
            raise AttributeError(
                f"Parent entity {type(self.parent).__name__} does not have a refresh() method"
            )

        # Extract updated schedule data from parent's raw response
        parent_raw = getattr(self.parent, "raw", {})

        # Get scheduler fields from parent
        scheduler_raw = self._extract_scheduler_fields(parent_raw)
        self.raw = scheduler_raw

        # Re-extract and parse the updated schedule components
        field_mappings = self._extract_field_mappings(parent_raw)

        # Update schedule start date
        self.schedule_start_date = self._parse_datetime_input(
            field_mappings["start_date_raw"]
        )

        # Update basic fields
        self.timezone = field_mappings["timezone"]
        self.is_active = field_mappings["is_active"]

        # Update schedule expression if present
        if hasattr(self, "schedule_expression"):
            self.schedule_expression = field_mappings["schedule_expr"]  # type: ignore

        # Update advanced JSON if present - this may cause type to change
        advanced_json_raw = field_mappings["advanced_json"]
        if hasattr(self, "advanced_schedule_json"):
            self.advanced_schedule_json = self._parse_json_input(  # type: ignore
                advanced_json_raw
            )

        # Re-interpret the schedule to update frequency, interval, etc.
        # Note: For DomoManualSchedule, this will still set to MANUAL
        # For DomoCronSchedule, this will re-parse the cron/advanced config
        self._interpret_schedule()

        return self


@dataclass
class DomoManualSchedule(DomoSchedule_Base):
    """Schedule for manual execution only"""

    schedule_expression: str | None = None

    def _interpret_schedule(self):
        """Interpret manual schedule configuration"""
        self.schedule_type = ScheduleType.MANUAL
        self.frequency = ScheduleFrequencyEnum.MANUAL

    @classmethod
    def from_dict(
        cls, obj: dict[str, Any], parent: Any = None, **kwargs
    ) -> "DomoManualSchedule":
        """Create DomoManualSchedule from dictionary/API response"""
        field_mappings = cls._extract_field_mappings(obj)
        start_date = cls._parse_datetime_input(field_mappings["start_date_raw"])

        # Extract only scheduler-relevant fields for raw storage
        scheduler_raw = cls._extract_scheduler_fields(obj)

        return cls(
            parent=parent,
            schedule_start_date=start_date,
            schedule_expression=field_mappings["schedule_expr"],
            timezone=field_mappings["timezone"],
            is_active=field_mappings["is_active"],
            raw=scheduler_raw,
            **kwargs,
        )


@dataclass
class DomoCronSchedule(DomoSchedule_Base):
    """Schedule based on cron-like expressions, advanced JSON, or simple expressions"""

    schedule_expression: str | None = None
    advanced_schedule_json: dict[str, Any] | None = None

    def _interpret_schedule(self):
        """Interpret schedule from expression or advanced JSON"""
        self.schedule_type = ScheduleType.CRON

        # Priority 1: Advanced schedule JSON
        if self.advanced_schedule_json:
            self._interpret_advanced_schedule()
            return

        # Priority 2: Schedule expression
        if self.schedule_expression:
            self._interpret_expression_schedule()
            return

        # Default to manual if no configuration
        self.frequency = ScheduleFrequencyEnum.MANUAL

    def _interpret_advanced_schedule(self):
        """Interpret advanced schedule JSON configuration"""
        # Extract components using utility function
        components = self._extract_schedule_components(self.advanced_schedule_json)

        # Apply components to instance
        self.timezone = components["timezone"]
        self.interval = components["interval"]
        self.minute = components["minute"]
        self.hour = components["hour"]
        self.day_of_week = components["day_of_week"]
        self.day_of_month = components["day_of_month"]
        self.month = components["month"]
        self.frequency = components["frequency"]

        # Determine frequency based on available components if not explicitly set
        if components[
            "frequency"
        ] == ScheduleFrequencyEnum.CUSTOM_CRON and not self.advanced_schedule_json.get(
            "frequency"
        ):
            self._infer_frequency_from_components()

    def _interpret_expression_schedule(self):
        """Interpret cron-like or simple schedule expression"""
        expr = self._normalize_expression(self.schedule_expression)

        # Detect basic expression type
        frequency, _ = self._detect_expression_type(expr)
        self.frequency = frequency

        # If it's manual, return early
        if frequency == ScheduleFrequencyEnum.MANUAL:
            return

        # Try to parse cron expression (basic patterns)
        if self._is_cron_expression(expr):
            self._parse_cron_expression(expr)
            self.next_run_time = self.compute_next_run_time()
        else:
            # Try simple frequency patterns
            self._parse_simple_expression(expr)

    @classmethod
    def from_dict(
        cls,
        obj: dict[str, Any],
        parent: Any | None = None,
        **kwargs,
    ) -> "DomoCronSchedule":
        """Create DomoCronSchedule from dictionary/API response"""
        field_mappings = cls._extract_field_mappings(obj)
        start_date = cls._parse_datetime_input(field_mappings["start_date_raw"])
        advanced_json = cls._parse_json_input(field_mappings["advanced_json"])

        # Extract only scheduler-relevant fields for raw storage
        scheduler_raw = cls._extract_scheduler_fields(obj)

        return cls(
            parent=parent,
            schedule_start_date=start_date,
            schedule_expression=field_mappings["schedule_expr"],
            advanced_schedule_json=advanced_json,
            timezone=field_mappings["timezone"],
            is_active=field_mappings["is_active"],
            raw=scheduler_raw,
            **kwargs,
        )


class DomoSchedule:
    """Factory for schedule parsing.

    Some entities (e.g. Streams, Triggers) treat schedule configuration as an
    attached subentity but need a consistent entry point.
    """

    @staticmethod
    def determine_schedule_type(obj: dict[str, Any] | None) -> type[DomoSchedule_Base]:
        """Determine the appropriate schedule subclass for the given raw payload."""
        if not obj:
            return DomoManualSchedule

        field_mappings = DomoSchedule_Base._extract_field_mappings(obj)

        advanced_json = DomoSchedule_Base._parse_json_input(
            field_mappings["advanced_json"]
        )
        if advanced_json:
            # Advanced schedule present → cron-like schedule.
            # Manual schedules generally do not include advancedScheduleJson.
            return DomoCronSchedule

        expr = field_mappings["schedule_expr"]
        if expr:
            # Any non-empty expression should be parsed as a cron-like schedule.
            return DomoCronSchedule

        return DomoManualSchedule

    @classmethod
    def from_dict(
        cls,
        obj: dict[str, Any] | None,
        parent: Any | None = None,
        **kwargs,
    ) -> DomoSchedule_Base:
        """Create a schedule instance from a raw dict."""
        schedule_cls = cls.determine_schedule_type(obj)
        if obj is None:
            obj = {}
        return schedule_cls.from_dict(obj=obj, parent=parent, **kwargs)

    @classmethod
    def from_parent(
        cls,
        parent: Any,
        obj: dict[str, Any] | None = None,
        **kwargs,
    ) -> DomoSchedule_Base:
        """Create a schedule instance from a parent entity and (optional) raw payload."""
        if obj is None:
            obj = getattr(parent, "raw", None) or {}
        return cls.from_dict(obj=obj, parent=parent, **kwargs)
