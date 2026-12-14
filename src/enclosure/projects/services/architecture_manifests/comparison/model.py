from dataclasses import dataclass

from modwire.application import DeclarationFamily

from .....shared.contracts.path import RelativeSourcePath


@dataclass(frozen=True)
class CoverageDeclarationIdentity:
    language: str
    path: RelativeSourcePath
    family: DeclarationFamily
    qualified_name: str
    ordinal: int
    content_digest: str
