from pydantic import BaseModel


class RagStatus(BaseModel):
    pipeline: str = "not_implemented"
    phase: str = "02"
    evidence_required: bool = True


def get_rag_status() -> RagStatus:
    return RagStatus()
