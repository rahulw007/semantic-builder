"""
Management command to validate catalog integrity and specifications.
"""

from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
import json
import yaml

from catalog.utils import CatalogValidator, CatalogImporter
from catalog.spec_parser import SpecificationParser


class Command(BaseCommand):
    help = 'Validate catalog integrity and specifications'

    def add_arguments(self, parser):
        parser.add_argument(
            '--file',
            type=str,
            help='Path to specification file to validate (YAML or JSON)'
        )
        parser.add_argument(
            '--format',
            type=str,
            choices=['yaml', 'json'],
            default='yaml',
            help='Format of the specification file'
        )
        parser.add_argument(
            '--check-integrity',
            action='store_true',
            help='Check integrity of current catalog in database'
        )
        parser.add_argument(
            '--import-spec',
            action='store_true',
            help='Import the specification file into the database'
        )
        parser.add_argument(
            '--user',
            type=str,
            help='Username for import operations (required for --import-spec)'
        )

    def handle(self, *args, **options):
        if options['file']:
            self.validate_specification_file(options['file'], options['format'])
            
            if options['import_spec']:
                if not options['user']:
                    raise CommandError("--user is required when using --import-spec")
                self.import_specification(options['file'], options['format'], options['user'])
        
        if options['check_integrity']:
            self.check_catalog_integrity()

    def validate_specification_file(self, file_path: str, format_type: str):
        """Validate a specification file."""
        self.stdout.write(f"Validating specification file: {file_path}")
        
        try:
            with open(file_path, 'r') as f:
                content = f.read()
            
            # Parse and validate
            spec_dict = SpecificationParser.parse_and_validate(content, format_type)
            
            self.stdout.write(
                self.style.SUCCESS(f"✓ Specification file is valid")
            )
            
            # Print summary
            summary = {
                'version': spec_dict.get('version', 'unknown'),
                'sources': len(spec_dict.get('sources', [])),
                'dimensions': len(spec_dict.get('dimensions', [])),
                'metrics': len(spec_dict.get('metrics', [])),
                'relationships': len(spec_dict.get('relationships', []))
            }
            
            self.stdout.write("Specification summary:")
            for key, value in summary.items():
                self.stdout.write(f"  {key}: {value}")
                
        except FileNotFoundError:
            raise CommandError(f"File not found: {file_path}")
        except Exception as e:
            raise CommandError(f"Validation failed: {str(e)}")

    def import_specification(self, file_path: str, format_type: str, username: str):
        """Import a specification file into the database."""
        self.stdout.write(f"Importing specification file: {file_path}")
        
        try:
            # Get user
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            raise CommandError(f"User not found: {username}")
        
        try:
            with open(file_path, 'r') as f:
                content = f.read()
            
            # Parse specification
            spec_dict = SpecificationParser.parse_and_validate(content, format_type)
            
            # Import
            importer = CatalogImporter(user)
            result = importer.import_specification(spec_dict, create_version=True)
            
            if result['success']:
                self.stdout.write(
                    self.style.SUCCESS(f"✓ Successfully imported specification")
                )
                
                imported = result['imported']
                self.stdout.write("Import summary:")
                self.stdout.write(f"  Sources: {imported['sources']}")
                self.stdout.write(f"  Dimensions: {imported['dimensions']}")
                self.stdout.write(f"  Metrics: {imported['metrics']}")
                self.stdout.write(f"  Relationships: {imported['relationships']}")
                
                if result.get('version'):
                    self.stdout.write(f"  Created version: {result['version']}")
            else:
                self.stdout.write(
                    self.style.ERROR(f"✗ Import failed:")
                )
                for error in result['errors']:
                    self.stdout.write(f"  - {error}")
                    
        except Exception as e:
            raise CommandError(f"Import failed: {str(e)}")

    def check_catalog_integrity(self):
        """Check the integrity of the current catalog."""
        self.stdout.write("Checking catalog integrity...")
        
        result = CatalogValidator.validate_catalog_integrity()
        
        if result['is_valid']:
            self.stdout.write(
                self.style.SUCCESS("✓ Catalog integrity check passed")
            )
        else:
            self.stdout.write(
                self.style.ERROR("✗ Catalog integrity check failed")
            )
        
        # Print summary
        summary = result['summary']
        self.stdout.write("Catalog summary:")
        self.stdout.write(f"  Sources: {summary['sources_count']}")
        self.stdout.write(f"  Dimensions: {summary['dimensions_count']}")
        self.stdout.write(f"  Metrics: {summary['metrics_count']}")
        self.stdout.write(f"  Relationships: {summary['relationships_count']}")
        
        # Print errors
        if result['errors']:
            self.stdout.write(self.style.ERROR("Errors found:"))
            for error in result['errors']:
                self.stdout.write(f"  - {error}")
        
        # Print warnings
        if result['warnings']:
            self.stdout.write(self.style.WARNING("Warnings:"))
            for warning in result['warnings']:
                self.stdout.write(f"  - {warning}")