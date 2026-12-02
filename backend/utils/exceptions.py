"""
HealthScout Custom Exceptions Hierarchy
Provides robust, specific error types for resilient error handling across all layers.
"""

from typing import Optional, Dict, Any


class HealthScoutError(Exception):
    """Base exception for all HealthScout domain errors."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "error_type": self.__class__.__name__,
            "message": self.message,
            "details": self.details,
        }

    def to_result(self) -> Dict[str, Any]:
        return {
            "ok": False,
            "error_code": self.__class__.__name__,
            "user_message": self.message,
            "details": self.details,
        }


class DatabaseError(HealthScoutError):
    """Raised when a relational SQL operation or query transaction fails."""
    pass


class RecordNotFoundError(DatabaseError):
    """Raised when an entity requested from the database does not exist."""
    pass


class ScrapingError(HealthScoutError):
    """Raised when web scraping encounters network, parsing, or timeout errors."""
    pass


class GeolocationError(HealthScoutError):
    """Raised when geolocation coordinates or Haversine distance computations fail."""
    pass


class AuthenticationError(HealthScoutError):
    """Raised when credentials or session tokens are invalid or expired."""
    pass


class AuthorizationError(HealthScoutError):
    """Raised when a user lacks sufficient permission/role for an action."""
    pass


class ValidationError(HealthScoutError):
    """Raised when incoming form data or payload fails schema validation."""
    pass


class PermissionDenied(HealthScoutError):
    """Raised when an actor lacks authority for a requested action or entity."""
    pass


class SlotTaken(HealthScoutError):
    """Raised when an appointment slot has already been claimed or held."""
    pass


class DatabaseLocked(DatabaseError):
    """Raised when the SQLite database is locked after retry backoff exhaustion."""
    pass


class StorageUnavailable(HealthScoutError):
    """Raised when the primary storage volume (e.g. /Volumes/HP USB) is unreachable."""
    pass

