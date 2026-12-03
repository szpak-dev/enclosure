from ..shared.errors import DomainError, GatewayTimeoutError, InternalExecutionError, ServiceUnavailableError


class ProjectsError(DomainError): ...


class ProjectHealthCapacityUnavailable(ServiceUnavailableError): ...


class ProjectHealthCanceled(ServiceUnavailableError): ...


class ProjectHealthTimedOut(GatewayTimeoutError): ...


class ProjectHealthExecutionFailed(InternalExecutionError): ...


class UnsupportedCorrespondenceProfile(ProjectsError):
    pass
