from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, RootModel

from ......diagrams.contracts.structure.model import TypeReference, UniversalContractModel
from ......diagrams.contracts.structure.requirements import ResultRequirementKind, TypeRequirementKind
from ....architecture_manifests.assertions.model import (
    ArchitectureAssertionDocument,
    ArchitectureAssertionKind,
    ArchitectureAssertionReference,
)
from ...evidence.model import DeclarationCoordinate, FactFacet, MemberCoordinate, ParameterCoordinate
from ..model import ProfileRevision, RuleRevision, SourceRepresentation, UnverifiedReason


class RealizationRequirementReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    assertion: ArchitectureAssertionReference = Field(description="Exact independent diagram assertion being realized.")
    facet: FactFacet = Field(description="Requested fact within this assertion.")
    member: MemberCoordinate = Field(description="Declaration or ordered parameter addressed by the requirement.")


class TypeRealizationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    requirement: RealizationRequirementReference = Field(description="Exact asserted facet to realize.")
    reference: TypeReference = Field(description="Universal type required at this facet.")


class UniversalRequirements(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    model: UniversalContractModel = Field(description="Exact model defining the requested universal identities.")
    assertions: tuple[ArchitectureAssertionDocument, ...] = Field(
        description="Requested structural requirements to realize."
    )
    digest: str = Field(min_length=1, description="Canonical digest of the complete planning request.")

    def type_requests(self) -> tuple[TypeRealizationRequest, ...]:
        requests: list[TypeRealizationRequest] = []
        for document in self.assertions:
            assertion = document.root
            if assertion.kind == ArchitectureAssertionKind.PROPERTY:
                if assertion.type.root.kind == TypeRequirementKind.ASSERTED:
                    requests.append(
                        TypeRealizationRequest(
                            requirement=RealizationRequirementReference(
                                assertion=assertion.reference(),
                                facet=FactFacet.PROPERTY_TYPE,
                                member=MemberCoordinate(DeclarationCoordinate()),
                            ),
                            reference=assertion.type.root.reference,
                        )
                    )
            elif assertion.kind == ArchitectureAssertionKind.METHOD:
                for parameter in assertion.operation.parameters:
                    if parameter.type.root.kind == TypeRequirementKind.ASSERTED:
                        requests.append(
                            TypeRealizationRequest(
                                requirement=RealizationRequirementReference(
                                    assertion=assertion.reference(),
                                    facet=FactFacet.PARAMETER_TYPE,
                                    member=MemberCoordinate(
                                        ParameterCoordinate(
                                            operation=assertion.operation.name,
                                            position=parameter.position,
                                        )
                                    ),
                                ),
                                reference=parameter.type.root.reference,
                            )
                        )
                if assertion.operation.result.root.kind == ResultRequirementKind.VALUE:
                    requests.append(
                        TypeRealizationRequest(
                            requirement=RealizationRequirementReference(
                                assertion=assertion.reference(),
                                facet=FactFacet.RESULT_TYPE,
                                member=MemberCoordinate(DeclarationCoordinate()),
                            ),
                            reference=assertion.operation.result.root.type,
                        )
                    )
        return tuple(requests)


class RealizationProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    configuration_digest: str = Field(description="Pinned correspondence configuration digest.")
    model_revision: str = Field(description="Universal model revision used for planning.")
    profiles: tuple[ProfileRevision, ...] = Field(description="Exact profiles applied during planning.")
    rules: tuple[RuleRevision, ...] = Field(description="Exact rules establishing the proposed representations.")
    nominal_binding_ids: tuple[str, ...] = Field(description="Explicit nominal correspondences used by the plan.")

    def include(self, rules: tuple[RuleRevision, ...], bindings: tuple[str, ...]) -> Self:
        return RealizationProvenance(
            configuration_digest=self.configuration_digest,
            model_revision=self.model_revision,
            profiles=self.profiles,
            rules=tuple(sorted({*self.rules, *rules}, key=lambda rule: rule.model_dump_json())),
            nominal_binding_ids=tuple(sorted({*self.nominal_binding_ids, *bindings})),
        )


class RealizationCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    requirement: RealizationRequirementReference = Field(
        description="Exact assertion, facet and member served by this representation."
    )
    rule: RuleRevision = Field(description="Exact rule producing this representation.")
    representation: SourceRepresentation = Field(
        description="Complete source representation without unbound arguments."
    )
    preserved: tuple[FactFacet, ...] = Field(description="Asserted facets preserved by this representation.")
    unresolved: tuple[UnverifiedReason, ...] = Field(
        description="Reasons the candidate cannot preserve requested facts."
    )


class RealizationChoice(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    requirement: RealizationRequirementReference = Field(
        description="Exact assertion, facet and member served by this representation."
    )
    candidates: tuple[RealizationCandidate, ...] = Field(
        description="All admissible alternatives with their provenance."
    )


class RealizationKind(StrEnum):
    ADMISSIBLE = "admissible"
    CHOICE = "choice"
    UNSUPPORTED = "unsupported"


class AdmissibleRealizations(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[RealizationKind.ADMISSIBLE] = Field(
        default=RealizationKind.ADMISSIBLE, description="One complete candidate per requested facet."
    )
    requirements_digest: str = Field(description="Exact request digest served by this plan.")
    provenance: RealizationProvenance = Field(description="Pinned model and correspondence inputs used in the plan.")
    candidates: tuple[RealizationCandidate, ...] = Field(
        description="Unique complete candidates for all requested facets."
    )


class RequiredRealizationChoice(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[RealizationKind.CHOICE] = Field(
        default=RealizationKind.CHOICE, description="Explicit caller choice is required."
    )
    requirements_digest: str = Field(description="Exact request digest served by this plan.")
    provenance: RealizationProvenance = Field(description="Pinned model and correspondence inputs used in the plan.")
    choices: tuple[RealizationChoice, ...] = Field(description="All alternatives grouped by assertion and facet.")


class UnsupportedRealization(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[RealizationKind.UNSUPPORTED] = Field(
        default=RealizationKind.UNSUPPORTED, description="At least one requested fact cannot be represented."
    )
    requirements_digest: str = Field(description="Exact request digest served by this plan.")
    provenance: RealizationProvenance = Field(description="Pinned inputs identifying the unsupported request.")
    reasons: tuple[UnverifiedReason, ...] = Field(
        min_length=1, description="Explicit reasons preventing a complete plan."
    )


class RealizationResult(
    RootModel[
        Annotated[
            AdmissibleRealizations | RequiredRealizationChoice | UnsupportedRealization, Field(discriminator="kind")
        ]
    ]
):
    model_config = ConfigDict(frozen=True)

    def with_provenance(self, provenance: RealizationProvenance) -> Self:
        value = self.root
        if value.kind == RealizationKind.ADMISSIBLE:
            return RealizationResult(
                AdmissibleRealizations(
                    requirements_digest=value.requirements_digest, provenance=provenance, candidates=value.candidates
                )
            )
        if value.kind == RealizationKind.CHOICE:
            return RealizationResult(
                RequiredRealizationChoice(
                    requirements_digest=value.requirements_digest, provenance=provenance, choices=value.choices
                )
            )
        return RealizationResult(
            UnsupportedRealization(
                requirements_digest=value.requirements_digest, provenance=provenance, reasons=value.reasons
            )
        )

    def merge(
        self,
        results: tuple[Self, ...],
    ) -> Self:
        digest = self.root.requirements_digest
        results = (self, *results)
        provenances = tuple(result.root.provenance for result in results)
        provenance = RealizationProvenance(
            configuration_digest=self.root.provenance.configuration_digest,
            model_revision=self.root.provenance.model_revision,
            profiles=tuple(
                sorted({p for item in provenances for p in item.profiles}, key=lambda p: p.model_dump_json())
            ),
            rules=tuple(sorted({r for item in provenances for r in item.rules}, key=lambda r: r.model_dump_json())),
            nominal_binding_ids=tuple(sorted({id for item in provenances for id in item.nominal_binding_ids})),
        )
        reasons: set[UnverifiedReason] = set()
        groups: dict[RealizationRequirementReference, list[RealizationCandidate]] = {}
        for result in results:
            value = result.root
            if value.kind == RealizationKind.UNSUPPORTED:
                reasons.update(value.reasons)
                continue
            candidates = (
                value.candidates
                if value.kind == RealizationKind.ADMISSIBLE
                else tuple(candidate for choice in value.choices for candidate in choice.candidates)
            )
            for candidate in candidates:
                groups.setdefault(candidate.requirement, []).append(candidate)
        if reasons:
            return self.model_validate(
                UnsupportedRealization(
                    requirements_digest=digest,
                    provenance=provenance,
                    reasons=tuple(sorted(reasons)),
                )
            )
        choices = tuple(
            RealizationChoice(
                requirement=requirement,
                candidates=tuple(sorted(set(candidates), key=lambda candidate: candidate.model_dump_json())),
            )
            for requirement, candidates in sorted(groups.items(), key=lambda item: item[0].model_dump_json())
        )
        provenance = provenance.include(
            tuple(candidate.rule for choice in choices for candidate in choice.candidates),
            (),
        )
        if any(len(choice.candidates) > 1 for choice in choices):
            return self.model_validate(
                RequiredRealizationChoice(
                    requirements_digest=digest,
                    provenance=provenance,
                    choices=choices,
                )
            )
        return self.model_validate(
            AdmissibleRealizations(
                requirements_digest=digest,
                provenance=provenance,
                candidates=tuple(choice.candidates[0] for choice in choices),
            )
        )
