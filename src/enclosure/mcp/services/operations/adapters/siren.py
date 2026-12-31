from dataclasses import dataclass
from functools import cached_property
from typing import Any

from modwire_hex.django import DjangoNinja
from sirenity import (
    SirenMcpInvocation,
    SirenMcpResult,
    siren_mcp,
)
from wireup import injectable

from .....shared.http.operations import OperationAudience
from .....shared.siren.service import SirenConfigurationService
from ..gateway import SirenGateway
from ..model import SirenDocument, ToolCatalogue, ToolDefinition, ToolInvocation
from .http import HttpSirenExecutor


@injectable(as_type=SirenGateway)
@dataclass(frozen=True)
class SirenGatewayAdapter(SirenGateway):
    executor: HttpSirenExecutor
    configurations: SirenConfigurationService

    @cached_property
    def published(self) -> frozenset[str]:
        schema = DjangoNinja.api().get_openapi_schema()
        return frozenset(
            operation["operationId"]
            for resource in schema["paths"].values()
            for operation in resource.values()
            if OperationAudience.BROWSER not in operation
        )

    def catalogue(self) -> ToolCatalogue:
        return ToolCatalogue(
            fingerprint=self._bridge.catalogue_fingerprint,
            tools=tuple(
                ToolDefinition(
                    name=tool.name,
                    title=tool.title,
                    description=tool.description,
                    input_schema=tool.input_schema,
                )
                for tool in self._bridge.tools()
                if tool.name in self.published
            ),
        )

    def invoke(self, invocation: ToolInvocation) -> SirenDocument:
        if invocation.operation_id in self.published:
            result = self._bridge.invoke(
                SirenMcpInvocation(
                    operation_id=invocation.operation_id,
                    arguments=invocation.arguments,
                )
            )
        else:
            result = SirenMcpResult(is_error=True, structured_content={"detail": "Unknown MCP operation."})
        document = dict(result.structured_content)
        properties = document.get("properties", document)
        return SirenDocument(
            operation_id=invocation.operation_id,
            arguments=invocation.arguments,
            document=document,
            follow_ups=tuple(
                ToolInvocation(
                    operation_id=follow_up.operation_id,
                    arguments=follow_up.arguments,
                )
                for follow_up in result.follow_ups
                if follow_up.operation_id in self.published
            ),
            continuations=tuple(
                ToolInvocation(
                    operation_id=continuation.operation_id,
                    arguments=continuation.arguments,
                )
                for continuation in result.continuations
                if continuation.operation_id in self.published
            ),
            verifications=tuple(
                ToolInvocation(
                    operation_id=verification.operation_id,
                    arguments=verification.arguments,
                )
                for verification in result.verifications
                if verification.operation_id in self.published
            ),
            is_error=result.is_error,
            classes=tuple(document.get("class", ())),
            title=document.get("title", ""),
            detail=properties.get("detail", ""),
        )

    @cached_property
    def _bridge(self) -> Any:
        return siren_mcp(self.configurations.mcp, executor=self.executor)
