"""Pydantic models for GET /api/data/v3/datasources/{id}/dataflows responses.

Based on actual API responses from a test instance (2026-05-10).
"""

from pydantic import BaseModel, ConfigDict, Field


class DataflowResponse(BaseModel):
    """Response model for GET /api/data/v3/datasources/{id}/dataflows responses."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    abandoned: bool = False
    container: bool = False
    created: int | None = None
    dap_data_flow_id: str | None = Field(default=None, alias="dapDataFlowId")
    database_type: str | None = Field(default=None, alias="databaseType")
    deleted: bool = False
    draft: bool = False
    editable: bool = False
    enabled: bool = False
    engine_properties: dict = Field(default_factory=dict, alias="engineProperties")
    execution_count: int | None = Field(default=None, alias="executionCount")
    execution_success_count: int | None = Field(
        default=None, alias="executionSuccessCount"
    )
    hydration_state: str | None = Field(default=None, alias="hydrationState")
    id: int | None = None
    inputs: list[dict] = Field(default_factory=list)
    last_execution: dict = Field(default_factory=dict, alias="lastExecution")
    magic: bool = False
    modified: int | None = None
    name: str | None = None
    never_abandon: bool = Field(default=False, alias="neverAbandon")
    num_inputs: int | None = Field(default=None, alias="numInputs")
    num_outputs: int | None = Field(default=None, alias="numOutputs")
    outputs: list[dict] = Field(default_factory=list)
    password_protected: bool = Field(default=False, alias="passwordProtected")
    paused: bool = False
    responsible_user_id: int | None = Field(default=None, alias="responsibleUserId")
    restricted: bool = False
    run_state: str | None = Field(default=None, alias="runState")
    subset_processing: bool = Field(default=False, alias="subsetProcessing")
    triggered_by_input: bool = Field(default=False, alias="triggeredByInput")
    use_legacy_trigger_behavior: bool = Field(
        default=False, alias="useLegacyTriggerBehavior"
    )


__all__ = ["DataflowResponse"]
