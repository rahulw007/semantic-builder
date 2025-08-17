"""
Exception classes for database engine adapters.
"""


class EngineAdapterError(Exception):
    """Base exception for all engine adapter errors."""
    
    def __init__(self, message: str, engine: str = None, details: dict = None):
        super().__init__(message)
        self.engine = engine
        self.details = details or {}


class ConnectionError(EngineAdapterError):
    """Raised when connection to database engine fails."""
    pass


class QueryExecutionError(EngineAdapterError):
    """Raised when query execution fails on the engine."""
    
    def __init__(self, message: str, engine: str = None, sql: str = None, 
                 original_error: Exception = None, details: dict = None):
        super().__init__(message, engine, details)
        self.sql = sql
        self.original_error = original_error


class UnsupportedOperationError(EngineAdapterError):
    """Raised when an operation is not supported by the engine."""
    pass


class QueryTimeoutError(EngineAdapterError):
    """Raised when query execution times out."""
    pass


class AuthenticationError(EngineAdapterError):
    """Raised when authentication to the engine fails."""
    pass


class SchemaError(EngineAdapterError):
    """Raised when schema operations fail."""
    pass