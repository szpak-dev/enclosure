from dataclasses import dataclass

from modwire.application import InventoryStatus, SourceParameterBindingKind, SourceParameterKind
from wireup import injectable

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
    ArchitectureUnsupportedParameterFinding,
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
    ) -> tuple[ArchitectureFindingDocument, ...]:
        owners = {binding.assertion_id: binding.observed_class for binding in bindings.classes}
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
                        if owner.inventory.properties.status in (
                            InventoryStatus.COMPLETE,
                            InventoryStatus.NOT_APPLICABLE,
                        ):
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
                        if all(
                            inventory.status in (InventoryStatus.COMPLETE, InventoryStatus.NOT_APPLICABLE)
                            for inventory in (owner.inventory.methods, owner.inventory.abstract_methods)
                        ):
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
                    parameters_differ = len(assertion.parameters) != len(method.parameters)
                    for position, parameter in enumerate(method.parameters):
                        location = f"{coordinate}.parameters[{position}]"
                        if parameter.kind == SourceParameterKind.UNSUPPORTED:
                            findings.append(
                                ArchitectureFindingDocument(
                                    ArchitectureUnsupportedParameterFinding(
                                        assertion_id=assertion.id, coordinate=location, observed=parameter
                                    )
                                )
                            )
                            continue
                        if parameter.binding.kind != SourceParameterBindingKind.NAMED:
                            findings.append(
                                ArchitectureFindingDocument(
                                    ArchitectureUnsupportedParameterFinding(
                                        assertion_id=assertion.id, coordinate=location, observed=parameter
                                    )
                                )
                            )
                        elif position < len(assertion.parameters):
                            parameters_differ = parameters_differ or (
                                assertion.parameters[position].name != parameter.binding.name
                            )
                        if position < len(assertion.parameters):
                            findings.extend(
                                self.types.compare(
                                    assertion.id,
                                    f"{location}.type",
                                    assertion.parameters[position].type,
                                    parameter.type,
                                )
                            )
                    if parameters_differ:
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
                    findings.extend(
                        self.types.compare(
                            assertion.id, f"{coordinate}.return_type", assertion.return_type, method.return_type
                        )
                    )
        return tuple(findings)
