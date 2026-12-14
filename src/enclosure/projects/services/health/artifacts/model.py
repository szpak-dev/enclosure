from pydantic import BaseModel, ConfigDict

from .....shared.contracts.evidence import SourceEvidenceRecord
from .....shared.contracts.health import ProjectHealthReport
from .....shared.contracts.health_storage import HealthSourceRevision
from .....shared.contracts.identity import ConformanceRuntimeRevision
from ...contracts.model import ConfiguredOperatingContractBinding
from ...registry.model import ArchitectureConfiguration, Project
from ...reports.model import ArchitectureSource
from ...workspaces.model import WorkspaceBinding
from ..model import GuidanceGraph


class HealthEvaluationInputs(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    project: Project
    workspace: WorkspaceBinding
    configuration: ArchitectureConfiguration
    binding: ConfiguredOperatingContractBinding
    guidance: GuidanceGraph
    runtime_version: str
    producer_version: str
    conformance_runtime: ConformanceRuntimeRevision

    def source(self) -> ArchitectureSource:
        return ArchitectureSource(
            project_id=self.project.id,
            workspace_id=self.workspace.id,
            architecture_root=self.workspace.architecture_root,
            report_language=self.project.language_id,
            boundaries_yaml=self.configuration.boundaries_yaml,
            shape_yaml=self.configuration.shape_yaml,
        )


class HealthArtifactInputs(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    evaluation: HealthEvaluationInputs
    source_revision: HealthSourceRevision


class HealthArtifact(HealthArtifactInputs):
    report: ProjectHealthReport
    evidence: tuple[SourceEvidenceRecord, ...]


class StoredHealthArtifact(HealthArtifactInputs):
    id: int
    revision: str


class StoredHealthPage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    revision: str
    offset: int
    limit: int
    total: int
    items: tuple[str, ...]
    has_more: bool
    next_offset: int
