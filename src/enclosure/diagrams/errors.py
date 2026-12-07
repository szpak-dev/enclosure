from ..shared import DomainError


class DiagramsError(DomainError): ...


class DiagramRevisionConflict(DiagramsError):
    def __init__(self, diagram_id: str, expected_revision: int, current_revision: int) -> None:
        self.diagram_id = diagram_id
        self.expected_revision = expected_revision
        self.current_revision = current_revision
        super().__init__(
            f"Diagram {diagram_id!r} revision conflict: expected {expected_revision}, "
            f"current revision is {current_revision}."
        )


class DiagramRenderValidationError(DiagramsError):
    code: str
    message: str
    details: str

    def __init__(
        self,
        code: str,
        message: str,
        details: str,
    ) -> None:
        self.code = code
        self.message = message
        self.details = details
        detail = f" Details: {details}" if details else ""
        super().__init__(f"Mermaiden render validation failed [{code}]: {message}{detail}")
