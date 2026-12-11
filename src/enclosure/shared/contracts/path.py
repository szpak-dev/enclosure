from pathlib import PurePosixPath
from posixpath import pardir
from typing import Self

from pydantic import ConfigDict, Field, RootModel, model_validator

from .errors import UniversalContractError


class RelativeSourcePath(RootModel[str]):
    model_config = ConfigDict(frozen=True)

    root: str = Field(min_length=1, pattern=r"^[^\\\x00]+$", description="Normalized workspace-relative POSIX path.")

    @model_validator(mode="after")
    def validate_path(self) -> Self:
        path = PurePosixPath(self.root)
        if path.is_absolute():
            raise UniversalContractError("Source paths must be relative to the workspace.")
        if pardir in path.parts:
            raise UniversalContractError("Source paths cannot traverse a parent directory.")
        if path.as_posix() != self.root:
            raise UniversalContractError("Source paths must already be normalized.")
        return self

    def is_root(self) -> bool:
        return not PurePosixPath(self.root).parts

    def is_within(self, root: Self) -> bool:
        return PurePosixPath(self.root).is_relative_to(root.root)

    def join(self, child: Self) -> Self:
        return self.model_validate((PurePosixPath(self.root) / child.root).as_posix())

    def relative_to(self, root: Self) -> Self:
        if not self.is_within(root):
            raise UniversalContractError("Source path lies outside its declared root.")
        return self.model_validate(PurePosixPath(self.root).relative_to(root.root).as_posix())
