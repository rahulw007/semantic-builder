"""
Unit tests for catalog views and API endpoints.
"""
import pytest
import json
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from django.contrib.auth.models import User
from catalog.models import MetricDefinition, DimensionDefinition, SourceTable


@pytest.mark.django_db
class TestMetricDefinitionViewSet:
    """Test cases for MetricDefinition API endpoints."""

    def test_list_metrics(self, authenticated_client, test_user, sample_metric_definition):
        """Test listing all metrics."""
        # Create test metrics
        MetricDefinition.objects.create(
            created_by=test_user,
            **sample_metric_definition
        )
        
        url = reverse('metricdefinition-list')
        response = authenticated_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1
        assert response.data[0]['name'] == sample_metric_definition['name']

    def test_create_metric(self, authenticated_client, sample_metric_definition):
        """Test creating a new metric."""
        url = reverse('metricdefinition-list')
        response = authenticated_client.post(url, sample_metric_definition, format='json')
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data['name'] == sample_metric_definition['name']
        assert MetricDefinition.objects.count() == 1

    def test_retrieve_metric(self, authenticated_client, test_user, sample_metric_definition):
        """Test retrieving a specific metric."""
        metric = MetricDefinition.objects.create(
            created_by=test_user,
            **sample_metric_definition
        )
        
        url = reverse('metricdefinition-detail', kwargs={'pk': metric.pk})
        response = authenticated_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data['name'] == sample_metric_definition['name']

    def test_update_metric(self, authenticated_client, test_user, sample_metric_definition):
        """Test updating a metric."""
        metric = MetricDefinition.objects.create(
            created_by=test_user,
            **sample_metric_definition
        )
        
        updated_data = sample_metric_definition.copy()
        updated_data['description'] = 'Updated description'
        
        url = reverse('metricdefinition-detail', kwargs={'pk': metric.pk})
        response = authenticated_client.put(url, updated_data, format='json')
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data['description'] == 'Updated description'

    def test_delete_metric(self, authenticated_client, test_user, sample_metric_definition):
        """Test deleting a metric."""
        metric = MetricDefinition.objects.create(
            created_by=test_user,
            **sample_metric_definition
        )
        
        url = reverse('metricdefinition-detail', kwargs={'pk': metric.pk})
        response = authenticated_client.delete(url)
        
        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert MetricDefinition.objects.count() == 0

    def test_unauthorized_access(self, api_client, sample_metric_definition):
        """Test that unauthorized users cannot access metrics."""
        url = reverse('metricdefinition-list')
        response = api_client.get(url)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_search_metrics(self, authenticated_client, test_user):
        """Test searching metrics by name and description."""
        # Create test metrics
        MetricDefinition.objects.create(
            name='revenue_total',
            description='Total revenue calculation',
            formula='SUM(sales.amount)',
            data_type='number',
            created_by=test_user
        )
        
        MetricDefinition.objects.create(
            name='profit_margin',
            description='Profit margin percentage',
            formula='(revenue - cost) / revenue * 100',
            data_type='number',
            created_by=test_user
        )
        
        # Search by name
        url = reverse('metricdefinition-list')
        response = authenticated_client.get(url, {'search': 'revenue'})
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 2  # Both metrics contain 'revenue'

        # Search by specific name
        response = authenticated_client.get(url, {'search': 'profit'})
        assert len(response.data) == 1
        assert response.data[0]['name'] == 'profit_margin'

    def test_filter_metrics_by_owner(self, authenticated_client, test_user):
        """Test filtering metrics by owner."""
        MetricDefinition.objects.create(
            name='metric1',
            description='Metric 1',
            formula='SUM(table.column)',
            data_type='number',
            owner='team-a',
            created_by=test_user
        )
        
        MetricDefinition.objects.create(
            name='metric2',
            description='Metric 2',
            formula='COUNT(*)',
            data_type='number',
            owner='team-b',
            created_by=test_user
        )
        
        url = reverse('metricdefinition-list')
        response = authenticated_client.get(url, {'owner': 'team-a'})
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1
        assert response.data[0]['owner'] == 'team-a'


@pytest.mark.django_db
class TestDimensionDefinitionViewSet:
    """Test cases for DimensionDefinition API endpoints."""

    def test_list_dimensions(self, authenticated_client, test_user, sample_dimension_definition):
        """Test listing all dimensions."""
        DimensionDefinition.objects.create(
            created_by=test_user,
            **sample_dimension_definition
        )
        
        url = reverse('dimensiondefinition-list')
        response = authenticated_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1
        assert response.data[0]['name'] == sample_dimension_definition['name']

    def test_create_dimension(self, authenticated_client, sample_dimension_definition):
        """Test creating a new dimension."""
        url = reverse('dimensiondefinition-list')
        response = authenticated_client.post(url, sample_dimension_definition, format='json')
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data['name'] == sample_dimension_definition['name']
        assert DimensionDefinition.objects.count() == 1

    def test_dimension_hierarchy_ordering(self, authenticated_client, test_user):
        """Test that dimensions are ordered by hierarchy level."""
        # Create dimensions with different hierarchy levels
        DimensionDefinition.objects.create(
            name='country',
            description='Country dimension',
            data_type='string',
            source_column='geo.country',
            hierarchy_level=1,
            created_by=test_user
        )
        
        DimensionDefinition.objects.create(
            name='region',
            description='Region dimension',
            data_type='string',
            source_column='geo.region',
            hierarchy_level=2,
            created_by=test_user
        )
        
        DimensionDefinition.objects.create(
            name='city',
            description='City dimension',
            data_type='string',
            source_column='geo.city',
            hierarchy_level=3,
            created_by=test_user
        )
        
        url = reverse('dimensiondefinition-list')
        response = authenticated_client.get(url, {'ordering': 'hierarchy_level'})
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 3
        assert response.data[0]['name'] == 'country'
        assert response.data[1]['name'] == 'region'
        assert response.data[2]['name'] == 'city'


