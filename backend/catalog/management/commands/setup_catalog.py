"""
Management command to set up the catalog with initial data.
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from catalog.models import SourceTable, DimensionDefinition, MetricDefinition


class Command(BaseCommand):
    help = 'Set up the catalog with initial sample data'

    def add_arguments(self, parser):
        parser.add_argument(
            '--create-superuser',
            action='store_true',
            help='Create a superuser account',
        )

    def handle(self, *args, **options):
        if options['create_superuser']:
            self.create_superuser()
        
        self.create_sample_data()
        self.stdout.write(
            self.style.SUCCESS('Successfully set up catalog with sample data')
        )

    def create_superuser(self):
        """Create a superuser if one doesn't exist."""
        if not User.objects.filter(is_superuser=True).exists():
            User.objects.create_superuser(
                username='admin',
                email='admin@example.com',
                password='admin123'
            )
            self.stdout.write(
                self.style.SUCCESS('Created superuser: admin/admin123')
            )

    def create_sample_data(self):
        """Create sample catalog data."""
        # Create a sample user for data creation
        user, created = User.objects.get_or_create(
            username='system',
            defaults={
                'email': 'system@example.com',
                'first_name': 'System',
                'last_name': 'User'
            }
        )

        # Create sample source table
        source_table, created = SourceTable.objects.get_or_create(
            database='analytics',
            schema='public',
            name='users',
            defaults={
                'description': 'User information table',
                'columns_spec': {
                    'columns': [
                        {'name': 'id', 'data_type': 'integer', 'nullable': False},
                        {'name': 'email', 'data_type': 'string', 'nullable': False},
                        {'name': 'created_at', 'data_type': 'timestamp', 'nullable': False},
                        {'name': 'status', 'data_type': 'string', 'nullable': True}
                    ]
                },
                'created_by': user,
                'updated_by': user
            }
        )

        if created:
            self.stdout.write(f'Created sample source table: {source_table}')