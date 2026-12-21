from collections import defaultdict
from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.comparison import ArchitectureFindingKind
from .....shared.contracts.evidence import (
    EstablishedFact,
    EvidenceReference,
    FactFacet,
    InventoryEvidence,
    SourceEvidence,
    UnresolvedFact,
)
from .....shared.contracts.manifest import ArchitectureContractManifest
from .....shared.contracts.path import RelativeSourcePath
from .model import ArchitectureInventoryIndex, ArchitectureUnitEvaluation, CoverageDeclarationIdentity


@injectable
@dataclass(frozen=True)
class ArchitectureInventoryResolver:
    def resolve(
        self,
        manifest: ArchitectureContractManifest,
        evidence: SourceEvidence,
        evaluations: tuple[ArchitectureUnitEvaluation, ...],
    ) -> ArchitectureInventoryIndex:
        files = {entry.path for filesystem in evidence.filesystems for entry in filesystem.entries}
        inventories: dict[RelativeSourcePath, list[InventoryEvidence]] = defaultdict(list)
        unresolved: dict[RelativeSourcePath, list[UnresolvedFact]] = defaultdict(list)
        observed: dict[CoverageDeclarationIdentity, list[EstablishedFact]] = defaultdict(list)
        identities: dict[EvidenceReference, CoverageDeclarationIdentity] = {}
        projections = {
            unit.correspondence.digest: evaluation.projection
            for unit, evaluation in zip(manifest.units, evaluations, strict=True)
        }
        for projection in projections.values():
            for item in projection.inventories:
                location = item.coordinate
                if location.facet == FactFacet.DECLARATION_NAME:
                    inventories[location.path].append(item)
            for unknown in projection.unresolved:
                location = unknown.coordinate
                if location.facet == FactFacet.DECLARATION_NAME:
                    unresolved[location.path].append(unknown)
        governed = {
            path for path in files | inventories.keys() | unresolved.keys() if not manifest.inventory.excludes(path)
        }
        for projection in projections.values():
            for fact in projection.established:
                location = fact.fact.coordinate
                if location.facet != FactFacet.DECLARATION_NAME or location.path not in governed:
                    continue
                for reference in fact.provenance.source_evidence:
                    if reference not in identities:
                        identity = self.declaration_identity(reference, evidence)
                        identities[reference] = identity
                        observed[identity].append(fact)
        bound = frozenset(
            identities[reference]
            for evaluation in evaluations
            for binding in evaluation.bindings.classes
            for fact in binding.facts
            for reference in fact.provenance.source_evidence
        )
        uncertain = frozenset(
            identities[reference]
            for evaluation in evaluations
            for document in evaluation.bindings.findings
            if document.root.kind == ArchitectureFindingKind.UNVERIFIED
            and document.root.coordinate.facet == FactFacet.DECLARATION_NAME
            for fact in evaluation.projection.facts_at(document.root.coordinate)
            for reference in fact.provenance.source_evidence
            if reference in identities
        )
        return ArchitectureInventoryIndex(
            observed_files=frozenset(files & governed),
            declared_files=frozenset(path for unit in manifest.units for path in unit.files_by_element.values()),
            bound_declarations=bound,
            uncertain_declarations=uncertain,
            observed_declarations={identity: tuple(group) for identity, group in observed.items()},
            inventories_by_file={path: tuple(inventories[path]) for path in governed},
            unresolved_by_file={path: tuple(unresolved[path]) for path in governed},
        )

    def declaration_identity(
        self, reference: EvidenceReference, evidence: SourceEvidence
    ) -> CoverageDeclarationIdentity:
        language, declaration = evidence.declarations_by_observation[(reference.capture_digest, reference.observation)]
        return CoverageDeclarationIdentity(
            language=language,
            path=reference.coordinate.path,
            family=declaration.family,
            qualified_name=declaration.qualified_name,
            ordinal=declaration.ordinal,
            content_digest=declaration.content_digest,
        )
