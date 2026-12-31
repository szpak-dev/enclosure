from django.core.exceptions import ObjectDoesNotExist

from ..shared.errors import DomainError


class NotificationUnavailable(ObjectDoesNotExist): ...


class ConflictingEvent(DomainError): ...
