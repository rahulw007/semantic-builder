"""
Unit tests for catalog models.
"""
import pytest
from django.test import TestCase
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User
from catalog.models import MetricDefinition, DimensionDefinition, SourceTable, Relationship


@pytest.mark.django_db
class TestMetricDefinition:
    """Test cases for MetricDefinition model."""

    def test_create_metric_definition(self, test_user, sample_metric_definition):
        """Test creating a metric definition."""
        metric = MetricDefinition.objects.create(
            created_by=test_user,
            **sample_metric_definition
        )
        
        assert metric.name == sample_metric_definition['name']
        assert metric.description == sample_metric_definition['description']
        assert metric.formula == sample_metric_definition['formula']
        assert metric.data_type == sample_metric_definition['data_type']
        assert metric.dimensions == sample_metric_definition['dimensions']
        assert metric.owner == sample_metric_definition['owner']
        assert metric.tags == sample_metric_definition['tags']
        assert metric.created_by == test_user
        assert metric.created_at is not None
        assert metric.updated_at is not None

    def test_metric_definition_str_representation(self, test_user, sample_metric_definition):
        """Test string representation of metric definition."""
        metric = MetricDefinition.objects.create(
            created_by=test_user,
            **sample_metric_definition
        )
        assert str(metric) == sample_metric_definition['name']

    def test_metric_definition_unique_name(self, test_user, sample_metric_definition):
        """Test that metric names must be unique."""
        MetricDefinition.objects.create(
            created_by=test_user,
            **sample_metric_definition
        )
        
        with pytest.raises(Exception):  # IntegrityError or ValidationError
            MetricDefinition.objects.create(
                created_by=test_user,
                **sample_metric_definition
            )

    def test_metric_definition_validation(self, test_user):
        """Test metric definition validation."""
        # Test invalid data type
        with pytest.raises(ValidationError):
            metric = MetricDefinition(
                name='invalid_metric',
                description='Invalid metric',
                formula='SUM(sales.amount)',
                data_type='invalid_type',
                created_by=test_user
            )
            metric.full_clean()

    def test_metric_definition_formula_validation(self, test_user):
        """Test metric formula validation."""
        # Valid formula
        metric = MetricDefinition(
            name='valid_metric',
            description='Valid metric',
            formula='SUM(sales.amount)',
            data_type='number',
            created_by=test_user
        )
        metric.full_clean()  # Should not raise

        # Invalid formula (empty)
        with pytest.raises(ValidationError):
            metric = MetricDefinition(
                name='invalid_metric',
                description='Invalid metric',
                formula='',
                data_type='number',
                created_by=test_user
            )
            metric.full_clean()


@pytest.mark.django_db
class TestDimensionDefinition:
    """Test cases for DimensionDefinition model."""

    def test_create_dimension_definition(self, test_user, sample_dimension_definition):
        """Test creating a dimension definition."""
        dimension = DimensionDefinition.objects.create(
            created_by=test_user,
            **sample_dimension_definition
        )
        
        assert dimension.name == sample_dimension_definition['name']
        assert dimension.description == sample_dimension_definition['description']
        assert dimension.data_type == sample_dimension_definition['data_type']
        assert dimension.source_column == sample_dimension_definition['source_column']
        assert dimension.hierarchy_level == sample_dimension_definition['hierarchy_level']
        assert dimension.created_by == test_user

    def test_dimension_definition_str_representation(self, test_user, sample_dimension_definition):
        """Test string representation of dimension definition."""
        dimension = DimensionDefinition.objects.create(
            created_by=test_user,
            **sample_dimension_definition
        )
        assert str(dimension) == sample_dimension_definition['name']

    def test_dimension_definition_unique_name(self, test_user, sample_dimension_definition):
        """Test that dimension names must be unique."""
        DimensionDefinition.objects.create(
            created_by=test_user,
            **sample_dimension_definition
        )
        
        with pytest.raises(Exception):  # IntegrityError or ValidationError
            DimensionDefinition.objects.create(
                created_by=test_user,
                **sample_dimension_definition
            )

    def test_dimension_hierarchy_level_validation(self, test_user):
        """Test dimension hierarchy level validation."""
        # Valid hierarchy level
        dimension = DimensionDefinition(
            name='valid_dimension',
            description='Valid dimension',
            data_type='string',
            source_column='table.column',
            hierarchy_level=1,
            created_by=test_user
        )
        dimension.full_clean()  # Should not raise

        # Invalid hierarchy level (negative)
        with pytest.raises(ValidationError):
            dimension = DimensionDefinition(
                name='invalid_dimension',
                description='Invalid dimension',
                data_type='string',
                source_column='table.column',
                hierarchy_level=-1,
                created_by=test_user
            )
            dimension.full_clean()


