"""
Domain exceptions — business rule violations, not HTTP errors.

Mapped to HTTP status codes in the API exception handlers.
Routes and services raise these; handlers convert to JSON responses.
"""


class DomainError(Exception):
    """Base class for all domain-level errors."""

    def __init__(self, message: str = "A domain error occurred") -> None:
        self.message = message
        super().__init__(message)


class UserAlreadyExistsError(DomainError):
    """Raised when registering with an email that already exists."""


class InvalidCredentialsError(DomainError):
    """Raised on failed login — intentionally vague message for security."""


class InactiveUserError(DomainError):
    """Raised when a deactivated user attempts to authenticate."""


class InvalidTokenError(DomainError):
    """Raised when a JWT or refresh token is invalid or expired."""


class TokenRevokedError(DomainError):
    """Raised when a blacklisted access token or revoked refresh token is used."""


class WorkspaceNotFoundError(DomainError):
    """Raised when a workspace does not exist or is inactive."""


class WorkspaceAccessDeniedError(DomainError):
    """Raised when a user is not a member of the workspace."""


class WorkspaceSlugTakenError(DomainError):
    """Raised when a workspace slug is already in use."""


class MemberAlreadyExistsError(DomainError):
    """Raised when adding a user who is already a workspace member."""


class MemberNotFoundError(DomainError):
    """Raised when a workspace member does not exist."""


class InsufficientPermissionError(DomainError):
    """Raised when the user's workspace role lacks required permissions."""


class CannotRemoveOwnerError(DomainError):
    """Raised when attempting to remove the workspace owner."""


class ChannelNotFoundError(DomainError):
    """Raised when a channel does not exist in the workspace."""


class ChannelAccessDeniedError(DomainError):
    """Raised when a user cannot access a private channel."""


class ChannelAlreadyExistsError(DomainError):
    """Raised when a channel name already exists in the workspace."""


class MessageNotFoundError(DomainError):
    """Raised when a message does not exist in the channel."""


class BoardNotFoundError(DomainError):
    """Raised when a board does not exist in the workspace."""


class BoardListNotFoundError(DomainError):
    """Raised when a board list/column does not exist."""


class CardNotFoundError(DomainError):
    """Raised when a card does not exist on the board."""


class OptimisticLockError(DomainError):
    """Raised when a concurrent update modified the resource first."""


class DocumentNotFoundError(DomainError):
    """Raised when a document does not exist in the workspace."""


class DocumentBlockNotFoundError(DomainError):
    """Raised when a block does not exist in the document."""