@pytest.mark.django_db
class TestSourceTableViewSet:
    """Test cases for SourceTable API endpoints."""

    def test_list_source_tables(self, authenticated_client, test_user, sample_source_table):
        """Test listing all source tables."""
        SourceTable.objects.create(
            created_by=test_user,
            **sample_source_table
        )
        
        url = reverse('sourcetable-list')
        response = authenticated_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1
        assert response.data[0]['name'] == sample_source_table['name']

    def test_create_source_table(self, authenticated_client, sample_source_table):
        """Test creating a new source table."""
        url = reverse('sourcetable-list')
        response = authenticated_client.post(url, sample_source_table, format='json')
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data['name'] == sample_source_table['name']
        assert SourceTable.objects.count() == 1

    def test_source_table_columns_endpoint(self, authenticated_client, test_user, sample_source_table):
        """Test the columns endpoint for source tables."""
        table = SourceTable.objects.create(
            created_by=test_user,
            **sample_source_table
        )
        
        url = reverse('sourcetable-columns', kwargs={'pk': table.pk})
        response = authenticated_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == len(sample_source_table['columns'])
        assert response.data[0]['name'] == 'id'

    def test_filter_source_tables_by_database(self, authenticated_client, test_user):
        """Test filtering source tables by database."""
        SourceTable.objects.create(
            name='table1',
            schema='public',
            database='analytics',
            columns=[],
            created_by=test_user
        )
        
        SourceTable.objects.create(
            name='table2',
            schema='public',
            database='warehouse',
            columns=[],
            created_by=test_user
        )
        
        url = reverse('sourcetable-list')
        response = authenticated_client.get(url, {'database': 'analytics'})
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1
        assert response.data[0]['database'] == 'analytics'


@pytest.mark.django_db
class TestCatalogSearchView:
    """Test cases for catalog search functionality."""

    def test_search_across_all_entities(self, authenticated_client, test_user):
        """Test searching across metrics, dimensions, and tables."""
        # Create test data
        MetricDefinition.objects.create(
            name='revenue_metric',
            description='Revenue calculation',
            formula='SUM(sales.amount)',
            data_type='number',
            created_by=test_user
        )
        
        DimensionDefinition.objects.create(
            name='revenue_dimension',
            description='Revenue dimension',
            data_type='string',
            source_column='sales.revenue_type',
            hierarchy_level=1,
            created_by=test_user
        )
        
        SourceTable.objects.create(
            name='revenue_table',
            schema='public',
            database='analytics',
            columns=[],
            created_by=test_user
        )
        
        url = reverse('catalog-search')
        response = authenticated_client.get(url, {'q': 'revenue'})
        
        assert response.status_code == status.HTTP_200_OK
        assert 'metrics' in response.data
        assert 'dimensions' in response.data
        assert 'tables' in response.data
        assert len(response.data['metrics']) == 1
        assert len(response.data['dimensions']) == 1
        assert len(response.data['tables']) == 1

    def test_empty_search_query(self, authenticated_client):
        """Test search with empty query."""
        url = reverse('catalog-search')
        response = authenticated_client.get(url, {'q': ''})
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_search_no_results(self, authenticated_client):
        """Test search with no matching results."""
        url = reverse('catalog-search')
        response = authenticated_client.get(url, {'q': 'nonexistent'})
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data['metrics']) == 0
        assert len(response.data['dimensions']) == 0
        assert len(response.data['tables']) == 0


@pytest.mark.django_db
class TestCatalogValidationView:
    """Test cases for catalog validation functionality."""

    def test_validate_metric_formula(self, authenticated_client):
        """Test metric formula validation."""
        url = reverse('catalog-validate-metric')
        
        # Valid formula
        response = authenticated_client.post(url, {
            'formula': 'SUM(sales.amount)',
            'dimensions': ['date', 'region']
        }, format='json')
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data['valid'] is True

        # Invalid formula
        response = authenticated_client.post(url, {
            'formula': 'INVALID_FUNCTION(sales.amount)',
            'dimensions': ['date']
        }, format='json')
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data['valid'] is False
        assert 'errors' in response.data

    def test_validate_dimension_source(self, authenticated_client, test_user, sample_source_table):
        """Test dimension source column validation."""
        # Create source table
        table = SourceTable.objects.create(
            created_by=test_user,
            **sample_source_table
        )
        
        url = reverse('catalog-validate-dimension')
        
        # Valid source column
        response = authenticated_client.post(url, {
            'source_column': 'sales.region',
            'data_type': 'string'
        }, format='json')
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data['valid'] is True

        # Invalid source column
        response = authenticated_client.post(url, {
            'source_column': 'nonexistent.column',
            'data_type': 'string'
        }, format='json')
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data['valid'] is False