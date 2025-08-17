"""
Registration script for example adapters.
"""

from ..registry import register_adapter
from .sqlite_adapter import SQLiteAdapter


def register_example_adapters():
    """Register all example adapters with the global registry."""
    register_adapter("sqlite", SQLiteAdapter)


# Auto-register when module is imported
register_example_adapters()