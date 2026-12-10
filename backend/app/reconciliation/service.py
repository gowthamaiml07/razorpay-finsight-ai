from pydantic import BaseModel


class ReconciliationState(BaseModel):
    status: str = "not_implemented"
    phase: str = "02"
    source_of_truth: str = "postgresql"
    amounts: str = "integer_paise"


def get_reconciliation_state() -> ReconciliationState:
    return ReconciliationState()
