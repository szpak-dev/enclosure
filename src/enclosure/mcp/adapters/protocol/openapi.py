from modwire_hex.django import DjangoNinja
from ninja.openapi.schema import OpenAPISchema
from ninja.operation import Operation
from pydantic import JsonValue

from ....shared.http.operations import OperationAudience


class McpOpenAPI(OpenAPISchema):
    def methods(self, operations: list[Operation]) -> dict[str, JsonValue]:
        return super().methods([op for op in operations if op.tags is None or OperationAudience.BROWSER not in op.tags])


class McpCatalogue:
    schema = McpOpenAPI(DjangoNinja.api(), path_prefix=DjangoNinja.api().get_root_path({}))
