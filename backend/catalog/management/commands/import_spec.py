"""
Management command to import catalog specifications from YAML/JSON files.
"""

from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from catalog.spec_parser import SpecificationParser
from catalog.signals import CatalogVersionManager
import os


class Command(BaseCommand):
    help = 'Import catalog specification from YAML or JSON file'

    def add_arguments(self, parser):
        parser.add_argument('file_path', type=str, help='Path to the specification file')
        parser.add_argument(
            '--format',
            type=str,
            choices=['yaml', 'json'],
            help='File format (auto-detected if not specified)'
        )
        parser.add_argument(
            '--version',
            type=str,
            help='Version name for the imported specification'
        )
        parser.add_argument(
            '--user',
            type=str,
            default='system',
            help='Username to associate with the import'
        )

    def handle(self, *args, **options):
        file_path = options['file_path']
        
        # Check if file exists
        if not os.path.exists(file_path):
            raise CommandError(f'File not found: {file_path}')
        
        # Auto-detect format if not specified
        format_type = options.get('format')
        if not format_type:
            if file_path.endswith('.yaml') or file_path.endswith('.yml'):
                format_type = 'yaml'
            elif file_path.endswith('.json'):
                format_type = 'json'
            else:
                raise CommandError('Cannot auto-detect file format. Please specify --format')
        
        # Get or create user
        username = options['user']
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            user = User.objects.create_user(
                username=username,
                email=f'{username}@example.com'
            )
            self.stdout.write(f'Created user: {username}')
        
        # Generate version name if not provided
        version_name = options.get('version')
        if not version_name:
            import datetime
            version_name = f'import_{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}'
        
        try:
            # Read and parse file
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            self.stdout.write(f'Parsing {format_type.upper()} specification...')
            spec_dict = SpecificationParser.parse_and_validate(content, format_type)
            
            self.stdout.write(f'Specification is valid!')
            self.stdout.write(f'  - Sources: {len(spec_dict.get("sources", []))}')
            self.stdout.write(f'  - Dimensions: {len(spec_dict.get("dimensions", []))}')
            self.stdout.write(f'  - Metrics: {len(spec_dict.get("metrics", []))}')
            self.stdout.write(f'  - Relationships: {len(spec_dict.get("relationships", []))}')
            
            # Create catalog version
            version = CatalogVersionManager.create_version_from_current_state(
                version_name=version_name,
                description=f'Imported from {file_path}',
                user=user
            )
            
            self.stdout.write(
                self.style.SUCCESS(
                    f'Successfully imported specification as version: {version_name}'
                )
            )
            
        except Exception as e:
            raise CommandError(f'Import failed: {str(e)}')