"""
Tests for the AI development assistant.
"""

import json
from unittest.mock import Mock, patch
from django.test import TestCase
from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from rest_framework import status

from catalog.models import MetricDefinition, DimensionDefinition, SourceTable
from .development_assistant import DevelopmentAssistant, JoinSuggestion, GeneratedCode, MetricSuggestion
from .services import AIService


class DevelopmentAssistantTestCase(TestCase):
    """Test cases for the development assistant."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        
        # Create test catalog data
        self.customers_table = SourceTable.objects.create(
            name='customers',
            schema='public',
            database='test_db',
            description='Customer information',
            columns_spec={
                'columns': [
                    {'name': 'id', 'data_type': 'integer', 'nullable': False, 'primary_key': True},
                    {'name': 'email', 'data_type': 'string', 'nullable': False},
                    {'name': 'segment', 'data_type': 'string', 'nullable': True},
                    {'name': 'created_at', 'data_type': 'timestamp', 'nullable': False}
                ]
            },
            created_by=self.user,
            updated_by=self.user
        )
        
        self.orders_table = SourceTable.objects.create(
            name='orders',
            schema='public',
            database='test_db',
            description='Order transactions',
            columns_spec={
                'columns': [
                    {'name': 'id', 'data_type': 'integer', 'nullable': False, 'primary_key': True},
                    {'name': 'customer_id', 'data_type': 'integer', 'nullable': False},
                    {'name': 'total_amount', 'data_type': 'float', 'nullable': False},
                    {'name': 'order_date', 'data_type': 'date', 'nullable': False}
                ]
            },
            created_by=self.user,
            updated_by=self.user
        )
        
        self.metric = MetricDefinition.objects.create(
            name='total_revenue',
            description='Total revenue from orders',
            formula='SUM(orders.total_amount)',
            data_type='float',
            owner='Finance Team',
            dimensions=['order_date'],
            created_by=self.user,
            updated_by=self.user
        )
    
    @patch('ai_service.development_assistant.openai.OpenAI')
    def test_analyze_table_relationships(self, mock_openai):
        """Test table relationship analysis."""
        # Mock OpenAI response
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps([
            {
                'source_table': 'customers',
                'target_table': 'orders',
                'join_keys': [
                    {
                        'source_column': 'id',
                        'target_column': 'customer_id',
                        'data_type_match': True,
                        'nullable_considerations': 'Foreign key is not nullable'
                    }
                ],
                'join_type': 'inner',
                'confidence': 0.95,
                'reasoning': 'Strong foreign key relationship detected',
                'sql_example': 'SELECT * FROM customers c JOIN orders o ON c.id = o.customer_id',
                'performance_notes': 'Index on customer_id recommended',
                'business_logic': 'Customers can have multiple orders',
                'potential_issues': []
            }
        ])
        mock_response.usage.prompt_tokens = 200
        mock_response.usage.completion_tokens = 150
        
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client
        
        assistant = DevelopmentAssistant()
        suggestions = assistant.analyze_table_relationships(
            tables=['customers', 'orders'],
            user=self.user
        )
        
        self.assertEqual(len(suggestions), 1)
        suggestion = suggestions[0]
        self.assertIsInstance(suggestion, JoinSuggestion)
        self.assertEqual(suggestion.source_table, 'customers')
        self.assertEqual(suggestion.target_table, 'orders')
        self.assertEqual(suggestion.confidence, 0.95)
        self.assertIn('foreign key', suggestion.reasoning.lower())
    
    @patch('ai_service.development_assistant.openai.OpenAI')
    def test_generate_sql_code(self, mock_openai):
        """Test SQL code generation."""
        # Mock OpenAI response
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps({
            'code': 'SELECT c.segment, SUM(o.total_amount) as revenue FROM customers c JOIN orders o ON c.id = o.customer_id GROUP BY c.segment',
            'explanation': 'This query calculates total revenue by customer segment',
            'dependencies': ['customers', 'orders'],
            'test_cases': [
                {
                    'description': 'Test with sample data',
                    'sample_input': 'customers and orders tables with test data',
                    'expected_output': 'revenue grouped by segment'
                }
            ],
            'confidence': 0.88,
            'best_practices': ['Use table aliases', 'Proper JOIN syntax', 'Clear column naming'],
            'performance_notes': 'Consider indexing on customer_id and segment',
            'potential_improvements': ['Add date filtering', 'Handle NULL segments']
        })
        mock_response.usage.prompt_tokens = 250
        mock_response.usage.completion_tokens = 180
        
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client
        
        assistant = DevelopmentAssistant()
        generated_code = assistant.generate_sql_code(
            description='Calculate total revenue by customer segment',
            target_engine='postgresql',
            user=self.user
        )
        
        self.assertIsInstance(generated_code, GeneratedCode)
        self.assertEqual(generated_code.code_type, 'sql')
        self.assertIn('SELECT', generated_code.code)
        self.assertIn('revenue', generated_code.explanation.lower())
        self.assertEqual(generated_code.confidence, 0.88)
        self.assertIn('customers', generated_code.dependencies)
        self.assertIn('orders', generated_code.dependencies)
    
    @patch('ai_service.development_assistant.openai.OpenAI')
    def test_generate_dbt_model(self, mock_openai):
        """Test dbt model generation."""
        # Mock OpenAI response
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps({
            'code': '''{{ config(materialized='table') }}

with customer_revenue as (
    select 
        c.id as customer_id,
        c.segment,
        sum(o.total_amount) as total_revenue
    from {{ ref('customers') }} c
    join {{ ref('orders') }} o on c.id = o.customer_id
    group by c.id, c.segment
)

select * from customer_revenue''',
            'explanation': 'dbt model that calculates customer revenue with proper dbt syntax',
            'dependencies': ['customers', 'orders'],
            'test_cases': [
                {
                    'test_type': 'not_null',
                    'column': 'customer_id',
                    'description': 'Ensure customer_id is not null'
                },
                {
                    'test_type': 'unique',
                    'column': 'customer_id',
                    'description': 'Ensure customer_id is unique'
                }
            ],
            'confidence': 0.92,
            'best_practices': ['Use CTEs', 'Proper dbt refs', 'Clear naming'],
            'documentation_yaml': 'version: 2\nmodels:\n  - name: customer_revenue\n    description: Customer revenue analysis',
            'materialization_recommendation': 'table - for better query performance'
        })
        mock_response.usage.prompt_tokens = 300
        mock_response.usage.completion_tokens = 220
        
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client
        
        assistant = DevelopmentAssistant()
        generated_code = assistant.generate_dbt_model(
            description='Create a dbt model for customer revenue analysis',
            user=self.user,
            source_tables=['customers', 'orders']
        )
        
        self.assertIsInstance(generated_code, GeneratedCode)
        self.assertEqual(generated_code.code_type, 'dbt_model')
        self.assertIn('{{ config', generated_code.code)
        self.assertIn('{{ ref(', generated_code.code)
        self.assertEqual(generated_code.confidence, 0.92)
    
    @patch('ai_service.development_assistant.openai.OpenAI')
    def test_suggest_metric_improvements(self, mock_openai):
        """Test metric improvement suggestions."""
        # Mock OpenAI response
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps([
            {
                'category': 'formula',
                'suggestion': 'Consider adding currency conversion for multi-currency support',
                'reasoning': 'Current formula assumes single currency',
                'implementation': 'Add CASE statement for currency conversion',
                'impact': 'More accurate revenue calculation',
                'priority': 'medium'
            },
            {
                'category': 'dimensions',
                'suggestion': 'Add customer_segment dimension for better analysis',
                'reasoning': 'Would enable revenue analysis by customer type',
                'implementation': 'Include customer_segment in dimensions list',
                'impact': 'Enhanced analytical capabilities',
                'priority': 'high'
            }
        ])
        
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client
        
        assistant = DevelopmentAssistant()
        suggestions = assistant.suggest_metric_improvements(
            metric_name='total_revenue',
            user=self.user
        )
        
        self.assertEqual(len(suggestions), 2)
        self.assertIn('currency conversion', suggestions[0])
        self.assertIn('customer_segment', suggestions[1])
    
    @patch('ai_service.development_assistant.openai.OpenAI')
    def test_generate_comprehensive_metric(self, mock_openai):
        """Test comprehensive metric generation."""
        # Mock OpenAI response
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps({
            'name': 'customer_lifetime_value',
            'description': 'Total value of a customer over their entire relationship',
            'formula': 'SUM(orders.total_amount) / COUNT(DISTINCT customers.id)',
            'data_type': 'float',
            'dimensions': ['customer_segment', 'acquisition_date'],
            'business_context': 'Critical metric for customer acquisition and retention strategies',
            'yaml_spec': '''metrics:
  - name: customer_lifetime_value
    description: Total value of a customer over their entire relationship
    formula: SUM(orders.total_amount) / COUNT(DISTINCT customers.id)
    data_type: float
    dimensions: [customer_segment, acquisition_date]
    owner: Marketing Team''',
            'validation_notes': ['Ensure positive values only', 'Handle division by zero'],
            'confidence': 0.87,
            'stakeholders': ['Marketing Team', 'Finance Team'],
            'use_cases': ['Customer segmentation', 'Marketing ROI analysis'],
            'calculation_notes': 'Calculated as total revenue divided by unique customers',
            'data_sources': ['orders', 'customers'],
            'update_frequency': 'daily',
            'known_limitations': ['Does not account for refunds', 'Assumes equal time periods']
        })
        mock_response.usage.prompt_tokens = 400
        mock_response.usage.completion_tokens = 300
        
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client
        
        assistant = DevelopmentAssistant()
        metric_suggestion = assistant.generate_comprehensive_metric(
            description='Calculate customer lifetime value',
            business_context='For marketing and customer analysis',
            user=self.user
        )
        
        self.assertIsInstance(metric_suggestion, MetricSuggestion)
        self.assertEqual(metric_suggestion.name, 'customer_lifetime_value')
        self.assertIn('lifetime', metric_suggestion.description.lower())
        self.assertEqual(metric_suggestion.data_type, 'float')
        self.assertIn('customer_segment', metric_suggestion.dimensions)
        self.assertEqual(metric_suggestion.confidence, 0.87)
        self.assertIn('Ensure positive values', metric_suggestion.validation_notes[0])


class DevelopmentAssistantAPITestCase(APITestCase):
    """Test cases for the development assistant API endpoints."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)
    
    @patch('ai_service.views.DevelopmentAssistant')
    def test_analyze_relationships_success(self, mock_assistant_class):
        """Test successful relationship analysis."""
        # Mock development assistant
        mock_assistant = Mock()
        mock_suggestion = JoinSuggestion(
            source_table='customers',
            target_table='orders',
            join_keys=[{'source_column': 'id', 'target_column': 'customer_id'}],
            join_type='inner',
            confidence=0.95,
            reasoning='Strong foreign key relationship',
            sql_example='SELECT * FROM customers c JOIN orders o ON c.id = o.customer_id'
        )
        mock_assistant.analyze_table_relationships.return_value = [mock_suggestion]
        mock_assistant_class.return_value = mock_assistant
        
        response = self.client.post('/api/v1/ai/analyze_relationships/', {
            'tables': ['customers', 'orders']
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['source_table'], 'customers')
        self.assertEqual(response.data[0]['target_table'], 'orders')
        self.assertEqual(response.data[0]['confidence'], 0.95)
    
    def test_analyze_relationships_insufficient_tables(self):
        """Test relationship analysis with insufficient tables."""
        response = self.client.post('/api/v1/ai/analyze_relationships/', {
            'tables': ['customers']  # Only one table
        })
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('At least 2 tables are required', response.data['error'])
    
    @patch('ai_service.views.DevelopmentAssistant')
    def test_generate_sql_success(self, mock_assistant_class):
        """Test successful SQL generation."""
        # Mock development assistant
        mock_assistant = Mock()
        mock_code = GeneratedCode(
            code='SELECT * FROM customers WHERE segment = \'premium\'',
            code_type='sql',
            explanation='Query to find premium customers',
            dependencies=['customers'],
            test_cases=[{'description': 'Test with sample data'}],
            confidence=0.9,
            best_practices=['Use proper WHERE clause']
        )
        mock_assistant.generate_sql_code.return_value = mock_code
        mock_assistant_class.return_value = mock_assistant
        
        response = self.client.post('/api/v1/ai/generate_sql/', {
            'description': 'Find all premium customers',
            'target_engine': 'postgresql'
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('SELECT', response.data['code'])
        self.assertEqual(response.data['code_type'], 'sql')
        self.assertEqual(response.data['confidence'], 0.9)
    
    def test_generate_sql_missing_description(self):
        """Test SQL generation without description."""
        response = self.client.post('/api/v1/ai/generate_sql/', {
            'target_engine': 'postgresql'
        })
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Description is required', response.data['error'])
    
    @patch('ai_service.views.DevelopmentAssistant')
    def test_generate_dbt_model_success(self, mock_assistant_class):
        """Test successful dbt model generation."""
        # Mock development assistant
        mock_assistant = Mock()
        mock_code = GeneratedCode(
            code='{{ config(materialized=\'table\') }}\n\nselect * from {{ ref(\'customers\') }}',
            code_type='dbt_model',
            explanation='Simple dbt model for customers',
            dependencies=['customers'],
            test_cases=[{'test_type': 'not_null', 'column': 'id'}],
            confidence=0.85,
            best_practices=['Use dbt refs', 'Configure materialization']
        )
        mock_assistant.generate_dbt_model.return_value = mock_code
        mock_assistant_class.return_value = mock_assistant
        
        response = self.client.post('/api/v1/ai/generate_dbt_model/', {
            'description': 'Create a customer analysis model',
            'source_tables': ['customers']
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('{{ config', response.data['code'])
        self.assertEqual(response.data['code_type'], 'dbt_model')
        self.assertEqual(response.data['confidence'], 0.85)
    
    @patch('ai_service.views.DevelopmentAssistant')
    def test_suggest_metric_improvements_success(self, mock_assistant_class):
        """Test successful metric improvement suggestions."""
        # Mock development assistant
        mock_assistant = Mock()
        mock_suggestions = [
            'Formula: Add currency conversion support',
            'Dimensions: Include customer_segment for better analysis'
        ]
        mock_assistant.suggest_metric_improvements.return_value = mock_suggestions
        mock_assistant_class.return_value = mock_assistant
        
        response = self.client.post('/api/v1/ai/suggest_metric_improvements/', {
            'metric_name': 'total_revenue'
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['metric_name'], 'total_revenue')
        self.assertEqual(len(response.data['suggestions']), 2)
        self.assertIn('currency conversion', response.data['suggestions'][0])
    
    @patch('ai_service.views.DevelopmentAssistant')
    def test_generate_comprehensive_metric_success(self, mock_assistant_class):
        """Test successful comprehensive metric generation."""
        # Mock development assistant
        mock_assistant = Mock()
        mock_metric = MetricSuggestion(
            name='customer_lifetime_value',
            description='Total customer value over time',
            formula='SUM(orders.total_amount)',
            data_type='float',
            dimensions=['customer_segment'],
            business_context='Key metric for customer analysis',
            yaml_spec='metrics:\n  - name: customer_lifetime_value',
            validation_notes=['Ensure positive values'],
            confidence=0.88
        )
        mock_assistant.generate_comprehensive_metric.return_value = mock_metric
        mock_assistant_class.return_value = mock_assistant
        
        response = self.client.post('/api/v1/ai/generate_comprehensive_metric/', {
            'description': 'Calculate customer lifetime value',
            'business_context': 'For customer analysis'
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['name'], 'customer_lifetime_value')
        self.assertEqual(response.data['data_type'], 'float')
        self.assertEqual(response.data['confidence'], 0.88)
        self.assertIn('customer_segment', response.data['dimensions'])