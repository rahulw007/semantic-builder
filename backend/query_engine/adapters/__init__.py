"""
Database engine adapter framework for multi-engine SQL compatibility.
"""

from .base import EngineAdapter, ConnectionManager, QueryResult, EngineCapabilities
from .exceptions import (
    EngineAdapterError,
    ConnectionError,
    QueryExecutionError,
    UnsupportedOperationError
)
from .registry import registry, register_adapter, get_adapter, list_engines

# Register example adapters
try:
    from .examples import register
except ImportError:
    pass

__all__ = [
    'EngineAdapter',
    'ConnectionManager', 
    'QueryResult',
    'EngineCapabilities',
    'EngineAdapterError',
    'ConnectionError',
    'QueryExecutionError',
    'UnsupportedOperationError',
    'registry',
    'register_adapter',
    'get_adapter',
    'list_engines'
]