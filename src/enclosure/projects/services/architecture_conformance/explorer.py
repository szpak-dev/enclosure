from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.assertions import ArchitectureAssertionKind
from ....shared.contracts.comparison import ArchitectureComparison, ArchitectureFindingKind, AssertionStatus
from ....shared.contracts.evidence import ObservationScopeKind
from ....shared.contracts.explorer import (
    ExplorerAssertion,
    ExplorerFinding,
    ExplorerTypeName,
    ProjectConformanceOutline,
    WorkspaceConformanceResult,
)
from ....shared.contracts.operating import OperatingContractBindingState
from ..architecture_manifests.service import ArchitectureManifestService
from ..contracts.service import OperatingContractsService


@injectable
@dataclass(frozen=True)
class ConformanceExplorer:
    contracts: OperatingContractsService
    manifests: ArchitectureManifestService

    def outline(self, project_id: str) -> ProjectConformanceOutline:
        binding = self.contracts.get_binding(project_id)
        manifest = (
            self.manifests.accepted(binding) if binding.state == OperatingContractBindingState.CONFIGURED else None
        )
        if manifest is None:
            return ProjectConformanceOutline(manifest_digest=None, assertions=(), types=())
        assertions = []
        for unit in manifest.units:
            coordinates = unit.coordinates()
            languages = {scope.key: scope.language for scope in unit.correspondence.scopes}
            for document in unit.assertions:
                if document.root.kind == ArchitectureAssertionKind.COVERAGE:
                    continue
                coordinate = coordinates[document.root.reference()]
                scope = coordinate.scope.root
                assertions.append(
                    ExplorerAssertion(
                        assertion=document,
                        coordinate=coordinate,
                        language=languages[scope.scope_key]
                        if scope.kind == ObservationScopeKind.LANGUAGEOBSERVATIONSCOPE
                        else None,
                    )
                )
        return ProjectConformanceOutline(
            manifest_digest=manifest.digest,
            assertions=tuple(assertions),
            types=tuple(
                ExplorerTypeName(identity=item.identity, name=item.name)
                for item in manifest.units[0].authoring.model.types
            ),
        )

    def result(self, comparison: ArchitectureComparison) -> WorkspaceConformanceResult:
        return WorkspaceConformanceResult(
            manifest_digest=comparison.inputs.manifest_digest,
            notices=tuple(
                ExplorerFinding(
                    assertion_reference=item.assertion_reference,
                    coordinate=item.coordinate,
                    kind=item.kind,
                    reason=item.reason if item.kind == ArchitectureFindingKind.UNVERIFIED else None,
                    detail=item.detail if item.kind == ArchitectureFindingKind.UNVERIFIED else None,
                    differences=tuple(difference.root for difference in item.differences)
                    if item.kind == ArchitectureFindingKind.MISMATCHED
                    else (),
                )
                for item in (document.root for document in comparison.findings)
            ),
            verified=tuple(
                dict.fromkeys(
                    receipt.assertion_reference
                    for receipt in comparison.receipts
                    if receipt.status == AssertionStatus.VERIFIED
                )
            ),
            omissions=comparison.scope.omitted_assertions,
        )
