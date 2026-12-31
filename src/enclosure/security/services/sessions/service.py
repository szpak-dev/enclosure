from dataclasses import dataclass

from django.http import HttpRequest
from wireup import injectable

from ....shared.contracts.session import AnonymousSession, AuthenticatedSession, LoginCredentials
from .backend import DjangoSessionBackend


@injectable
@dataclass(frozen=True)
class BrowserSessionService:
    backend: DjangoSessionBackend

    def get_session(self, request: HttpRequest) -> AnonymousSession | AuthenticatedSession:
        return self.backend.current(request)

    def login(self, request: HttpRequest, credentials: LoginCredentials) -> AuthenticatedSession:
        return self.backend.authenticate(request, credentials)

    def logout(self, request: HttpRequest) -> AnonymousSession:
        self.backend.end(request)
        return AnonymousSession()
