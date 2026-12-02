from dataclasses import dataclass

from mermaiden import Application
from mermaiden.diagrams.classdiagram.elements import Class
from pydantic import JsonValue
from wireup import injectable

from .....errors import DiagramsError
from ..model import (
    ArchitectureTypeReference,
    ClassContract,
    ClassStructureContract,
    MethodContract,
    ParameterContract,
    PropertyContract,
)


@injectable
@dataclass(frozen=True)
class ClassStructureExtractor:
    def extract(
        self, snapshot: dict[str, JsonValue], snapshot_version: int, registry_fingerprint: str
    ) -> ClassStructureContract:
        application = Application.create()
        try:
            identity = application.snapshot_contract_identity("classDiagram")
            if snapshot["kind"] != "classDiagram" or snapshot["version"] != snapshot_version:
                raise DiagramsError("Archived diagram snapshot does not match its accepted contract evidence.")
            if identity.snapshot_version != snapshot_version or identity.registry_fingerprint != registry_fingerprint:
                raise DiagramsError("Archived diagram snapshot contract identity is not supported by this runtime.")
            diagram = application.restore(snapshot)
            classes = tuple(
                Class.model_validate(item, from_attributes=True)
                for item in diagram.walk_elements("")
                if item.kind == "class"
            )
            return ClassStructureContract(
                classes=tuple(
                    ClassContract(
                        element_id=item.id,
                        name=item.label,
                        properties=tuple(
                            PropertyContract(
                                name=attribute.name,
                                type=ArchitectureTypeReference.model_validate_json(attribute.type.model_dump_json()),
                            )
                            for attribute in item.attributes
                        ),
                        methods=tuple(
                            MethodContract(
                                name=method.name,
                                parameters=tuple(
                                    ParameterContract(
                                        position=position,
                                        name=parameter.name,
                                        type=ArchitectureTypeReference.model_validate_json(
                                            parameter.type.model_dump_json()
                                        ),
                                    )
                                    for position, parameter in enumerate(method.parameters)
                                ),
                                return_type=ArchitectureTypeReference.model_validate_json(
                                    method.return_type.model_dump_json()
                                ),
                            )
                            for method in item.methods
                        ),
                    )
                    for item in sorted(classes, key=lambda item: item.id)
                )
            )
        except (RuntimeError, ValueError) as error:
            raise DiagramsError("Accepted structural snapshot could not be restored.") from error
        finally:
            application.close()
