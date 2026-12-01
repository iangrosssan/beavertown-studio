"""Error taxonomy shared by connections, connectors and the daemon."""


class PublishError(Exception):
    """Base class for every provider-facing failure."""


class RetryableError(PublishError):
    """Transient failure (429, 5xx, network). Safe to retry with backoff."""

    def __init__(self, msg: str, retry_after_s: float | None = None):
        super().__init__(msg)
        self.retry_after_s = retry_after_s


class FatalError(PublishError):
    """Request is wrong or forbidden (400, 403, 404). Needs human review."""

    def __init__(self, msg: str, http_status: int | None = None, payload: dict | None = None):
        super().__init__(msg)
        self.http_status = http_status
        self.payload = payload or {}


class AuthError(FatalError):
    """Token missing, invalid or expired (401, Graph error code 190)."""


class MissingPermissionError(FatalError):
    """The platform refused because the app lacks a permission.

    `permission` names it when the platform says which one (e.g. pages_read_engagement),
    so the connection step can promote it to a required scope.
    """

    def __init__(self, msg: str, permission: str | None, http_status: int | None = None,
                 payload: dict | None = None):
        super().__init__(msg, http_status, payload)
        self.permission = permission
