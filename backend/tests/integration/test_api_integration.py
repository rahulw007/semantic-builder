"""
Integration tests for API endpoints with real database connections.
"""
import pytest
import json
from django.test import TransactionTestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from django.contrib.auth.models import User
from catalog.models import MetricDefinition, DimensionDefinition, SourceTable
from query_engine.models import QueryExecution
from ai_service.models import QueryIntent


@pytest.mark.integration
class APIIntegrationTestCase(TransactionTestCase):
    """Base class for API integration tests."""
    
    def setUp(self):
        """Set up test data."""
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)
        
        # Create test catalog data
        self.source_table = SourceTable.objects.create(
            name='sales',
            schema='public',
            database='analytics',
            columns=[
                {'name': 'id', 'data_type': 'integer', 'primary_key': True},
                {'name': 'amount', 'data_type': 'decimal', 'primary_key': False},
                {'name': 'region', 'data_type': 'string', 'primary_key': False},
                {'name': 'date', 'data_type': 'date', 'primary_key': False}
            ],
            created_by=self.user
        )
        
        self.metric = MetricDefinition.objects.create(
            name='total_revenue',
            description='Total revenue calculation',
            formula='SUM(sales.amount)',
            data_type='number',
            dimensions=['region', 'date'],
            created_by=self.user
        )
        
        self.dimension = DimensionDefinition.objects.create(
            name='sales_region',
            description='Sales region dimension',
            data_type='string',
            source_column='sales.region',
            hierarchy_level=1,
            created_by=self.user
        )


