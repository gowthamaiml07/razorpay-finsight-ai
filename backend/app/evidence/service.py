from pydantic import BaseModel


class EvidenceState(BaseModel):
    verification: str = "not_evaluated"
    citations_required: bool = True
    deterministic_calculations_separate: bool = True


def get_evidence_state() -> EvidenceState:
    return EvidenceState()
