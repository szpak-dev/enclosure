from pydantic import BaseModel, ConfigDict

from ..adapters.model import WorkspaceGuidance
from ..receipts.model import ContextReceipt, WorkspaceReadiness


class WorkspaceContext(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    project_id: str
    root: str
    readiness: WorkspaceReadiness
    guidance: tuple[WorkspaceGuidance, ...]
    receipt: ContextReceipt
