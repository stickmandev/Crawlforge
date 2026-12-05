"""Application exception hierarchy."""


class CrawlForgeError(Exception):
    """Base exception for CrawlForge domain errors."""

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.__class__.__name__


class ConfigurationError(CrawlForgeError):
    """Raised when configuration is missing or invalid."""


class ValidationError(CrawlForgeError):
    """Raised when input fails domain validation."""


class PersistenceError(CrawlForgeError):
    """Raised when a database or storage operation fails."""


class NotFoundError(CrawlForgeError):
    """Raised when a requested resource does not exist."""
