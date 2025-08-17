"""
Management command to test database engine adapters.
"""

from django.core.management.base import BaseCommand
from django.conf import settings

from query_engine.adapters.registry import registry
from query_engine.adapters.factory import factory


class Command(BaseCommand):
    help = 'Test database engine adapters'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--engine',
            type=str,
            help='Specific engine to test (optional)'
        )
        parser.add_argument(
            '--list-engines',
            action='store_true',
            help='List available engines'
        )
        parser.add_argument(
            '--health-check',
            action='store_true',
            help='Perform health checks on all engines'
        )
    
    def handle(self, *args, **options):
        if options['list_engines']:
            self.list_engines()
        elif options['health_check']:
            self.health_check()
        elif options['engine']:
            self.test_engine(options['engine'])
        else:
            self.stdout.write(
                self.style.WARNING(
                    'No action specified. Use --list-engines, --health-check, or --engine <name>'
                )
            )
    
    def list_engines(self):
        """List all available engines."""
        self.stdout.write(self.style.SUCCESS('Available Database Engines:'))
        
        engines = factory.get_available_engines()
        
        if not engines:
            self.stdout.write(self.style.WARNING('No engines registered'))
            return
        
        for engine_name, info in engines.items():
            status = "✓" if info['has_default_config'] else "✗"
            self.stdout.write(f"  {status} {engine_name}")
            self.stdout.write(f"    Class: {info['class']}")
            self.stdout.write(f"    Module: {info['module']}")
            self.stdout.write(f"    Default Config: {info['has_default_config']}")
            self.stdout.write("")
    
    def health_check(self):
        """Perform health checks on all engines."""
        self.stdout.write(self.style.SUCCESS('Engine Health Check:'))
        
        results = registry.health_check_all()
        
        if not results:
            self.stdout.write(self.style.WARNING('No active engine instances'))
            return
        
        for instance_key, health_info in results.items():
            engine_name = health_info.get('engine', 'unknown')
            is_healthy = health_info.get('healthy', False)
            
            status_style = self.style.SUCCESS if is_healthy else self.style.ERROR
            status = "HEALTHY" if is_healthy else "UNHEALTHY"
            
            self.stdout.write(status_style(f"  {engine_name}: {status}"))
            
            if 'error' in health_info:
                self.stdout.write(f"    Error: {health_info['error']}")
            
            if 'timestamp' in health_info:
                self.stdout.write(f"    Checked: {health_info['timestamp']}")
            
            self.stdout.write("")
    
    def test_engine(self, engine_name):
        """Test a specific engine."""
        self.stdout.write(
            self.style.SUCCESS(f'Testing Engine: {engine_name}')
        )
        
        try:
            # Test connection
            result = factory.test_connection(engine_name)
            
            if result['success']:
                self.stdout.write(
                    self.style.SUCCESS(f"✓ Connection successful")
                )
                self.stdout.write(f"  Engine: {result['engine']}")
                
                if 'version' in result:
                    self.stdout.write(f"  Version: {result['version']}")
                
                if 'health' in result:
                    health = result['health']
                    self.stdout.write(f"  Health: {health.get('healthy', 'unknown')}")
            else:
                self.stdout.write(
                    self.style.ERROR(f"✗ Connection failed")
                )
                self.stdout.write(f"  Error: {result.get('error', result.get('message', 'Unknown error'))}")
        
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"✗ Test failed: {str(e)}")
            )