"""Trusted facts and the model-facing answer contract for financial turns."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


CONTRACT_VERSION = "assistant-financial-facts-v1"


class FinancialFact(BaseModel):
    fact_id: str
    metric: str
    amount_paise: int
    currency: Literal["INR"] = "INR"
    start: date
    end: date
    comparison_start: date | None = None
    comparison_end: date | None = None
    evidence_id: str
    calculation_ref: str
    source_record_refs: list[str] = Field(default_factory=list)
    data_cutoff: datetime


class FinancialDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_ids: list[str] = Field(min_length=1, max_length=12)
    explanation: str = Field(max_length=320)
