from dataclasses import dataclass

from wireup import injectable

from ......shared.contracts.correspondence import RuleRevision, SourceRepresentationKind
from ......shared.contracts.universal import ModelIdentity
from .....errors import ProjectsError
from ..rules.model import (
    ProjectionSupport,
    RealizationSupport,
    SupportedProjection,
    SupportedRealization,
    UnsupportedRealizationRule,
)
from ..rules.projection.rule import ProjectionRule
from ..rules.realization.no_result import NoResultRealizationRule
from ..rules.realization.structural import StructuralRealizationRule
from .model import CorrespondenceRule, CorrespondenceRuleDefinition
from .revision import CorrespondenceRevisionService


@injectable
@dataclass(frozen=True)
class CorrespondenceRuleFactory:
    revisions: CorrespondenceRevisionService

    def type_rule(
        self, definition: CorrespondenceRuleDefinition, projection: ProjectionRule, target: ModelIdentity
    ) -> CorrespondenceRule:
        revision = self.revisions.rule(definition)
        source = definition.source.root
        realization = (
            RealizationSupport(UnsupportedRealizationRule(source.reason))
            if source.kind == SourceRepresentationKind.UNSUPPORTEDSOURCEREPRESENTATION
            else RealizationSupport(
                SupportedRealization(StructuralRealizationRule(definition.source, target, revision))
            )
        )
        return self.assemble(definition, revision, projection, realization)

    def structural_rule(
        self, definition: CorrespondenceRuleDefinition, projection: ProjectionRule
    ) -> CorrespondenceRule:
        source = definition.source.root
        revision = self.revisions.rule(definition)
        if source.kind == SourceRepresentationKind.UNSUPPORTEDSOURCEREPRESENTATION:
            realization = RealizationSupport(UnsupportedRealizationRule(source.reason))
        elif source.kind == SourceRepresentationKind.NORESULTSOURCEREPRESENTATION:
            realization = RealizationSupport(SupportedRealization(NoResultRealizationRule(source, revision)))
        else:
            raise ProjectsError("Structural realization requires an explicit no-result representation.")
        return self.assemble(definition, revision, projection, realization)

    def projection_rule(
        self, definition: CorrespondenceRuleDefinition, projection: ProjectionRule
    ) -> CorrespondenceRule:
        source = definition.source.root
        if source.kind != SourceRepresentationKind.UNSUPPORTEDSOURCEREPRESENTATION:
            raise ProjectsError("Projection-only rules require an explicit unsupported realization.")
        return self.assemble(
            definition,
            self.revisions.rule(definition),
            projection,
            RealizationSupport(UnsupportedRealizationRule(source.reason)),
        )

    def assemble(
        self,
        definition: CorrespondenceRuleDefinition,
        revision: RuleRevision,
        projection: ProjectionRule,
        realization: RealizationSupport,
    ) -> CorrespondenceRule:
        return CorrespondenceRule(
            revision=revision,
            capabilities=definition.capabilities,
            projection=ProjectionSupport(SupportedProjection(projection)),
            realization=realization,
            projection_fidelity=definition.projection_fidelity,
            realization_fidelity=definition.realization_fidelity,
            round_trip=definition.round_trip,
        )
