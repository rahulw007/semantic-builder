"""
Factory for creating and configuring database engine adapters.
Provides a high-level interface for adapter creation and management.
"""

import logging
from typing import Dict, Any, Optional
from django.conf import settings

from .base import EngineAdapter, ConnectionConfig
from .registry import registry
from .exceptions import EngineAdapterError


logger = logging.getLogger(__name__)


class EngineAdapterFactory:
    """Factory for creating database engine adapters.
    
    Handles configuration loading, adapter creation, and connection management
    for different database engines.
    """
    
    def __init__(self):
        self._default_configs: Dict[str, ConnectionConfig] = {}
        self._configs_loaded = False
    
    def _load_default_configurations(self):
        """Load default configurations from Django settings."""
        if self._configs_loaded:
            return
            
        try:
            from django.conf import settings
            engine_configs = getattr(settings, 'DATABASE_ENGINES', {})
            
            for engine_name, config_dict in engine_configs.items():
                try:
                    config = ConnectionConfig(**config_dict)
                    self._default_configs[engine_name] = config
                    logger.info(f"Loaded default configuration for {engine_name}")
                except Exception as e:
                    logger.error(f"Failed to load config for {engine_name}: {e}")
                    
        except (AttributeError, ImportError):
            logger.warning("No DATABASE_ENGINES configuration found in settings")
        
        self._configs_loaded = True
    
    def create_adapter(self, 
                      engine_name: str, 
                      config: Optional[ConnectionConfig] = None,
                      **config_overrides) -> EngineAdapter:
        """Create an engine adapter with the specified configuration.
        
        Args:
            engine_name: Name of the database engine
            config: Optional connection configuration
            **config_overrides: Additional configuration parameters
            
        Returns:
            EngineAdapter: Configured adapter instance
            
        Raises:
            EngineAdapterError: If adapter creation fails
        """
        # Load configurations if not already loaded
        self._load_default_configurations()
        
        # Use provided config or default config
        if config is None:
            if engine_name in self._default_configs:
                config = self._default_configs[engine_name]
            else:
                config = ConnectionConfig()
        
        # Apply any configuration overrides
        if config_overrides:
            config_dict = config.__dict__.copy()
            config_dict.update(config_overrides)
            config = ConnectionConfig(**config_dict)
        
        try:
            adapter = registry.get_adapter(engine_name, config)
            
            # Test connection if requested
            try:
                from django.conf import settings
                if getattr(settings, 'TEST_ENGINE_CONNECTIONS', False):
                    if not adapter.connect():
                        raise EngineAdapterError(
                            f"Failed to connect to {engine_name}",
                            engine=engine_name
                        )
            except ImportError:
                # Django not available, skip connection test
                pass
            
            return adapter
            
        except Exception as e:
            logger.error(f"Failed to create adapter for {engine_name}: {e}")
            raise EngineAdapterError(
                f"Failed to create adapter for {engine_name}: {str(e)}",
                engine=engine_name
            )
    
    def create_from_connection_string(self, 
                                    engine_name: str, 
                                    connection_string: str) -> EngineAdapter:
        """Create an adapter from a connection string.
        
        Args:
            engine_name: Name of the database engine
            connection_string: Database connection string
            
        Returns:
            EngineAdapter: Configured adapter instance
        """
        config = self._parse_connection_string(connection_string)
        return self.create_adapter(engine_name, config)
    
    def _parse_connection_string(self, connection_string: str) -> ConnectionConfig:
        """Parse a connection string into a ConnectionConfig.
        
        Args:
            connection_string: Database connection string
            
        Returns:
            ConnectionConfig: Parsed configuration
        """
        # Basic parsing - can be enhanced for specific formats
        # Format: engine://username:password@host:port/database?options
        
        try:
            from urllib.parse import urlparse, parse_qs
            
            parsed = urlparse(connection_string)
            
            config = ConnectionConfig(
                host=parsed.hostname,
                port=parsed.port,
                database=parsed.path.lstrip('/') if parsed.path else '',
                username=parsed.username,
                password=parsed.password
            )
            
            # Parse query parameters as options
            if parsed.query:
                options = parse_qs(parsed.query)
                # Flatten single-value lists
                config.options = {k: v[0] if len(v) == 1 else v 
                                for k, v in options.items()}
            
            return config
            
        except Exception as e:
            logger.error(f"Failed to parse connection string: {e}")
            raise EngineAdapterError(f"Invalid connection string: {str(e)}")
    
    def get_available_engines(self) -> Dict[str, Dict[str, Any]]:
        """Get information about available engines.
        
        Returns:
            Dict mapping engine names to their information
        """
        engines = {}
        
        for engine_name in registry.list_engines():
            adapter_class = registry.get_adapter_class(engine_name)
            
            engines[engine_name] = {
                'name': engine_name,
                'class': adapter_class.__name__ if adapter_class else None,
                'has_default_config': engine_name in self._default_configs,
                'module': adapter_class.__module__ if adapter_class else None
            }
        
        return engines
    
    def test_connection(self, engine_name: str, 
                       config: Optional[ConnectionConfig] = None) -> Dict[str, Any]:
        """Test connection to a database engine.
        
        Args:
            engine_name: Name of the database engine
            config: Optional connection configuration
            
        Returns:
            Dict containing test results
        """
        try:
            adapter = self.create_adapter(engine_name, config)
            
            # Perform connection test
            start_time = logger.time() if hasattr(logger, 'time') else None
            success = adapter.connect()
            
            if success:
                # Get additional info if connected
                health_info = adapter.health_check()
                adapter.disconnect()
                
                return {
                    'success': True,
                    'engine': engine_name,
                    'version': adapter.engine_version,
                    'health': health_info,
                    'message': 'Connection successful'
                }
            else:
                return {
                    'success': False,
                    'engine': engine_name,
                    'message': 'Connection failed'
                }
                
        except Exception as e:
            return {
                'success': False,
                'engine': engine_name,
                'error': str(e),
                'message': f'Connection test failed: {str(e)}'
            }
    
    def set_default_config(self, engine_name: str, config: ConnectionConfig):
        """Set default configuration for an engine.
        
        Args:
            engine_name: Name of the database engine
            config: Default configuration to set
        """
        self._default_configs[engine_name] = config
        logger.info(f"Set default configuration for {engine_name}")
    
    def get_default_config(self, engine_name: str) -> Optional[ConnectionConfig]:
        """Get default configuration for an engine.
        
        Args:
            engine_name: Name of the database engine
            
        Returns:
            Default configuration or None if not set
        """
        return self._default_configs.get(engine_name)


# Global factory instance
factory = EngineAdapterFactory()