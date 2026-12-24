"""
PDP (Personalized Data Permissions) system using the unified entities architecture.

This module models PDP policies as entities and parameters.
Relationship associations are pending refactor to the new Relationships system.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

from domolibrary.base.base import DomoEnumMixin
from domolibrary.base.entities import DomoEntity, DomoSubEntity

from ...auth.base import DomoAuth
from ...client.context import RouteContext
from ...routes.pdp import core as pdp_routes_core
from ...routes.pdp.exceptions import PDP_GET_Error


class PDPOperator(DomoEnumMixin, Enum):
    """Operators available for PDP policy parameters."""

    EQUALS = "EQUALS"
    NOT_EQUALS = "NOT_EQUALS"
    GREATER_THAN = "GREATER_THAN"
    LESS_THAN = "LESS_THAN"
    GREATER_THAN_EQUAL = "GREATER_THAN_EQUAL"
    LESS_THAN_EQUAL = "LESS_THAN_EQUAL"
    BETWEEN = "BETWEEN"
    NOT_BETWEEN = "NOT_BETWEEN"
    IN = "IN"
    NOT_IN = "NOT_IN"
    CONTAINS = "CONTAINS"
    NOT_CONTAINS = "NOT_CONTAINS"
    STARTS_WITH = "STARTS_WITH"
    ENDS_WITH = "ENDS_WITH"
    IS_NULL = "IS_NULL"
    IS_NOT_NULL = "IS_NOT_NULL"

    default = "EQUALS"  # noqa: PIE796


class PDPParameterType(DomoEnumMixin, Enum):
    """Types of PDP policy parameters."""

    COLUMN = "COLUMN"  # Filter based on dataset column values
    DYNAMIC = "DYNAMIC"  # Filter based on Domo Trusted Attributes
    COMPUTED = "COMPUTED"  # Filter based on computed/derived values

    default = "COLUMN"  # noqa: PIE796


class PDPPolicyStatus(DomoEnumMixin, Enum):
    """Status of PDP policies."""

    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    DRAFT = "DRAFT"
    ARCHIVED = "ARCHIVED"

    default = "ACTIVE"  # noqa: PIE796


@dataclass
class PdpParameter(DomoSubEntity):
    """Represents a single parameter (filter) within a PDP policy.

    Each parameter defines a specific filter condition that will be applied
    to the dataset when users access it through the policy.

    Attributes:
        column_name: The dataset column this parameter filters on
        column_values: list of values to filter by
        operator: The comparison operator to use (equals, greater than, etc.)
        parameter_type: Whether this is a column-based or dynamic filter
        ignore_case: Whether string comparisons should ignore case
        is_required: Whether this parameter must have a value
        description: Human-readable description of what this parameter does
        trusted_attribute_key: For dynamic parameters, the trusted attribute to use
    """

    column_name: str | None = None
    column_values: list[str] = field(default_factory=list)
    operator: PDPOperator | None = PDPOperator.EQUALS
    parameter_type: PDPParameterType | None = PDPParameterType.COLUMN
    ignore_case: bool = True
    is_required: bool = True
    description: str | None = None
    trusted_attribute_key: str | None = None

    def to_api_dict(self) -> dict[str, Any]:
        """Convert parameter to API format for Domo requests."""
        return {
            "columnName": self.column_name,
            "values": self.column_values,
            "operator": (
                self.operator.value if self.operator else PDPOperator.EQUALS.value
            ),
            "type": (
                self.parameter_type.value
                if self.parameter_type
                else PDPParameterType.COLUMN.value
            ),
            "ignoreCase": self.ignore_case,
            "trustedAttributeKey": self.trusted_attribute_key,
        }

    @classmethod
    def from_api_dict(cls, data: dict[str, Any]) -> "PdpParameter":
        """Create parameter from API response data."""
        return cls(
            column_name=data.get("columnName"),
            column_values=data.get("values", []),
            operator=PDPOperator.get(data.get("operator", "EQUALS")),
            parameter_type=PDPParameterType.get(data.get("type", "COLUMN")),
            ignore_case=data.get("ignoreCase", True),
            trusted_attribute_key=data.get("trustedAttributeKey"),
        )

    def find_relationship(self):
        raise NotImplementedError("find relationship not implemented yet")


@dataclass(eq=False)
class PDPPolicy(DomoEntity):
    """Represents a PDP (Personalized Data Permissions) policy.

    A PDP policy is a rule that applies to a dataset, defining how data should
    be filtered based on parameters and which users/groups have access.

    The policy uses the relationship system to manage user and group associations
    rather than storing direct lists, providing better tracking and management.

    Attributes:
        dataset_id: ID of the dataset this policy applies to
        name: Display name of the policy
        filter_group_id: Domo's internal ID for this policy
        parameters: list of filter parameters that define the data restrictions
        policy_status: Current status of the policy (active, inactive, etc.)
        is_enabled: Whether the policy is currently enforced
        priority: Priority order when multiple policies apply
        effective_date: When the policy becomes effective
        expiration_date: When the policy expires (if applicable)
        created_by_user_id: ID of the user who created this policy
        last_modified_by_user_id: ID of the user who last modified this policy
    """

    name: str | None = None
    dataset_id: str | None = None
    filter_group_id: str | None = None
    parameters: list[PdpParameter] = field(default_factory=list)
    policy_status: PDPPolicyStatus | None = PDPPolicyStatus.ACTIVE
    is_enabled: bool = True
    priority: int = 1
    effective_date: datetime | None = None
    expiration_date: datetime | None = None
    created_by_user_id: str | None = None
    last_modified_by_user_id: str | None = None

    @property
    def display_url(self) -> str:
        """Dataset overview page for the policy's dataset (unverified approximation; Domo has no per-policy page we confirmed)."""
        return f"https://{self.auth.domo_instance}.domo.com/datasources/{self.dataset_id}/details/overview"

    async def refresh(self, **kwargs):
        """Refresh this policy; a policy is addressed by dataset and policy ID, so pass the dataset ID."""
        return await super().refresh(dataset_id=self.dataset_id, **kwargs)

    @classmethod
    def from_dict(cls, auth: DomoAuth, obj: dict[str, Any]) -> "PDPPolicy":
        """Build a policy from a filter-group API object, bound to ``auth``."""
        return cls.from_api_dict(obj, auth=auth)

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        dataset_id: str,
        policy_id: str,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> "PDPPolicy":
        """Fetch one policy of a dataset (Domo has no single-policy route, so list and match)."""
        context = RouteContext.build_context(context=context, **context_kwargs)
        res = await pdp_routes_core.get_pdp_policies(
            auth=auth, dataset_id=dataset_id, context=context
        )
        for obj in res.response:
            if obj.get("filterGroupId") == policy_id:
                return cls.from_dict(auth=auth, obj=obj)
        raise PDP_GET_Error(
            dataset_id=dataset_id,
            res=res,
            message=f"PDP policy {policy_id} not found on dataset {dataset_id}",
        )

    @classmethod
    async def get_entity_by_id(
        cls, auth: DomoAuth, entity_id: str, *, dataset_id: str, **kwargs
    ):
        """A policy lives on a dataset, so ``dataset_id`` is required."""
        return await cls.get_by_id(
            auth=auth, dataset_id=dataset_id, policy_id=entity_id, **kwargs
        )

    def add_parameter(self, parameter: PdpParameter) -> None:
        """Add a filter parameter to this policy."""
        parameter.parent_id = self.id or self.filter_group_id
        self.parameters.append(parameter)

    def remove_parameter(self, parameter_id: str) -> None:
        """Remove a parameter from this policy."""
        self.parameters = [p for p in self.parameters if p.id != parameter_id]

    def is_active(self) -> bool:
        """Check if the policy is currently active and effective."""
        if not self.is_enabled or self.policy_status != PDPPolicyStatus.ACTIVE:
            return False

        now = datetime.now()

        if self.effective_date and self.effective_date > now:
            return False

        return not (self.expiration_date and self.expiration_date < now)

    @classmethod
    def from_api_dict(
        cls, data: dict[str, Any], auth: DomoAuth | None = None
    ) -> "PDPPolicy":
        """Create policy from API response data."""
        policy = cls(
            auth=auth,
            raw=data,
            id=data.get("filterGroupId"),
            filter_group_id=data.get("filterGroupId"),
            name=data.get("name"),
            dataset_id=data.get("dataSourceId"),
            is_enabled=data.get("enabled", True),
            priority=data.get("priority", 1),
        )

        # Add parameters
        for param_data in data.get("parameters", []):
            parameter = PdpParameter.from_api_dict(param_data)
            policy.add_parameter(parameter)

        return policy

    def to_api_dict(self) -> dict[str, Any]:
        """Convert policy to API format for Domo requests."""
        return {
            "filterGroupId": self.filter_group_id,
            "name": self.name,
            "dataSourceId": self.dataset_id,
            "parameters": [param.to_api_dict() for param in self.parameters],
            "userIds": [],
            "groupIds": [],
            "virtualUserIds": [],  # Legacy field, typically empty
            "enabled": self.is_enabled,
            "priority": self.priority,
        }