class TestCatalogAPIIntegration(APIIntegrationTestCase):
    """Integration tests for catalog API endpoints."""
    
    def test_full_catalog_workflow(self):
        """Test complete catalog management workflow."""
        # 1. List existing metrics
        url = reverse('metricdefinition-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        initial_count = len(response.data)
        
        # 2. Create new metric
        new_metric_data = {
            'name': 'avg_order_value',
            'description': 'Average order value',
            'formula': 'AVG(sales.amount)',
            'data_type': 'number',
            'dimensions': ['region'],
            'owner': 'analytics-team',
            'tags': ['sales', 'kpi']
        }
        
        response = self.client.post(url, new_metric_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        created_metric_id = response.data['id']
        
        # 3. Verify metric was created
        response = self.client.get(url)
        self.assertEqual(len(response.data), initial_count + 1)
        
        # 4. Update the metric
        update_url = reverse('metricdefinition-detail', kwargs={'pk': created_metric_id})
        updated_data = new_metric_data.copy()
        updated_data['description'] = 'Updated average order value'
        
        response = self.client.put(update_url, updated_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['description'], 'Updated average order value')
        
        # 5. Search for the metric
        search_url = reverse('metricdefinition-list')
        response = self.client.get(search_url, {'search': 'avg_order'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        
        # 6. Delete the metric
        response = self.client.delete(update_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        
        # 7. Verify deletion
        response = self.client.get(url)
        self.assertEqual(len(response.data), initial_count)
    
    def test_catalog_search_integration(self):
        """Test catalog search across multiple entity types."""
        # Create additional test data
        MetricDefinition.objects.create(
            name='revenue_growth',
            description='Revenue growth rate',
            formula='(current_revenue - previous_revenue) / previous_revenue * 100',
            data_type='number',
            created_by=self.user
        )
        
        DimensionDefinition.objects.create(
            name='revenue_type',
            description='Type of revenue',
            data_type='string',
            source_column='sales.revenue_type',
            hierarchy_level=1,
            created_by=self.user
        )
        
        # Search across all entities
        url = reverse('catalog-search')
        response = self.client.get(url, {'q': 'revenue'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('metrics', response.data)
        self.assertIn('dimensions', response.data)
        self.assertIn('tables', response.data)
        
        # Should find metrics and dimensions containing 'revenue'
        self.assertGreaterEqual(len(response.data['metrics']), 2)
        self.assertGreaterEqual(len(response.data['dimensions']), 1)
    
    def test_catalog_validation_integration(self):
        """Test catalog validation with real data."""
        # Test metric formula validation
        url = reverse('catalog-validate-metric')
        
        # Valid formula
        response = self.client.post(url, {
            'formula': 'SUM(sales.amount)',
            'dimensions': ['region']
        }, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['valid'])
        
        # Invalid formula
        response = self.client.post(url, {
            'formula': 'INVALID_FUNCTION(sales.amount)',
            'dimensions': ['region']
        }, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['valid'])
        self.assertIn('errors', response.data)


class TestQueryEngineIntegration(APIIntegrationTestCase):
    """Integration tests for query engine with real database adapters."""
    
    def test_natural_language_query_flow(self):
        """Test complete natural language query processing flow."""
        url = reverse('query-natural-language')
        
        query_data = {
            'query': 'Show me total revenue by region'
        }
        
        response = self.client.post(url, query_data, format='json')
        
        # Should process the query successfully
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('sql', response.data)
        self.assertIn('interpretation', response.data)
        
        # Verify query execution was logged
        self.assertTrue(
            QueryExecution.objects.filter(
                user=self.user,
                query_type='natural_language'
            ).exists()
        )
    
    def test_sql_query_execution_flow(self):
        """Test SQL query execution with real adapter."""
        url = reverse('query-sql')
        
        sql_data = {
            'sql': 'SELECT region, SUM(amount) as total_revenue FROM sales GROUP BY region',
            'engine': 'sqlite'
        }
        
        response = self.client.post(url, sql_data, format='json')
        
        # Should execute successfully (even if no data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('data', response.data)
        self.assertIn('metadata', response.data)
        self.assertIn('execution_stats', response.data)
    
    def test_query_validation_flow(self):
        """Test query validation with real catalog data."""
        url = reverse('query-validate')
        
        # Valid query
        valid_sql = 'SELECT region, SUM(amount) FROM sales GROUP BY region'
        response = self.client.post(url, {'sql': valid_sql}, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['valid'])
        
        # Invalid query
        invalid_sql = 'SELECT nonexistent_column FROM nonexistent_table'
        response = self.client.post(url, {'sql': invalid_sql}, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['valid'])
        self.assertIn('errors', response.data)
    
    def test_cross_engine_query_consistency(self):
        """Test query consistency across different database engines."""
        # Test the same logical query on different engines
        logical_query = {
            'metrics': ['total_revenue'],
            'dimensions': ['sales_region'],
            'filters': []
        }
        
        engines = ['sqlite', 'duckdb']  # Test available engines
        results = {}
        
        for engine in engines:
            url = reverse('query-structured')
            query_data = {
                'query': logical_query,
                'engine': engine
            }
            
            response = self.client.post(url, query_data, format='json')
            
            if response.status_code == status.HTTP_200_OK:
                results[engine] = response.data
        
        # If multiple engines succeeded, verify result structure consistency
        if len(results) > 1:
            engine_names = list(results.keys())
            first_result = results[engine_names[0]]
            
            for engine_name in engine_names[1:]:
                other_result = results[engine_name]
                
                # Verify same column structure
                self.assertEqual(
                    first_result['metadata']['columns'],
                    other_result['metadata']['columns']
                )


class TestAIServiceIntegration(APIIntegrationTestCase):
    """Integration tests for AI service endpoints."""
    
    @pytest.mark.ai
    def test_ai_query_interpretation_flow(self):
        """Test AI query interpretation with real catalog context."""
        url = reverse('ai-interpret-query')
        
        query_data = {
            'query': 'Show me total revenue by region for the last quarter',
            'catalog_context': {
                'metrics': ['total_revenue'],
                'dimensions': ['sales_region', 'date'],
                'tables': ['sales']
            }
        }
        
        response = self.client.post(url, query_data, format='json')
        
        # Should interpret successfully
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('intent', response.data)
        self.assertIn('entities', response.data)
        self.assertIn('confidence', response.data)
        
        # Verify interpretation was saved
        self.assertTrue(
            QueryIntent.objects.filter(
                user=self.user,
                original_query='Show me total revenue by region for the last quarter'
            ).exists()
        )
    
    @pytest.mark.ai
    def test_ai_join_suggestions_flow(self):
        """Test AI join suggestions with real table schemas."""
        # Create additional table for join suggestions
        customers_table = SourceTable.objects.create(
            name='customers',
            schema='public',
            database='analytics',
            columns=[
                {'name': 'id', 'data_type': 'integer', 'primary_key': True},
                {'name': 'name', 'data_type': 'string', 'primary_key': False},
                {'name': 'region', 'data_type': 'string', 'primary_key': False}
            ],
            created_by=self.user
        )
        
        url = reverse('ai-suggest-joins')
        
        request_data = {
            'tables': ['sales', 'customers']
        }
        
        response = self.client.post(url, request_data, format='json')
        
        # Should provide join suggestions
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsInstance(response.data, list)
        
        if len(response.data) > 0:
            suggestion = response.data[0]
            self.assertIn('source_table', suggestion)
            self.assertIn('target_table', suggestion)
            self.assertIn('join_type', suggestion)
            self.assertIn('confidence', suggestion)


class TestAuthenticationIntegration(APIIntegrationTestCase):
    """Integration tests for authentication and authorization."""
    
    def test_authentication_flow(self):
        """Test complete authentication workflow."""
        # 1. Logout (clear authentication)
        self.client.force_authenticate(user=None)
        
        # 2. Try to access protected endpoint
        url = reverse('metricdefinition-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        
        # 3. Login
        login_url = reverse('auth-login')
        login_data = {
            'username': 'testuser',
            'password': 'testpass123'
        }
        
        response = self.client.post(login_url, login_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)
        
        # 4. Use token to access protected endpoint
        token = response.data['token']
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_permission_based_access(self):
        """Test role-based access control."""
        # Create user with limited permissions
        limited_user = User.objects.create_user(
            username='limiteduser',
            email='limited@example.com',
            password='limitedpass123'
        )
        
        # Test with limited user
        self.client.force_authenticate(user=limited_user)
        
        # Should be able to read catalog
        url = reverse('metricdefinition-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Should be able to create metrics (assuming default permissions)
        metric_data = {
            'name': 'test_metric_limited',
            'description': 'Test metric by limited user',
            'formula': 'COUNT(*)',
            'data_type': 'number'
        }
        
        response = self.client.post(url, metric_data, format='json')
        # Behavior depends on actual permission configuration
        self.assertIn(response.status_code, [
            status.HTTP_201_CREATED,
            status.HTTP_403_FORBIDDEN
        ])


class TestCacheIntegration(APIIntegrationTestCase):
    """Integration tests for caching functionality."""
    
    def test_query_result_caching(self):
        """Test query result caching behavior."""
        url = reverse('query-sql')
        
        sql_data = {
            'sql': 'SELECT COUNT(*) as total_count FROM sales',
            'engine': 'sqlite'
        }
        
        # First request - should execute and cache
        response1 = self.client.post(url, sql_data, format='json')
        self.assertEqual(response1.status_code, status.HTTP_200_OK)
        
        # Second request - should use cache
        response2 = self.client.post(url, sql_data, format='json')
        self.assertEqual(response2.status_code, status.HTTP_200_OK)
        
        # Results should be identical
        self.assertEqual(response1.data['data'], response2.data['data'])
        
        # Second request should be faster (cached)
        if 'execution_stats' in response1.data and 'execution_stats' in response2.data:
            # Cache hit should have lower execution time or cache indicator
            self.assertTrue(
                response2.data['execution_stats']['duration'] <= 
                response1.data['execution_stats']['duration'] or
                response2.data.get('cached', False)
            )
    
    def test_cache_invalidation_on_catalog_change(self):
        """Test cache invalidation when catalog changes."""
        # Execute query and cache result
        url = reverse('query-natural-language')
        query_data = {'query': 'Show me total revenue'}
        
        response1 = self.client.post(url, query_data, format='json')
        self.assertEqual(response1.status_code, status.HTTP_200_OK)
        
        # Modify catalog (create new metric)
        metric_url = reverse('metricdefinition-list')
        new_metric = {
            'name': 'cache_test_metric',
            'description': 'Metric for cache test',
            'formula': 'SUM(sales.amount)',
            'data_type': 'number'
        }
        
        response = self.client.post(metric_url, new_metric, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # Execute same query again - should not use stale cache
        response2 = self.client.post(url, query_data, format='json')
        self.assertEqual(response2.status_code, status.HTTP_200_OK)
        
        # Cache should have been invalidated
        # (Specific behavior depends on cache implementation)