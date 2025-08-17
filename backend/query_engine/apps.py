from django.apps import AppConfig


class QueryEngineConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'query_engine'
    
    def ready(self):
        """Initialize the query engine when Django starts."""
        # Import adapters to register them
        try:
            from . import adapters
            # Auto-discovery of adapter modules could be added here
        except ImportError:
            pass
        
        # Import cache signals to register them
        try:
            from . import cache_signals
        except ImportError:
            pass