from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.session import (
    AnonymousSession,
    AuthenticatedSession,
    LoginCredentials,
    SessionBackend,
    SessionKind,
)
from ...errors import SecurityAuthenticationError
from ...operations import SessionReason


@injectable
@dataclass(frozen=True)
class BrowserSessionService:
    def get_session(self, session: SessionBackend) -> AnonymousSession | AuthenticatedSession:
        return session.current()

    def login(self, session: SessionBackend, credentials: LoginCredentials) -> AuthenticatedSession:
        result = session.authenticate(credentials)
        if result.kind == SessionKind.ANONYMOUS:
            raise SecurityAuthenticationError(SessionReason.LOGIN_FAILED)
        return result

    def logout(self, session: SessionBackend) -> AnonymousSession:
        session.end()
        return AnonymousSession()
