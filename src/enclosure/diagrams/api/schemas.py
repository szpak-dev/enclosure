from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, JsonValue, StringConstraints

from ...shared.contracts.authoring import AuthoringContentLimit, DeclarationModelBinding
from ...shared.schemas import StrictSchema


class ReadAuthoringContent(StrictSchema):
    offset: int = Field(default=0, ge=0, description="Character offset at which the read starts.")
    limit: int = Field(
        default=AuthoringContentLimit.DEFAULT,
        ge=1,
        le=AuthoringContentLimit.MAXIMUM,
        description="Maximum number of canonical JSON characters returned.",
    )


class ReadAuthoringContextContent(ReadAuthoringContent):
    expected_revision: str = Field(min_length=1, description="Exact authoring-context revision to read.")


class InitializeAuthoringModel(StrictSchema):
    model_revision: str = Field(min_length=1, description="Published universal model revision to bind to the set.")
    bindings: tuple[DeclarationModelBinding, ...] = Field(
        description="Explicit model identities assigned to class elements in existing diagrams."
    )


class DiagramKind(StrictSchema):
    id: Annotated[str, Field(description="Mermaiden diagram-kind identifier.")]
    name: str = Field(description="Human-readable diagram-kind name.")


class DiagramKindDescription(DiagramKind):
    elements: dict[str, dict[str, JsonValue]] = Field(description="Element kinds and their JSON Schemas.")
    relations: dict[str, dict[str, JsonValue]] = Field(description="Relation kinds and their JSON Schemas.")
    annotations: dict[str, dict[str, JsonValue]] = Field(description="Annotation kinds and their JSON Schemas.")
    placements: dict[str, dict[str, JsonValue]] = Field(
        description="Element kinds and the parent kinds in which they may be placed."
    )
    commands: dict[str, dict[str, JsonValue]] = Field(
        description="Available commands keyed by operation name, with their argument JSON Schemas."
    )
    content_revision: str = Field(description="SHA-256 revision of the canonical diagram-kind contract.")
    content_total_characters: int = Field(description="Canonical contract size in characters.", ge=0)


class ReadDiagramKindContent(StrictSchema):
    expected_revision: str = Field(description="Diagram-kind revision on which the read is based.")
    offset: int = Field(default=0, description="Character offset at which the read starts.", ge=0)
    limit: int = Field(default=0, description="Maximum characters returned; zero selects the remainder.", ge=0)


class DiagramKindContent(StrictSchema):
    kind: Annotated[str, Field(description="Mermaiden diagram-kind identifier.")]
    revision: str = Field(description="SHA-256 revision of the canonical diagram-kind contract.")
    offset: int = Field(description="Character offset at which this page starts.", ge=0)
    limit: int = Field(description="Maximum characters selected for this page.", ge=1)
    total_characters: int = Field(description="Total characters in the canonical contract.", ge=0)
    content: str = Field(description="Bounded canonical diagram-kind content.")
    has_more: bool = Field(description="Whether another bounded page remains.")
    next_offset: int = Field(description="Character offset for the next read.", ge=0)


class DiagramCommandSchema(StrictSchema):
    kind: Annotated[str, Field(description="Mermaiden diagram-kind identifier.")]
    operation: str = Field(description="Command operation name.")
    content_revision: str = Field(description="SHA-256 revision of the canonical diagram-kind contract.")
    content_total_characters: int = Field(description="Canonical diagram-kind contract size in characters.", ge=0)
    arguments_schema: dict[str, JsonValue] = Field(description="JSON Schema for the command arguments.")


class CreateDiagramSet(StrictSchema):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)] = Field(
        description="Human-readable diagram-set title."
    )
    description: str = Field(default="", description="Purpose and topic of the diagram set.")


class UpdateDiagramSet(StrictSchema):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)] = Field(
        description="Replacement diagram-set title."
    )
    description: str = Field(description="Replacement diagram-set description.")


class CreateDiagram(StrictSchema):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)] = Field(
        description="Human-readable diagram title."
    )
    kind: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)] = Field(
        description="Mermaiden diagram kind used to create the diagram."
    )


class UpdateDiagram(StrictSchema):
    expected_revision: int = Field(
        description="Diagram revision on which the metadata update is based.",
        ge=1,
    )
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)] = Field(
        description="Replacement diagram title."
    )


class ApplyDiagramCommand(StrictSchema):
    expected_revision: int = Field(
        description="Diagram revision on which the command is based.",
        ge=1,
    )
    operation: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)] = Field(
        description="Mermaiden command operation name."
    )
    arguments: dict[str, JsonValue] = Field(description="Arguments validated against the command schema.")


class DiagramCommand(StrictSchema):
    operation: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)] = Field(
        description="Mermaiden command operation name."
    )
    arguments: dict[str, JsonValue] = Field(description="Arguments validated against the command schema.")


class CreateDiagramBatch(CreateDiagram):
    commands: list[DiagramCommand] = Field(
        description="Ordered semantic commands applied atomically while creating the diagram.",
        min_length=1,
        max_length=1000,
    )


class ApplyDiagramCommandBatch(StrictSchema):
    expected_revision: int = Field(
        description="Diagram revision on which the ordered command batch is based.",
        ge=1,
    )
    commands: list[DiagramCommand] = Field(
        description="Ordered semantic commands applied atomically to one diagram.",
        min_length=1,
        max_length=1000,
    )


