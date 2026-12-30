from ..shared import DomainError


class RecordsError(DomainError): ...


class RecordConflict(RecordsError): ...
