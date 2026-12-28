from dataclasses import dataclass

from modwire.application import (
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
            owners = {
                item.declaration_id: (item.name, item.placement.lexical_scope)
                for item in (*file.canonical_callables(), *file.values)
            }
            for item in (*file.namespaces, *file.callable_aliases):
                owners[item.declaration_id] = (item.declaration_id.qualified_name, item.placement.lexical_scope)
            local: list[DeclarationIdentity] = []
            for declaration in file.declarations:
                identity = declaration.declaration_id
                local.append(identity)
                paths[identity] = path
                declarations[identity] = declaration
                owners[identity] = (declaration.name, declaration.placement.lexical_scope)
                for prop in declaration.properties:
                    owners[prop.declaration_id] = (prop.name, prop.placement.lexical_scope)
                for signature in declaration.signatures:
                    owners[signature.declaration_id] = (
                        signature.declaration_id.qualified_name,
                        signature.placement.lexical_scope,
                    )
            for identity in local:
                name, scope = owners[identity]
                names = [name]
                while scope.kind != SourceScopeKind.FILE:
                    if scope.kind == SourceScopeKind.BLOCK:
                        scope = scope.container
                        continue
                    name, scope = owners[scope.declaration_id]
                    names.append(name)
                resolved[identity] = tuple(reversed(names))
        return CodeMapIndex(
            declarations=tuple(declarations.values()),
            by_identity=declarations,
            paths=paths,
            owner_paths=resolved,
            inventories=inventories,
        )
