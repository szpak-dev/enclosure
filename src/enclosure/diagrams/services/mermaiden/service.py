from collections.abc import Mapping
from dataclasses import dataclass, field
from importlib.metadata import version

from mermaiden import (
    Application,
    DiagramSnapshotContractIdentity,
    MermaidRenderFailure,
    SnapshotUpgradeError,
    SnapshotUpgradeResult,
)
from mermaiden.diagrams import domain
from pydantic import JsonValue
from wireup import injectable

from ...errors import DiagramRenderValidationError, DiagramsError
from .model import DiagramCommand, DiagramState


@injectable
@dataclass(frozen=True)
class MermaidenService:
    _application: Application = field(default_factory=Application.create, init=False, repr=False)

    def find_kinds(self) -> tuple[dict[str, str], ...]:
        return tuple({"id": item.id, "name": item.name} for item in self._application.available_diagrams())

    def describe_kind(self, kind: str) -> dict[str, object]:
        try:
            return self._application.diagram_description(kind).model_dump(mode="json")
        except KeyError as error:
            raise DiagramsError(str(error)) from error

    def get_command_schema(self, kind: str, operation: str) -> dict[str, object]:
        try:
            return self._application.command_payload(kind, operation).schema()
        except KeyError as error:
            raise DiagramsError(str(error)) from error

    def create(self, kind: str) -> domain.DiagramModel:
        try:
            return self._application.create_diagram(kind)
        except KeyError as error:
            raise DiagramsError(str(error)) from error

    def restore(self, snapshot: Mapping[str, JsonValue]) -> domain.DiagramModel:
        try:
            return self._application.restore(snapshot)
        except RuntimeError as error:
            raise DiagramsError(str(error)) from error

    def upgrade_snapshot(self, snapshot: Mapping[str, JsonValue], *, allow_loss: bool) -> SnapshotUpgradeResult:
        try:
            return self._application.upgrade_snapshot(snapshot, allow_loss=allow_loss)
        except SnapshotUpgradeError as error:
            raise DiagramsError(str(error)) from error

    def apply(
        self,
        diagram: domain.DiagramModel,
        command: DiagramCommand,
    ) -> None:
        try:
            self._application.execute(diagram, command.operation, command.arguments)
        except RuntimeError as error:
            raise DiagramsError(str(error)) from error

    def apply_batch(
        self,
        diagram: domain.DiagramModel,
        commands: tuple[DiagramCommand, ...],
    ) -> None:
        payload = tuple({"operation": command.operation, "arguments": command.arguments} for command in commands)
        try:
            self._application.apply_batch(diagram, payload)
        except (RuntimeError, ValueError) as error:
            raise DiagramsError(str(error)) from error

    def capture(self, diagram: domain.DiagramModel) -> DiagramState:
        snapshot = self._application.snapshot(diagram).to_dict()
        if snapshot["draft"] is True:
            return DiagramState(snapshot=snapshot, source="")
        return DiagramState(snapshot=snapshot, source=self.render_source(diagram))

    def render_source(self, diagram: domain.DiagramModel) -> str:
        self.validate_render(diagram)
        return self._application.render(diagram)

    def validate_render(self, diagram: domain.DiagramModel) -> None:
        report = self._application.validate_render(diagram)
        if report.success:
            return
        if len(report.diagnostics) != 1:
            raise DiagramsError("Mermaiden returned an unsuccessful render report without one diagnostic.")
        diagnostic = report.diagnostics[0]
        raise DiagramRenderValidationError(diagnostic.code.value, diagnostic.message, diagnostic.details)

    def renderer_identity(self) -> str:
        return (
            f"mermaiden:{version('mermaiden')}:mermaid:{self._application.mermaid_version}"
            f":cli:{self._application.mermaid_cli_version}"
        )

    def render_png(self, diagram: domain.DiagramModel) -> bytes:
        try:
            return self._application.render_png(diagram, scale=2, background="white")
        except MermaidRenderFailure as error:
            raise DiagramRenderValidationError(error.code.value, error.message, error.details) from error

    def snapshot_contract_identity(self, kind: str) -> DiagramSnapshotContractIdentity:
        return self._application.snapshot_contract_identity(kind)
