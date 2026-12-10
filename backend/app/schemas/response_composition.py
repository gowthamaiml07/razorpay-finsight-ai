"""Persisted, server-composed Assistant presentation contract."""

import re

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.financial_answer import FinancialFact

Text = Annotated[str, Field(min_length=1, max_length=2400)]
Key = Annotated[str, Field(min_length=1, max_length=160)]
INLINE_REFERENCE = re.compile(r"\[\[(fact|cite):([a-zA-Z0-9:_-]{1,160})\]\]")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Block(StrictModel):
    id: Key
    evidence_refs: list[Key] = Field(default_factory=list, max_length=16)


class Prose(Block):
    type: Literal["paragraph", "insight", "recommendation", "warning", "limitation"]
    text: Text


class Heading(Block):
    type: Literal["heading"]
    text: Text
    level: Literal[2, 3] = 2


class ListBlock(Block):
    type: Literal["bullet_list", "numbered_list", "follow_up_questions"]
    items: list[Text] = Field(min_length=1, max_length=12)


class Metric(Block):
    type: Literal["metric_card", "metric_grid"]
    fact_ids: list[Key] = Field(min_length=1, max_length=8)


class TextCell(StrictModel):
    kind: Literal["text", "status"]
    value: Annotated[str, Field(max_length=240)]


class DateCell(StrictModel):
    kind: Literal["date"]
    value: date


class FactCell(StrictModel):
    kind: Literal["currency"]
    fact_id: Key


class PercentageCell(StrictModel):
    kind: Literal["percentage"]
    change_fact_id: Key
    baseline_fact_id: Key
    basis_points: int = Field(strict=True)


class LinkCell(StrictModel):
    kind: Literal["record"]
    evidence_id: Key


Cell = Annotated[
    TextCell | DateCell | FactCell | PercentageCell | LinkCell,
    Field(discriminator="kind"),
]


class Table(Block):
    type: Literal["comparison_table", "data_table"]
    title: Text
    columns: list[Key] = Field(min_length=1, max_length=8)
    rows: list[list[Cell]] = Field(min_length=1, max_length=30)

    @model_validator(mode="after")
    def rectangular(self):
        if any(len(row) != len(self.columns) for row in self.rows):
            raise ValueError("Table rows must match the column count")
        return self


class Calculation(Block):
    type: Literal["calculation", "financial_breakdown"]
    title: Text
    trace_id: Key
    fact_ids: list[Key] = Field(min_length=1, max_length=24)
    formula: Text
    rounding: Text = "Calculations use integer paise."


class Evidence(Block):
    type: Literal["evidence", "citation"]
    evidence_refs: list[Key] = Field(min_length=1, max_length=16)


class Divider(Block):
    type: Literal["divider"]


class Chart(Block):
    type: Literal["line_chart", "bar_chart", "donut_chart", "waterfall_chart"]
    dataset_id: Key
    title: Text
    summary: Text
    x_field: Literal["label"]
    y_fields: list[Key] = Field(min_length=1, max_length=4)


class Dataset(StrictModel):
    id: Key
    labels: list[Key] = Field(min_length=1, max_length=30)
    series: dict[Key, list[Key]] = Field(min_length=1, max_length=4)


ResponseBlock = Annotated[
    Prose | Heading | ListBlock | Metric | Table | Calculation | Evidence | Divider | Chart,
    Field(discriminator="type"),
]


def percentage_basis_points(change: int, baseline: int) -> int:
    if baseline == 0:
        raise ValueError("Percentage change requires a nonzero baseline")
    numerator = change * 10_000
    denominator = abs(baseline)
    rounded = (abs(numerator) * 2 + denominator) // (denominator * 2)
    return -rounded if numerator < 0 else rounded


class ResponseEnvelope(StrictModel):
    schema_version: Literal["1"] = "1"
    message_id: Key
    conversation_id: Key
    response_status: Key
    response_mode: Literal["auto", "concise", "detailed", "deep_analysis"]
    resolved_intent: Key
    generated_at: datetime
    data_as_of: datetime | None = None
    blocks: list[ResponseBlock] = Field(min_length=1, max_length=20)
    facts: list[FinancialFact] = Field(default_factory=list, max_length=160)
    datasets: list[Dataset] = Field(default_factory=list, max_length=3)
    evidence_references: list[Key] = Field(default_factory=list, max_length=32)
    validation_summary: Key
    generation_origin: Key

    @model_validator(mode="after")
    def check_references(self):
        facts = {fact.fact_id: fact for fact in self.facts}
        evidence = set(self.evidence_references)
        datasets = {dataset.id: dataset for dataset in self.datasets}
        if len(facts) != len(self.facts) or len(datasets) != len(self.datasets):
            raise ValueError("Duplicate fact or dataset identifier")
        if len({block.id for block in self.blocks}) != len(self.blocks):
            raise ValueError("Duplicate block identifier")
        for fact in self.facts:
            if fact.evidence_id not in evidence or fact.start > fact.end:
                raise ValueError("Fact evidence or period is invalid")
            if bool(fact.comparison_start) != bool(fact.comparison_end) or (
                fact.comparison_start and fact.comparison_end and fact.comparison_start > fact.comparison_end
            ):
                raise ValueError("Comparison period is invalid")
        for dataset in self.datasets:
            for values in dataset.series.values():
                if len(values) != len(dataset.labels) or not set(values) <= facts.keys():
                    raise ValueError("Dataset rows must reference authorized facts")
        for block in self.blocks:
            if not set(block.evidence_refs) <= evidence:
                raise ValueError("Unknown block evidence")
            inline_text = [block.text] if isinstance(block, (Prose, Heading)) else block.items if isinstance(block, ListBlock) else []
            for line in inline_text:
                for kind, reference in INLINE_REFERENCE.findall(line):
                    if reference not in (facts if kind == "fact" else evidence):
                        raise ValueError("Unknown inline reference")
            if isinstance(block, (Metric, Calculation)) and not set(block.fact_ids) <= facts.keys():
                raise ValueError("Unknown financial fact")
            if isinstance(block, Calculation) and any(facts[key].calculation_ref != block.trace_id for key in block.fact_ids):
                raise ValueError("Calculation trace does not match its facts")
            if isinstance(block, ListBlock) and block.type == "follow_up_questions" and len(block.items) > 3:
                raise ValueError("Too many follow-up questions")
            if isinstance(block, Chart):
                dataset = datasets.get(block.dataset_id)
                if dataset is None or not set(block.y_fields) <= dataset.series.keys():
                    raise ValueError("Unknown chart dataset or field")
                if block.type == "donut_chart" and (
                    len(block.y_fields) != 1 or any(facts[key].amount_paise < 0 for key in dataset.series[block.y_fields[0]])
                ):
                    raise ValueError("Donut charts require one nonnegative series")
            if isinstance(block, Table):
                for cell in (cell for row in block.rows for cell in row):
                    if isinstance(cell, FactCell) and cell.fact_id not in facts:
                        raise ValueError("Unknown table fact")
                    if isinstance(cell, LinkCell) and cell.evidence_id not in evidence:
                        raise ValueError("Unknown record evidence")
                    if isinstance(cell, PercentageCell):
                        change = facts.get(cell.change_fact_id)
                        baseline = facts.get(cell.baseline_fact_id)
                        if not change or not baseline or cell.basis_points != percentage_basis_points(change.amount_paise, baseline.amount_paise):
                            raise ValueError("Percentage does not match authorized facts")
        return self
