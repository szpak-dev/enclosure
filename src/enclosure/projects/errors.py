from ..shared.errors import DomainError, GatewayTimeoutError, InternalExecutionError, ServiceUnavailableError


class ProjectsError(DomainError): ...


class ProjectHealthCapacityUnavailable(ServiceUnavailableError): ...


class ProjectHealthCanceled(ServiceUnavailableError): ...


class ProjectHealthTimedOut(GatewayTimeoutError): ...


class ProjectHealthExecutionFailed(InternalExecutionError): ...


class UnsupportedCorrespondenceProfile(ProjectsError):
    pass


class HealthArtifactUnavailable(ProjectsError): ...


class HealthArtifactStale(ProjectsError): ...


class HealthArtifactTooLarge(ProjectsError): ...


class HealthArtifactConflict(ProjectsError): ...
