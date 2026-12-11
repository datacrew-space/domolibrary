"""Pydantic models for GET /api/data/v1/streams/{id} responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class StreamResponse(BaseModel):
    """Response model for GET /api/data/v1/streams/{id} responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    account: str | None = None
    account_template: str | None = Field(default=None, alias="accountTemplate")
    accounts: list = Field(default_factory=list)
    advanced_schedule_json: str | None = Field(
        default=None, alias="advancedScheduleJson"
    )
    configuration: list[dict] = Field(default_factory=list)
    connector_outputs: str | None = Field(default=None, alias="connectorOutputs")
    created_at: float | None = Field(default=None, alias="createdAt")
    created_by: int | None = Field(default=None, alias="createdBy")
    current_execution: str | None = Field(default=None, alias="currentExecution")
    current_execution_state: str | None = Field(
        default=None, alias="currentExecutionState"
    )
    data_provider: dict = Field(default_factory=dict, alias="dataProvider")
    data_source: dict = Field(default_factory=dict, alias="dataSource")
    id: int | None = None
    inactive_schedule_code: str | None = Field(
        default=None, alias="inactiveScheduleCode"
    )
    invalid_execution_id: str | None = Field(default=None, alias="invalidExecutionId")
    last_execution: str | None = Field(default=None, alias="lastExecution")
    last_successful_execution: str | None = Field(
        default=None, alias="lastSuccessfulExecution"
    )
    modified_at: float | None = Field(default=None, alias="modifiedAt")
    modified_by: int | None = Field(default=None, alias="modifiedBy")
    schedule_assertion: bool = Field(default=False, alias="scheduleAssertion")
    schedule_expression: str | None = Field(default=None, alias="scheduleExpression")
    schedule_retry_count: int | None = Field(default=None, alias="scheduleRetryCount")
    schedule_retry_expression: str | None = Field(
        default=None, alias="scheduleRetryExpression"
    )
    schedule_start_date: str | None = Field(default=None, alias="scheduleStartDate")
    schedule_state: str | None = Field(default=None, alias="scheduleState")
    schema_definition: str | None = Field(default=None, alias="schemaDefinition")
    transport: dict = Field(default_factory=dict)
    update_method: str | None = Field(default=None, alias="updateMethod")
    valid: bool = False


__all__ = ["StreamResponse"]
