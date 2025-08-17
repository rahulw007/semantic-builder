"""
Authentication app configuration.
"""
from django.apps import AppConfig


class AuthenticationConfig(AppConfig):
    """Configuration for the authentication app."""
    
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'authentication'
    verbose_name = 'Authentication and Authorization'
    
    def ready(self):
        """Initialize app when Django starts."""
        # Import signals to ensure they're registered
        try:
            from . import signals
        except ImportError:
            pass