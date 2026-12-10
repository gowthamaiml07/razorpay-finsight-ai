from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

from app.schemas.settings import SYNTHETIC_NOTICE


class ORMModel(BaseModel):
    model_config = {"from_attributes": True}


class ScenarioDefinitionOut(BaseModel):
    id: str
    name: str
    description: str
    category: str
    default_max_operations: int
    default_speed: Literal[1, 2, 5]
    config_patch: dict[str, Any]
    supported_effects: list[str]
    expected_behavior: str
    estimated_operations: int
    limitations: list[str]
    confirmation_required: bool
    anomaly_required: bool
    synthetic_data_notice: str = SYNTHETIC_NOTICE


class ScenarioDefinitionsOut(BaseModel):
    items: list[ScenarioDefinitionOut]
    total: int
    synthetic_data_notice: str = SYNTHETIC_NOTICE


class ScenarioExecutionOut(ORMModel):
    id: str
    scenario_type: str
    status: Literal["pending", "running", "completed", "failed", "cancelled"]
    requested_by: str
    requested_operations: int
    speed: int
    started_at: datetime | None
    ended_at: datetime | None
    configuration_snapshot: dict[str, Any]
    previous_configuration_snapshot: dict[str, Any]
    result: dict[str, Any]
    failure_message: str | None
    generated_record_refs: list[dict[str, Any]]
    simulation_run_id: str | None
    confirmation_accepted: bool
    created_at: datetime
    updated_at: datetime
    synthetic_data_notice: str = SYNTHETIC_NOTICE


class ScenarioQueuedOut(BaseModel):
    id: str
    scenario_type: str
    status: Literal["pending", "running", "completed", "failed", "cancelled"]
    speed: int
    requested_operations: int
    expected_version: int
    config_version: int
    synthetic_data_notice: str = SYNTHETIC_NOTICE


class ScenarioExecutionsOut(BaseModel):
    items: list[ScenarioExecutionOut]
    total: int
    page: int
    page_size: int
    total_pages: int
    synthetic_data_notice: str = SYNTHETIC_NOTICE