@pytest.mark.django_db
class TestSourceTable:
    """Test cases for SourceTable model."""

    def test_create_source_table(self, test_user, sample_source_table):
        """Test creating a source table."""
        table = SourceTable.objects.create(
            created_by=test_user,
            **sample_source_table
        )
        
        assert table.name == sample_source_table['name']
        assert table.schema == sample_source_table['schema']
        assert table.database == sample_source_table['database']
        assert table.columns == sample_source_table['columns']
        assert table.created_by == test_user

    def test_source_table_str_representation(self, test_user, sample_source_table):
        """Test string representation of source table."""
        table = SourceTable.objects.create(
            created_by=test_user,
            **sample_source_table
        )
        expected_str = f"{sample_source_table['database']}.{sample_source_table['schema']}.{sample_source_table['name']}"
        assert str(table) == expected_str

    def test_source_table_full_name_property(self, test_user, sample_source_table):
        """Test full_name property of source table."""
        table = SourceTable.objects.create(
            created_by=test_user,
            **sample_source_table
        )
        expected_full_name = f"{sample_source_table['database']}.{sample_source_table['schema']}.{sample_source_table['name']}"
        assert table.full_name == expected_full_name

    def test_source_table_get_column_by_name(self, test_user, sample_source_table):
        """Test getting column by name from source table."""
        table = SourceTable.objects.create(
            created_by=test_user,
            **sample_source_table
        )
        
        # Test existing column
        column = table.get_column_by_name('amount')
        assert column is not None
        assert column['name'] == 'amount'
        assert column['data_type'] == 'decimal'

        # Test non-existing column
        column = table.get_column_by_name('non_existing')
        assert column is None

    def test_source_table_primary_key_columns(self, test_user, sample_source_table):
        """Test getting primary key columns from source table."""
        table = SourceTable.objects.create(
            created_by=test_user,
            **sample_source_table
        )
        
        pk_columns = table.get_primary_key_columns()
        assert len(pk_columns) == 1
        assert pk_columns[0]['name'] == 'id'


@pytest.mark.django_db
class TestRelationship:
    """Test cases for Relationship model."""

    def test_create_relationship(self, test_user, sample_source_table):
        """Test creating a relationship."""
        # Create source tables
        source_table = SourceTable.objects.create(
            name='customers',
            schema='public',
            database='analytics',
            columns=[
                {'name': 'id', 'data_type': 'integer', 'primary_key': True},
                {'name': 'name', 'data_type': 'string', 'primary_key': False}
            ],
            created_by=test_user
        )
        
        target_table = SourceTable.objects.create(
            created_by=test_user,
            **sample_source_table
        )

        # Create relationship
        relationship = Relationship.objects.create(
            type='one_to_many',
            source_table=source_table,
            target_table=target_table,
            join_keys=[
                {'source_key': 'id', 'target_key': 'customer_id'}
            ],
            created_by=test_user
        )
        
        assert relationship.type == 'one_to_many'
        assert relationship.source_table == source_table
        assert relationship.target_table == target_table
        assert len(relationship.join_keys) == 1
        assert relationship.join_keys[0]['source_key'] == 'id'
        assert relationship.join_keys[0]['target_key'] == 'customer_id'

    def test_relationship_str_representation(self, test_user, sample_source_table):
        """Test string representation of relationship."""
        source_table = SourceTable.objects.create(
            name='customers',
            schema='public',
            database='analytics',
            columns=[],
            created_by=test_user
        )
        
        target_table = SourceTable.objects.create(
            created_by=test_user,
            **sample_source_table
        )

        relationship = Relationship.objects.create(
            type='one_to_many',
            source_table=source_table,
            target_table=target_table,
            join_keys=[],
            created_by=test_user
        )
        
        expected_str = f"customers -> sales (one_to_many)"
        assert str(relationship) == expected_str

    def test_relationship_validation(self, test_user, sample_source_table):
        """Test relationship validation."""
        source_table = SourceTable.objects.create(
            name='customers',
            schema='public',
            database='analytics',
            columns=[],
            created_by=test_user
        )
        
        target_table = SourceTable.objects.create(
            created_by=test_user,
            **sample_source_table
        )

        # Test invalid relationship type
        with pytest.raises(ValidationError):
            relationship = Relationship(
                type='invalid_type',
                source_table=source_table,
                target_table=target_table,
                join_keys=[],
                created_by=test_user
            )
            relationship.full_clean()

        # Test self-referencing relationship (should be allowed)
        relationship = Relationship(
            type='one_to_many',
            source_table=source_table,
            target_table=source_table,
            join_keys=[],
            created_by=test_user
        )
        relationship.full_clean()  # Should not raise