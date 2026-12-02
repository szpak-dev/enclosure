from dataclasses import dataclass

from modwire.application import CapabilityStatus, FactCapability
from wireup import injectable

from ...reports.model import ArchitectureCodeMapObservation
from ..assertions.model import ArchitectureAssertionKind
from ..bindings.model import ArchitectureBindingResolution
from ..model import ArchitectureContractManifest
from .model import (
    ArchitectureDifferenceDocument,
    ArchitectureDuplicateFinding,
    ArchitectureFindingDocument,
    ArchitectureMismatchFinding,
    ArchitectureMissingFinding,
    ArchitectureParameterDifference,
)
from .types import ArchitectureTypeComparator


@injectable
@dataclass(frozen=True)
class ArchitectureSignatureComparator:
    types: ArchitectureTypeComparator

    def compare(
        self,
        manifest: ArchitectureContractManifest,
        bindings: ArchitectureBindingResolution,
        observation: ArchitectureCodeMapObservation,
    ) -> tuple[ArchitectureFindingDocument, ...]:
        owners = {binding.assertion_id: binding.observed_class for binding in bindings.classes}
        supported = {
            coverage.capability
            for coverage in observation.code_map.code_map.producer.capabilities
            if coverage.status == CapabilityStatus.SUPPORTED
        }
        findings: list[ArchitectureFindingDocument] = []
        for unit in manifest.units:
            for document in unit.assertions:
                assertion = document.root
                if (
                    assertion.kind == ArchitectureAssertionKind.FILE
                    or assertion.kind == ArchitectureAssertionKind.CLASS
                ):
                    continue
                if assertion.owner_id not in owners:
                    continue
                owner = owners[assertion.owner_id]
                coordinate = f"{owner.declaration_id.canonical()}::{assertion.name}"
                if assertion.kind == ArchitectureAssertionKind.PROPERTY:
                    properties = tuple(item for item in owner.properties if item.name == assertion.name)
                    if len(properties) == 0:
                        if FactCapability.ATTRIBUTES in supported:
                            findings.append(
                                ArchitectureFindingDocument(
                                    ArchitectureMissingFinding(assertion_id=assertion.id, coordinate=coordinate)
                                )
                            )
                    elif len(properties) > 1:
                        findings.append(
                            ArchitectureFindingDocument(
                                ArchitectureDuplicateFinding(
                                    assertion_id=assertion.id,
                                    observed_ids=tuple(item.declaration_id.canonical() for item in properties),
                                )
                            )
                        )
                    else:
                        findings.extend(
                            self.types.compare(assertion.id, coordinate, assertion.type, properties[0].type)
                        )
                else:
                    methods = tuple(
                        item for item in (*owner.methods, *owner.abstract_methods) if item.name == assertion.name
                    )
                    if len(methods) == 0:
                        if FactCapability.CALLABLES in supported:
                            findings.append(
                                ArchitectureFindingDocument(
                                    ArchitectureMissingFinding(assertion_id=assertion.id, coordinate=coordinate)
                                )
                            )
                        continue
                    if len(methods) > 1:
                        findings.append(
                            ArchitectureFindingDocument(
                                ArchitectureDuplicateFinding(
                                    assertion_id=assertion.id,
                                    observed_ids=tuple(item.declaration_id.canonical() for item in methods),
                                )
                            )
                        )
                        continue
                    method = methods[0]
                    if tuple(parameter.name for parameter in assertion.parameters) != tuple(
                        parameter.name for parameter in method.parameters
                    ):
                        if FactCapability.PARAMETERS in supported:
                            findings.append(
                                ArchitectureFindingDocument(
                                    ArchitectureMismatchFinding(
                                        assertion_id=assertion.id,
                                        differences=(
                                            ArchitectureDifferenceDocument(
                                                ArchitectureParameterDifference(
                                                    coordinate=f"{coordinate}.parameters",
                                                    expected=assertion.parameters,
                                                    observed=method.parameters,
                                                )
                                            ),
                                        ),
                                    )
                                )
                            )
                    for position, (expected, observed) in enumerate(
                        zip(assertion.parameters, method.parameters, strict=False)
                    ):
                        findings.extend(
                            self.types.compare(
                                assertion.id, f"{coordinate}.parameters[{position}].type", expected.type, observed.type
                            )
                        )
                    findings.extend(
                        self.types.compare(
                            assertion.id, f"{coordinate}.return_type", assertion.return_type, method.return_type
                        )
                    )
        return tuple(findings)
