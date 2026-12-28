from dataclasses import dataclass

from wireup import injectable

from ......shared.contracts.correspondence import LanguageScope, UnverifiedReason
from ......shared.contracts.evidence import (
    CorrespondenceProvenance,
    DeclarationCoordinate,
    EvidenceReference,
    FactFacet,
    LanguageObservationScope,
    MemberCoordinate,
    ObservationIdentity,
    ObservationScope,
    ProjectionResult,
    SourceEvidence,
    StructuralCoordinate,
    UnresolvedFact,
)
from ......shared.contracts.manifest import ArchitectureContractManifestUnit
from .....errors import UnsupportedCorrespondenceProfile
from ..catalogue.model import CorrespondenceContext
from ..catalogue.service import CorrespondenceCatalogue
from .evaluation import RuleProjectionEvaluator


@injectable
@dataclass(frozen=True)
class ArchitectureProjectionService:
    catalogue: CorrespondenceCatalogue
    rules: RuleProjectionEvaluator

    def project(self, unit: ArchitectureContractManifestUnit, evidence: SourceEvidence) -> ProjectionResult:
        results = tuple(self.scope(unit, scope, evidence) for scope in unit.correspondence.scopes)
        return ProjectionResult(
            inputs=evidence.inputs,
            established=tuple(item for result in results for item in result.established),
            unresolved=tuple(item for result in results for item in result.unresolved),
            inventories=tuple(item for result in results for item in result.inventories),
        )

    def scope(
        self, unit: ArchitectureContractManifestUnit, scope: LanguageScope, evidence: SourceEvidence
    ) -> ProjectionResult:
        try:
            profile = self.catalogue.get(scope.profile)
        except UnsupportedCorrespondenceProfile:
            return self.unavailable(scope, evidence, UnverifiedReason.UNSUPPORTED_PROFILE)
        if not profile.applicable(scope):
            return self.unavailable(scope, evidence, UnverifiedReason.UNKNOWN_LANGUAGE_VERSION)
        return self.rules.evaluate(
            CorrespondenceContext(
                configuration_digest=unit.correspondence.digest,
                scope=scope,
                profile=profile,
                model=unit.authoring.model,
                nominal_bindings=unit.correspondence.nominal_bindings,
                capture=evidence.capture(scope.scan()),
                inputs=evidence.inputs,
            )
        )

    def unavailable(
        self, scope: LanguageScope, evidence: SourceEvidence, reason: UnverifiedReason
    ) -> ProjectionResult:
        index = evidence.capture(scope.scan()).index
        unresolved: list[UnresolvedFact] = []
        for declaration in index.declarations:
            identity = declaration.declaration_id
            coordinate = StructuralCoordinate(
                scope=ObservationScope(LanguageObservationScope(scope_key=scope.key)),
                path=scope.root.join(index.path(identity)),
                owners=index.owners(identity),
                member=MemberCoordinate(DeclarationCoordinate()),
                facet=FactFacet.DECLARATION_NAME,
            )
            reference = EvidenceReference(
                capture_digest=evidence.revisions[scope.key].digest,
                coordinate=coordinate,
                observation=ObservationIdentity(identity),
            )
            unresolved.append(
                UnresolvedFact(
                    coordinate=coordinate,
                    reason=reason,
                    detail="The pinned correspondence profile cannot evaluate this scope.",
                    provenance=CorrespondenceProvenance(
                        inputs=evidence.inputs,
                        profiles=(scope.profile,),
                        rules=(),
                        nominal_binding_ids=(),
                        source_evidence=(reference,),
                    ),
                )
            )
        return ProjectionResult(inputs=evidence.inputs, established=(), unresolved=tuple(unresolved), inventories=())
