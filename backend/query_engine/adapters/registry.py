"""
Engine adapter registry for managing multiple database engines.
Provides centralized registration and discovery of engine adapters.
"""

import logging
from typing import Dict, List, Optional, Type
from threading import Lock

from .base import EngineAdapter, ConnectionConfig
from .exceptions import EngineAdapterError


logger = logging.getLogger(__name__)


class EngineAdapterRegistry:
    """Registry for managing database engine adapters.
    
    Provides a centralized way to register, discover, and instantiate
    engine adapters for different database systems.
    """
    
    def __init__(self):
        self._adapters: Dict[str, Type[EngineAdapter]] = {}
        self._instances: Dict[str, EngineAdapter] = {}
        self._lock = Lock()
        
    def register_adapter(self, engine_name: str, adapter_class: Type[EngineAdapter]):
        """Register an engine adapter class.
        
        Args:
            engine_name: Unique name for the engine (e.g., 'snowflake', 'duckdb')
            adapter_class: The adapter class to register
            
        Raises:
            ValueError: If engine_name is already registered
        """
        with self._lock:
            if engine_name in self._adapters:
                raise ValueError(f"Engine adapter '{engine_name}' is already registered")
                
            if not issubclass(adapter_class, EngineAdapter):
                raise ValueError(f"Adapter class must inherit from EngineAdapter")
                
            self._adapters[engine_name] = adapter_class
            logger.info(f"Registered engine adapter: {engine_name}")
    
    def unregister_adapter(self, engine_name: str):
        """Unregister an engine adapter.
        
        Args:
            engine_name: Name of the engine to unregister
        """
        with self._lock:
            if engine_name in self._adapters:
                del self._adapters[engine_name]
                
            if engine_name in self._instances:
                # Clean up existing instance
                try:
                    self._instances[engine_name].disconnect()
                except Exception as e:
                    logger.warning(f"Error disconnecting {engine_name}: {e}")
                del self._instances[engine_name]
                
            logger.info(f"Unregistered engine adapter: {engine_name}")
    
    def get_adapter(self, engine_name: str, config: ConnectionConfig) -> EngineAdapter:
        """Get an engine adapter instance.
        
        Args:
            engine_name: Name of the engine
            config: Connection configuration
            
        Returns:
            EngineAdapter: Configured adapter instance
            
        Raises:
            EngineAdapterError: If engine is not registered or instantiation fails
        """
        if engine_name not in self._adapters:
            available = list(self._adapters.keys())
            raise EngineAdapterError(
                f"Engine '{engine_name}' is not registered. "
                f"Available engines: {available}"
            )
        
        # Create a cache key based on engine name and config
        cache_key = f"{engine_name}_{hash(str(config.__dict__))}"
        
        with self._lock:
            if cache_key not in self._instances:
                try:
                    adapter_class = self._adapters[engine_name]
                    instance = adapter_class(config)
                    self._instances[cache_key] = instance
                    logger.info(f"Created new adapter instance for {engine_name}")
                except Exception as e:
                    raise EngineAdapterError(
                        f"Failed to create adapter for {engine_name}: {str(e)}",
                        engine=engine_name
                    )
            
            return self._instances[cache_key]
    
    def list_engines(self) -> List[str]:
        """List all registered engine names.
        
        Returns:
            List of registered engine names
        """
        return list(self._adapters.keys())
    
    def is_registered(self, engine_name: str) -> bool:
        """Check if an engine is registered.
        
        Args:
            engine_name: Name of the engine to check
            
        Returns:
            bool: True if engine is registered
        """
        return engine_name in self._adapters
    
    def get_adapter_class(self, engine_name: str) -> Optional[Type[EngineAdapter]]:
        """Get the adapter class for an engine.
        
        Args:
            engine_name: Name of the engine
            
        Returns:
            The adapter class or None if not registered
        """
        return self._adapters.get(engine_name)
    
    def health_check_all(self) -> Dict[str, Dict]:
        """Perform health checks on all active adapter instances.
        
        Returns:
            Dict mapping instance keys to health check results
        """
        results = {}
        
        with self._lock:
            for cache_key, adapter in self._instances.items():
                try:
                    results[cache_key] = adapter.health_check()
                except Exception as e:
                    results[cache_key] = {
                        "healthy": False,
                        "error": str(e),
                        "engine": getattr(adapter, 'engine_name', 'unknown')
                    }
        
        return results
    
    def cleanup_instances(self):
        """Clean up all adapter instances."""
        with self._lock:
            for cache_key, adapter in list(self._instances.items()):
                try:
                    adapter.disconnect()
                except Exception as e:
                    logger.warning(f"Error disconnecting adapter {cache_key}: {e}")
                    
            self._instances.clear()
            logger.info("Cleaned up all adapter instances")


# Global registry instance
registry = EngineAdapterRegistry()


def register_adapter(engine_name: str, adapter_class: Type[EngineAdapter]):
    """Convenience function to register an adapter with the global registry."""
    registry.register_adapter(engine_name, adapter_class)


def get_adapter(engine_name: str, config: ConnectionConfig) -> EngineAdapter:
    """Convenience function to get an adapter from the global registry."""
    return registry.get_adapter(engine_name, config)


def list_engines() -> List[str]:
    """Convenience function to list engines from the global registry."""
    return registry.list_engines()