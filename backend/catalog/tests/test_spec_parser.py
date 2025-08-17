"""
Tests for specification parser and utilities.
"""

from django.test import TestCase
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

from catalog.spec_parser import SpecificationParser
from catalog.utils import CatalogImporter, CatalogExporter, CatalogValidator
from catalog.models import SourceTable, DimensionDefinition, MetricDefinition


class SpecificationParserTest(TestCase):
    def setUp(self):
        self.valid_spec = {
            'version': '1.0.0',
            'metadata': {
                'name': 'Test Catalog',
                'description': 'Test catalog for unit tests'
            },
            'sources': [
                {
                    'name': 'users',
                    'database': 'analytics',
                    'schema': 'public',
                    'description': 'User information',
                    'columns': [
                        {'name': 'id', 'data_type': 'integer', 'nullable': False},
                        {'name': 'email', 'data_type': 'string', 'nullable': False}
                    ]
                }
            ],
            'dimensions': [
                {
                    'name': 'user_id',
                    'description': 'User identifier',
                    'data_type': 'integer',
                    'source_table': 'analytics.public.users',
                    'source_column': 'id'
                }
            ],
            'metrics': [
                {
                    'name': 'user_count',
                    'description': 'Total number of users',
                    'formula': 'COUNT(DISTINCT users.id)',
                    'data_type': 'integer',
                    'owner': 'Analytics Team'
                }
            ],
            'relationships': []
        }

    def test_valid_specification_validation(self):
        """Test that valid specifications pass validation."""
        errors = SpecificationParser.validate_specification(self.valid_spec)
        self.assertEqual(errors, [])

    def test_missing_required_fields(self):
        """Test that missing required fields are caught."""
        invalid_spec = self.valid_spec.copy()
        del invalid_spec['version']
        
        errors = SpecificationParser.validate_specification(invalid_spec)
        self.assertTrue(len(errors) > 0)
        self.assertTrue(any('version' in error for error in errors))

    def test_invalid_name_format(self):
        """Test that invalid name formats are caught."""
        invalid_spec = self.valid_spec.copy()
        invalid_spec['sources'][0]['name'] = '123invalid'  # Starts with number
        
        errors = SpecificationParser.validate_specification(invalid_spec)
        self.assertTrue(len(errors) > 0)
        self.assertTrue(any('name format' in error for error in errors))

    def test_duplicate_names(self):
        """Test that duplicate names are caught."""
        invalid_spec = self.valid_spec.copy()
        # Add duplicate source
        invalid_spec['sources'].append(invalid_spec['sources'][0].copy())
        
        errors = SpecificationParser.validate_specification(invalid_spec)
        self.assertTrue(len(errors) > 0)
        self.assertTrue(any('unique' in error for error in errors))

    def test_invalid_references(self):
        """Test that invalid references are caught."""
        invalid_spec = self.valid_spec.copy()
        # Reference non-existent table
        invalid_spec['dimensions'][0]['source_table'] = 'nonexistent.table'
        
        errors = SpecificationParser.validate_specification(invalid_spec)
        self.assertTrue(len(errors) > 0)
        self.assertTrue(any('unknown source table' in error for error in errors))

    def test_yaml_parsing(self):
        """Test YAML parsing functionality."""
        yaml_content = """
version: "1.0.0"
metadata:
  name: "Test Catalog"
  description: "Test"
sources: []
dimensions: []
metrics: []
relationships: []
"""
        result = SpecificationParser.parse_yaml(yaml_content)
        self.assertEqual(result['version'], '1.0.0')
        self.assertEqual(result['metadata']['name'], 'Test Catalog')

    def test_json_parsing(self):
        """Test JSON parsing functionality."""
        json_content = '{"version": "1.0.0", "metadata": {"name": "Test"}, "sources": [], "dimensions": [], "metrics": [], "relationships": []}'
        result = SpecificationParser.parse_json(json_content)
        self.assertEqual(result['version'], '1.0.0')

    def test_invalid_yaml(self):
        """Test that invalid YAML raises ValidationError."""
        invalid_yaml = "invalid: yaml: content: ["
        
        with self.assertRaises(ValidationError):
            SpecificationParser.parse_yaml(invalid_yaml)

    def test_invalid_json(self):
        """Test that invalid JSON raises ValidationError."""
        invalid_json = '{"invalid": json content'
        
        with self.assertRaises(ValidationError):
            SpecificationParser.parse_json(invalid_json)


class CatalogImporterTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testuser', password='testpass')
        self.importer = CatalogImporter(self.user)
        
        self.valid_spec = {
            'version': '1.0.0',
            'metadata': {
                'name': 'Test Catalog',
                'description': 'Test catalog for unit tests'
            },
            'sources': [
                {
                    'name': 'users',
                    'database': 'analytics',
                    'schema': 'public',
                    'description': 'User information',
                    'columns': [
                        {'name': 'id', 'data_type': 'integer', 'nullable': False},
                        {'name': 'email', 'data_type': 'string', 'nullable': False}
                    ]
                }
            ],
            'dimensions': [
                {
                    'name': 'user_id',
                    'description': 'User identifier',
                    'data_type': 'integer',
                    'source_table': 'analytics.public.users',
                    'source_column': 'id'
                }
            ],
            'metrics': [
                {
                    'name': 'user_count',
                    'description': 'Total number of users',
                    'formula': 'COUNT(DISTINCT users.id)',
                    'data_type': 'integer',
                    'owner': 'Analytics Team',
                    'dimensions': ['user_id']
                }
            ],
            'relationships': []
        }

    def test_successful_import(self):
        """Test successful import of a valid specification."""
        result = self.importer.import_specification(self.valid_spec)
        
        self.assertTrue(result['success'])
        self.assertEqual(result['imported']['sources'], 1)
        self.assertEqual(result['imported']['dimensions'], 1)
        self.assertEqual(result['imported']['metrics'], 1)
        self.assertEqual(result['imported']['relationships'], 0)
        
        # Verify data was actually imported
        self.assertEqual(SourceTable.objects.count(), 1)
        self.assertEqual(DimensionDefinition.objects.count(), 1)
        self.assertEqual(MetricDefinition.objects.count(), 1)

    def test_import_invalid_specification(self):
        """Test that invalid specifications are rejected."""
        invalid_spec = self.valid_spec.copy()
        del invalid_spec['version']  # Make it invalid
        
        result = self.importer.import_specification(invalid_spec)
        
        self.assertFalse(result['success'])
        self.assertTrue(len(result['errors']) > 0)
        
        # Verify no data was imported
        self.assertEqual(SourceTable.objects.count(), 0)


class CatalogExporterTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testuser', password='testpass')
        
        # Create test data
        self.source_table = SourceTable.objects.create(
            name='users',
            database='analytics',
            schema='public',
            description='User information',
            columns_spec={
                'columns': [
                    {'name': 'id', 'data_type': 'integer', 'nullable': False}
                ]
            },
            created_by=self.user,
            updated_by=self.user
        )
        
        self.dimension = DimensionDefinition.objects.create(
            name='user_id',
            description='User identifier',
            data_type='integer',
            source_table=self.source_table,
            source_column='id',
            created_by=self.user,
            updated_by=self.user
        )

    def test_export_current_catalog(self):
        """Test exporting the current catalog state."""
        result = CatalogExporter.export_current_catalog()
        
        self.assertIn('version', result)
        self.assertIn('metadata', result)
        self.assertIn('sources', result)
        self.assertIn('dimensions', result)
        self.assertIn('metrics', result)
        self.assertIn('relationships', result)
        
        # Verify exported data
        self.assertEqual(len(result['sources']), 1)
        self.assertEqual(len(result['dimensions']), 1)
        self.assertEqual(result['sources'][0]['name'], 'users')
        self.assertEqual(result['dimensions'][0]['name'], 'user_id')


class CatalogValidatorTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testuser', password='testpass')

    def test_validate_empty_catalog(self):
        """Test validation of an empty catalog."""
        result = CatalogValidator.validate_catalog_integrity()
        
        self.assertTrue(result['is_valid'])
        self.assertEqual(len(result['errors']), 0)
        self.assertEqual(result['summary']['sources_count'], 0)

    def test_validate_catalog_with_data(self):
        """Test validation of a catalog with valid data."""
        # Create test data
        source_table = SourceTable.objects.create(
            name='users',
            database='analytics',
            schema='public',
            columns_spec={
                'columns': [
                    {'name': 'id', 'data_type': 'integer', 'nullable': False}
                ]
            },
            created_by=self.user,
            updated_by=self.user
        )
        
        DimensionDefinition.objects.create(
            name='user_id',
            description='User identifier',
            data_type='integer',
            source_table=source_table,
            source_column='id',
            created_by=self.user,
            updated_by=self.user
        )
        
        result = CatalogValidator.validate_catalog_integrity()
        
        self.assertTrue(result['is_valid'])
        self.assertEqual(result['summary']['sources_count'], 1)
        self.assertEqual(result['summary']['dimensions_count'], 1)