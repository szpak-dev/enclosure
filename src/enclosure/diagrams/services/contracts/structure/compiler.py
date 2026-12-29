from dataclasses import dataclass

from mermaiden.diagrams.classdiagram.elements import Class
from mermaiden.diagrams.classdiagram.values.members import ClassType
from mermaiden.diagrams.domain import DiagramModel
from mermaiden.diagrams.treeview.elements import TreeItem, TreeItemType
from mermaiden.diagrams.treeview.relations import TreeBranch
from pydantic import ValidationError
from wireup import injectable

from .....shared.contracts.authoring import DiagramAuthoringContext
from .....shared.contracts.path import RelativeSourcePath
from .....shared.contracts.structure import (
    AssertedType,
    ClassStructureContract,
    DeclarationContract,
    DeclarationViewContract,
    FileContract,
    NoResultValue,
    OperationContract,
    ParameterContract,
    PropertyContract,
    ResultRequirement,
    ResultValue,
    TreeStructureContract,
    TypeRequirement,
)
from .....shared.contracts.universal import (
    StructuralDiagramKind,
    StructuralElementKind,
    TypeDeclarationKind,
    TypeReference,
    UniversalContractModel,
    UniversalResultKeyword,
)
from .....shared.contracts.vocabulary import ConstructorKind
from ....errors import DiagramsError


@injectable
@dataclass(frozen=True)
class UniversalContractCompiler:
    def tree(self, diagram: DiagramModel) -> TreeStructureContract:
        if diagram.kind != StructuralDiagramKind.TREE_VIEW:
            raise DiagramsError("A TreeView is required for file compilation.")
        items = tuple(TreeItem.model_validate(item, from_attributes=True) for item in diagram.walk_elements(""))
        branches = tuple(TreeBranch.model_validate(item, from_attributes=True) for item in diagram.find_relations(""))
        parents: dict[str, str] = {}
        for branch in branches:
            if branch.child_id in parents:
                raise DiagramsError("A TreeView element cannot have multiple parents.")
            parents[branch.child_id] = branch.parent_id
        paths = {item.id: RelativeSourcePath(item.label) for item in items}
        files: list[FileContract] = []
        for item in items:
            if item.item_type == TreeItemType.ITEM:
                raise DiagramsError("TreeView items must explicitly declare file or directory ownership.")
            if item.item_type != TreeItemType.FILE:
                continue
            path = paths[item.id]
            cursor = item.id
            visited = {cursor}
            while cursor in parents:
                cursor = parents[cursor]
                if cursor in visited:
                    raise DiagramsError("Architecture tree contains a parent cycle.")
                visited.add(cursor)
                path = paths[cursor].join(path)
            if path.is_root():
                raise DiagramsError("A declared file must identify a path below the workspace root.")
            files.append(FileContract(element_id=item.id, path=path))
        return TreeStructureContract(files=tuple(sorted(files, key=lambda item: (item.path.root, item.element_id))))

    def classes(
        self, diagram_id: str, diagram: DiagramModel, context: DiagramAuthoringContext
    ) -> ClassStructureContract:
        if not diagram_id or diagram.kind != StructuralDiagramKind.CLASS_DIAGRAM:
            raise DiagramsError("Class compilation requires an exact diagram ID and a ClassDiagram.")
        classes = tuple(
            Class.model_validate(item, from_attributes=True)
            for item in diagram.walk_elements("")
            if item.kind == StructuralElementKind.CLASS
        )
        try:
            views = tuple(
                DeclarationViewContract(
                    element_id=item.id,
                    declaration=DeclarationContract(
                        identity=context.identity(diagram_id, item.id),
                        name=item.label,
                        properties=tuple(
                            PropertyContract(
                                name=attribute.name,
                                type=TypeRequirement(
                                    AssertedType(reference=self.type_reference(attribute.type, context.model))
                                ),
                            )
                            for attribute in item.attributes
                        ),
                        operations=tuple(
                            OperationContract(
                                position=position,
                                name=method.name,
                                parameters=tuple(
                                    ParameterContract(
                                        position=parameter_position,
                                        name=parameter.name,
                                        type=TypeRequirement(
                                            AssertedType(reference=self.type_reference(parameter.type, context.model))
                                        ),
                                    )
                                    for parameter_position, parameter in enumerate(method.parameters)
                                ),
                                result=self.result(method.return_type, context.model),
                            )
                            for position, method in enumerate(item.methods)
                        ),
                    ),
                )
                for item in sorted(classes, key=lambda item: item.id)
            )
        except ValidationError as error:
            raise DiagramsError("The declared universal structure is invalid.") from error
        return ClassStructureContract(model=context.model, views=views)

    def type_reference(self, value: ClassType, model: UniversalContractModel) -> TypeReference:
        declaration = model.named(value.name)
        if not declaration.arity.accepts(len(value.arguments)):
            raise DiagramsError(f"Invalid generic arity for {value.name}.")
        arguments = tuple(self.type_reference(argument, model) for argument in value.arguments)
        if declaration.identity == ConstructorKind.CHOICE.identity:
            if len(arguments) < 2 or len(set(arguments)) != len(arguments):
                raise DiagramsError("A closed choice requires at least two distinct alternatives.")
            for argument in arguments:
                if argument.declaration == declaration.identity or model.resolve(argument.declaration).alternatives:
                    raise DiagramsError("A choice cannot directly include another choice.")
            pending = list(arguments)
            while pending:
                reference = pending.pop()
                if model.resolve(reference.declaration).kind == TypeDeclarationKind.PARAMETER:
                    raise DiagramsError("Choice alternatives must be concrete types.")
                pending.extend(reference.arguments)
            return ConstructorKind.CHOICE.reference(arguments)
        return TypeReference(declaration=declaration.identity, arguments=arguments)

    def result(self, value: ClassType, model: UniversalContractModel) -> ResultRequirement:
        if value.name == UniversalResultKeyword.VOID:
            if value.arguments:
                raise DiagramsError("Void cannot have type arguments.")
            return ResultRequirement(NoResultValue())
        return ResultRequirement(ResultValue(type=self.type_reference(value, model)))
