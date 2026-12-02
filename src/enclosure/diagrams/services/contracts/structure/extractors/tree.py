from dataclasses import dataclass
from pathlib import PurePosixPath

from mermaiden import Application
from mermaiden.diagrams.treeview.elements import TreeItem, TreeItemType
from mermaiden.diagrams.treeview.relations import TreeBranch
from pydantic import JsonValue
from wireup import injectable

from .....errors import DiagramsError
from ..model import FileContract, TreeStructureContract


@injectable
@dataclass(frozen=True)
class TreeStructureExtractor:
    def extract(
        self, snapshot: dict[str, JsonValue], snapshot_version: int, registry_fingerprint: str
    ) -> TreeStructureContract:
        application = Application.create()
        try:
            identity = application.snapshot_contract_identity("treeView-beta")
            if snapshot["kind"] != "treeView-beta" or snapshot["version"] != snapshot_version:
                raise DiagramsError("Archived diagram snapshot does not match its accepted contract evidence.")
            if identity.snapshot_version != snapshot_version or identity.registry_fingerprint != registry_fingerprint:
                raise DiagramsError("Archived diagram snapshot contract identity is not supported by this runtime.")
            diagram = application.restore(snapshot)
            items = tuple(TreeItem.model_validate(item, from_attributes=True) for item in diagram.walk_elements(""))
            branches = tuple(
                TreeBranch.model_validate(item, from_attributes=True) for item in diagram.find_relations("")
            )
            parents = {branch.child_id: branch.parent_id for branch in branches}
            labels = {item.id: item.label for item in items}
            files: list[FileContract] = []
            for item in items:
                if item.item_type == TreeItemType.ITEM:
                    raise DiagramsError(f"Tree item {item.id!r} must explicitly declare file or directory ownership.")
                if item.item_type != TreeItemType.FILE:
                    continue
                components = [item.label]
                cursor = item.id
                visited = {cursor}
                while cursor in parents:
                    cursor = parents[cursor]
                    if cursor in visited:
                        raise DiagramsError("Architecture tree contains a parent cycle.")
                    visited.add(cursor)
                    components.insert(0, labels[cursor])
                path = str(PurePosixPath(*components))
                if PurePosixPath(path).is_absolute() or ".." in PurePosixPath(path).parts:
                    raise DiagramsError("Architecture file paths must stay within the contract source root.")
                files.append(FileContract(element_id=item.id, path=path))
            return TreeStructureContract(files=tuple(sorted(files, key=lambda item: (item.path, item.element_id))))
        except (RuntimeError, ValueError) as error:
            raise DiagramsError("Accepted structural snapshot could not be restored.") from error
        finally:
            application.close()