class DiagramCommandBatchReceipt(StrictSchema):
    diagram_id: Annotated[str, Field(description="Diagram identifier.")]
    revision: int = Field(description="Resulting optimistic-concurrency revision.", ge=1)
    applied_count: int = Field(description="Number of commands applied by the accepted batch.", ge=1, le=1000)


class DiagramReference(StrictSchema):
    id: Annotated[str, Field(description="Diagram identifier.")]
    title: str = Field(description="Human-readable diagram title.")
    kind: Annotated[str, Field(description="Mermaiden diagram-kind identifier.")]
    revision: int = Field(description="Current optimistic-concurrency revision.", ge=1)


class DiagramSummary(DiagramReference):
    diagram_set_id: Annotated[str, Field(description="Diagram set identifier.")]
    created_at: datetime = Field(description="Time at which the diagram was created.")
    updated_at: datetime = Field(description="Time at which the diagram was last updated.")


class Diagram(DiagramSummary):
    snapshot: dict[str, JsonValue] = Field(description="Canonical versioned Mermaiden snapshot.")
    source: str = Field(description="Mermaid source generated from the canonical snapshot.")
    source_document: Literal["source"] = Field(description="Document selector for the Mermaid source.")
    snapshot_document: Literal["snapshot"] = Field(description="Document selector for the canonical snapshot.")
    source_total_characters: int = Field(description="Total characters in the Mermaid source.", ge=0)
    snapshot_total_characters: int = Field(description="Total characters in the canonical snapshot JSON.", ge=0)


class ReadDiagramContent(StrictSchema):
    document: Literal["source", "snapshot"] = Field(description="Diagram document to read.")
    expected_revision: int = Field(description="Diagram revision on which this read is based.", ge=1)
    offset: int = Field(default=0, description="Character offset at which the bounded read starts.", ge=0)
    limit: int = Field(default=0, description="Maximum characters returned; zero selects the remainder.", ge=0)


class DownloadDiagramPng(StrictSchema):
    expected_revision: int = Field(description="Diagram revision to export; stale revisions are rejected.", ge=1)


class DiagramPng(StrictSchema):
    diagram_id: Annotated[str, Field(description="Diagram identifier.")]
    revision: int = Field(description="Exported diagram revision.", ge=1)
    filename: str = Field(description="Suggested filename for the complete PNG artifact.")
    media_type: Literal["image/png"] = Field(description="Media type of the rendered artifact.")
    content_revision: str = Field(description="SHA-256 digest of the complete PNG bytes.")
    content: str = Field(description="Complete PNG encoded as base64 for JSON and Siren transport.")
    width: int = Field(description="Image width in pixels at 2x scale.", ge=1)
    height: int = Field(description="Image height in pixels at 2x scale.", ge=1)
    total_bytes: int = Field(description="Size of the decoded PNG artifact in bytes.", ge=1)


class DiagramContent(StrictSchema):
    diagram_id: Annotated[str, Field(description="Diagram identifier.")]
    revision: int = Field(description="Diagram revision used for this read.", ge=1)
    document: Literal["source", "snapshot"] = Field(description="Diagram document that was read.")
    offset: int = Field(description="Character offset at which this page starts.", ge=0)
    limit: int = Field(description="Maximum characters requested for this page.", ge=1)
    total_characters: int = Field(description="Total characters in the selected document.", ge=0)
    content: str = Field(description="Bounded diagram content.")
    has_more: bool = Field(description="Whether another bounded page remains.")
    next_offset: int = Field(description="Character offset for the next read.", ge=0)


class DiagramSetSummary(StrictSchema):
    id: Annotated[str, Field(description="Diagram set identifier.")]
    title: str = Field(description="Human-readable diagram-set title.")
    description: str = Field(description="Purpose and topic of the diagram set.")
    created_at: datetime = Field(description="Time at which the diagram set was created.")
    updated_at: datetime = Field(
        description="Latest contained-diagram activity, or the set update time when the set is empty."
    )


class DiagramSet(DiagramSetSummary):
    pass


class FindPage(StrictSchema):
    offset: int = Field(default=0, description="Item offset at which the page starts.", ge=0)
    limit: int = Field(default=50, description="Maximum items returned by the page.", ge=1, le=100)


class FindDiagramPage(FindPage):
    order_by: Literal["created_at", "updated_at", "title"] = Field(
        default="updated_at",
        description="Diagram collection field used for ordering.",
    )
    direction: Literal["asc", "desc"] = Field(
        default="desc",
        description="Direction applied to the selected ordering field and identifier tie-breaker.",
    )


class DiagramSetPage(StrictSchema):
    items: list[DiagramSetSummary] = Field(description="Diagram-set summaries in this bounded page.")
    has_more: bool = Field(description="Whether another page of diagram sets remains.")
    next_offset: int = Field(description="Item offset for the next page.", ge=0)
    limit: int = Field(description="Maximum items requested for this page.", ge=1, le=100)
    order_by: Literal["created_at", "updated_at", "title"] = Field(
        description="Diagram collection field used for ordering."
    )
    direction: Literal["asc", "desc"] = Field(description="Applied ordering direction.")


class DiagramPage(StrictSchema):
    items: list[DiagramSummary] = Field(description="Diagram summaries in this bounded page.")
    has_more: bool = Field(description="Whether another page of diagrams remains.")
    next_offset: int = Field(description="Item offset for the next page.", ge=0)
    limit: int = Field(description="Maximum items requested for this page.", ge=1, le=100)
    order_by: Literal["created_at", "updated_at", "title"] = Field(
        description="Diagram collection field used for ordering."
    )
    direction: Literal["asc", "desc"] = Field(description="Applied ordering direction.")