@dataclass
class DatasetPdpPolicies(DomoSubEntity):
    """Manager for all PDP policies associated with a dataset.

    This class provides high-level operations for managing the collection
    of PDP policies that apply to a specific dataset.

    Attributes:
        dataset_id: ID of the dataset these policies apply to
        policies: list of PDP policies for this dataset
        is_pdp_enabled: Whether PDP is enabled for this dataset
    """

    policies: list[PDPPolicy] = field(default_factory=list)
    is_pdp_enabled: bool = False

    @property
    def dataset_id(self) -> str:
        """ID of the parent dataset."""
        return self.parent_id

    async def get(
        self,
        auth: DomoAuth | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Fetch and hydrate PDP policies for this dataset.

        Returns the hydrated policy list by default, or raw route response when
        return_raw=True.
        """
        auth = auth or self.auth
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await pdp_routes_core.get_pdp_policies(
            auth=auth,
            dataset_id=self.dataset_id,
            context=context,
        )

        if return_raw:
            return res

        self.policies = []
        for policy_data in res.response:
            self.add_policy(PDPPolicy.from_api_dict(policy_data, auth=auth))

        return self.policies

    def add_policy(self, policy: PDPPolicy) -> None:
        """Add a policy to this dataset."""
        policy.dataset_id = self.dataset_id
        self.policies.append(policy)

    def remove_policy(self, policy_id: str) -> None:
        """Remove a policy from this dataset."""
        self.policies = [
            p
            for p in self.policies
            if p.id != policy_id and p.filter_group_id != policy_id
        ]

    def get_policy_by_id(self, policy_id: str) -> PDPPolicy | None:
        """Get a policy by its ID."""
        return next(
            (
                p
                for p in self.policies
                if p.id == policy_id or p.filter_group_id == policy_id
            ),
            None,
        )

    def get_policy_by_name(
        self, name: str, exact_match: bool = True
    ) -> PDPPolicy | None:
        """Get a policy by its name."""
        if exact_match:
            return next((p for p in self.policies if p.name == name), None)
        return next((p for p in self.policies if name.lower() in p.name.lower()), None)

    def get_active_policies(self) -> list[PDPPolicy]:
        """Get all currently active policies."""
        return [p for p in self.policies if p.is_active()]


__all__ = [
    "DatasetPdpPolicies",
    "PDPOperator",
    "PDPParameterType",
    "PDPPolicy",
    "PDPPolicyStatus",
    "PdpParameter",
]
