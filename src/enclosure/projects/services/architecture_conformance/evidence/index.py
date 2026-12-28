from dataclasses import dataclass

from modwire.application import (
    DeclarationFamily,
    DeclarationIdentity,
    InventoryStatus,
    QueryableCodeMap,
    SourceDeclaration,
    SourceScopeKind,
)
from wireup import injectable

from .....shared.contracts.evidence import CodeMapIndex
from .....shared.contracts.path import RelativeSourcePath


@injectable
@dataclass(frozen=True)
class CodeMapIndexer:
    def index(self, code_map: QueryableCodeMap) -> CodeMapIndex:
        paths: dict[DeclarationIdentity, RelativeSourcePath] = {}
        inventories: dict[RelativeSourcePath, InventoryStatus] = {}
        declarations: dict[DeclarationIdentity, SourceDeclaration] = {}
        resolved: dict[DeclarationIdentity, tuple[str, ...]] = {}
        for file in code_map.code_map.extraction.files.values():
            path = RelativeSourcePath(file.file_id)
            inventories[path] = file.inventory.declarations.status
            placements = dict(file.declaration_placements())
            labels = {item.declaration_id: item.name for item in (*file.canonical_callables(), *file.values)}
            for declaration in file.declarations:
                identity = declaration.declaration_id
                paths[identity] = path
                declarations[identity] = declaration
                labels[identity] = declaration.name
                labels.update((prop.declaration_id, prop.name) for prop in declaration.properties)
            for identity, placement in placements.items():
                if identity not in declarations:
                    continue
                names = [labels[identity]]
                scope = placement.lexical_scope
                while scope.kind != SourceScopeKind.FILE:
                    if scope.kind == SourceScopeKind.BLOCK:
                        scope = scope.container
                        continue
                    owner = scope.declaration_id
                    if owner.family in (
                        DeclarationFamily.NAMESPACE,
                        DeclarationFamily.CALLABLE_ALIAS,
                        DeclarationFamily.SIGNATURE,
                    ):
                        names.append(owner.qualified_name)
                    else:
                        names.append(labels[owner])
                    scope = placements[owner].lexical_scope
                resolved[identity] = tuple(reversed(names))
        return CodeMapIndex(
            declarations=tuple(declarations.values()),
            by_identity=declarations,
            paths=paths,
            owner_paths=resolved,
            inventories=inventories,
        )
