"""
Tests for the AI service layer.
"""

import json
from unittest.mock import Mock, patch, MagicMock
from django.test import TestCase
from django.contrib.auth.models import User
from django.conf import settings
from rest_framework.test import APITestCase
from rest_framework import status

from catalog.models import MetricDefinition, DimensionDefinition, SourceTable
from .services import AIService, ConversationManager, CatalogContext, QueryIntent
from .models import ConversationSession, AIModelUsage


class AIServiceTestCase(TestCase):
    """Test cases for the AI service."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        
        # Create test catalog data
        self.source_table = SourceTable.objects.create(
            name='test_table',
            schema='public',
            database='test_db',
            description='Test table',
            columns_spec={
                'columns': [
                    {'name': 'id', 'data_type': 'integer', 'nullable': False},
                    {'name': 'amount', 'data_type': 'float', 'nullable': False},
                    {'name': 'date', 'data_type': 'date', 'nullable': False}
                ]
            },
            created_by=self.user,
            updated_by=self.user
        )
        
        self.dimension = DimensionDefinition.objects.create(
            name='test_date',
            description='Test date dimension',
            data_type='date',
            source_table=self.source_table,
            source_column='date',
            created_by=self.user,
            updated_by=self.user
        )
        
        self.metric = MetricDefinition.objects.create(
            name='total_amount',
            description='Total amount metric',
            formula='SUM(test_table.amount)',
            data_type='float',
            owner='Test Team',
            dimensions=['test_date'],
            created_by=self.user,
            updated_by=self.user
        )
    
    @patch('ai_service.services.openai.OpenAI')
    def test_get_catalog_context(self, mock_openai):
        """Test catalog context retrieval."""
        ai_service = AIService()
        context = ai_service.get_catalog_context()
        
        self.assertIsInstance(context, CatalogContext)
        self.assertEqual(len(context.metrics), 1)
        self.assertEqual(len(context.dimensions), 1)
        self.assertEqual(len(context.tables), 1)
        
        # Check metric data
        metric_data = context.metrics[0]
        self.assertEqual(metric_data['name'], 'total_amount')
        self.assertEqual(metric_data['description'], 'Total amount metric')
        self.assertEqual(metric_data['formula'], 'SUM(test_table.amount)')
    
    @patch('ai_service.services.openai.OpenAI')
    def test_interpret_natural_language_success(self, mock_openai):
        """Test successful natural language interpretation."""
        # Mock OpenAI response
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps({
            'query_type': 'metric_query',
            'confidence': 0.9,
            'entities': [
                {
                    'entity_type': 'metric',
                    'entity_name': 'total_amount',
                    'confidence_score': 0.9,
                    'start_position': 0,
                    'end_position': 12,
                    'resolved_reference': 'metrics.total_amount'
                }
            ],
            'metrics': ['total_amount'],
            'dimensions': ['test_date'],
            'filters': [],
            'time_range': None,
            'sql_preview': 'SELECT SUM(amount) FROM test_table',
            'clarification_needed': False,
            'clarification_questions': []
        })
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50
        
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client
        
        ai_service = AIService()
        intent = ai_service.interpret_natural_language(
            query="show me total amount",
            user=self.user
        )
        
        self.assertIsInstance(intent, QueryIntent)
        self.assertEqual(intent.query_type, 'metric_query')
        self.assertEqual(intent.confidence, 0.9)
        self.assertEqual(len(intent.entities), 1)
        self.assertEqual(intent.metrics, ['total_amount'])
        self.assertEqual(intent.dimensions, ['test_date'])
        self.assertFalse(intent.clarification_needed)
    
    @patch('ai_service.services.openai.OpenAI')
    def test_suggest_joins_success(self, mock_openai):
        """Test successful join suggestions."""
        # Mock OpenAI response
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps([
            {
                'source_table': 'table1',
                'target_table': 'table2',
                'suggested_joins': [
                    {
                        'source_column': 'id',
                        'target_column': 'user_id',
                        'join_type': 'inner',
                        'confidence': 0.8
                    }
                ],
                'confidence_score': 0.8,
                'reasoning': 'Column name similarity suggests foreign key relationship'
            }
        ])
        mock_response.usage.prompt_tokens = 150
        mock_response.usage.completion_tokens = 75
        
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client
        
        ai_service = AIService()
        suggestions = ai_service.suggest_joins(
            tables=['table1', 'table2'],
            user=self.user
        )
        
        self.assertEqual(len(suggestions), 1)
        suggestion = suggestions[0]
        self.assertEqual(suggestion['source_table'], 'table1')
        self.assertEqual(suggestion['target_table'], 'table2')
        self.assertEqual(suggestion['confidence_score'], 0.8)
    
    @patch('ai_service.services.openai.OpenAI')
    def test_generate_metric_definition_success(self, mock_openai):
        """Test successful metric generation."""
        # Mock OpenAI response
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps({
            'name': 'average_order_value',
            'description': 'Average value per order',
            'formula': 'AVG(orders.total_amount)',
            'data_type': 'float',
            'suggested_dimensions': ['date', 'customer_segment'],
            'business_context': 'Measures customer spending behavior',
            'confidence_score': 0.85,
            'yaml_specification': 'metrics:\n  - name: average_order_value\n    description: Average value per order'
        })
        mock_response.usage.prompt_tokens = 200
        mock_response.usage.completion_tokens = 100
        
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client
        
        ai_service = AIService()
        metric_def = ai_service.generate_metric_definition(
            description="Calculate the average order value",
            business_context="For analyzing customer behavior",
            user=self.user
        )
        
        self.assertEqual(metric_def['name'], 'average_order_value')
        self.assertEqual(metric_def['description'], 'Average value per order')
        self.assertEqual(metric_def['formula'], 'AVG(orders.total_amount)')
        self.assertEqual(metric_def['data_type'], 'float')
        self.assertEqual(metric_def['confidence_score'], 0.85)
    
    def test_ai_usage_logging(self):
        """Test that AI usage is properly logged."""
        initial_count = AIModelUsage.objects.count()
        
        with patch('ai_service.services.openai.OpenAI') as mock_openai:
            # Mock OpenAI response
            mock_response = Mock()
            mock_response.choices = [Mock()]
            mock_response.choices[0].message.content = '{"query_type": "exploration", "confidence": 0.5}'
            mock_response.usage.prompt_tokens = 100
            mock_response.usage.completion_tokens = 50
            
            mock_client = Mock()
            mock_client.chat.completions.create.return_value = mock_response
            mock_openai.return_value = mock_client
            
            ai_service = AIService()
            ai_service.interpret_natural_language(
                query="test query",
                user=self.user
            )
        
        # Check that usage was logged
        self.assertEqual(AIModelUsage.objects.count(), initial_count + 1)
        
        usage = AIModelUsage.objects.latest('created_at')
        self.assertEqual(usage.user, self.user)
        self.assertEqual(usage.operation_type, 'query_interpretation')
        self.assertEqual(usage.input_tokens, 100)
        self.assertEqual(usage.output_tokens, 50)


class ConversationManagerTestCase(TestCase):
    """Test cases for the conversation manager."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        
        with patch('ai_service.services.openai.OpenAI'):
            self.ai_service = AIService()
            self.conversation_manager = ConversationManager(self.ai_service)
    
    def test_start_conversation(self):
        """Test starting a new conversation."""
        session = self.conversation_manager.start_conversation(
            user=self.user,
            initial_message="Hello"
        )
        
        self.assertIsInstance(session, ConversationSession)
        self.assertEqual(session.user, self.user)
        self.assertTrue(session.is_active)
        
        # Check that initial message was added
        messages = session.messages.all()
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].role, 'user')
        self.assertEqual(messages[0].content, 'Hello')
    
    def test_add_message(self):
        """Test adding messages to conversation."""
        session = self.conversation_manager.start_conversation(self.user)
        
        message = self.conversation_manager.add_message(
            session=session,
            role='assistant',
            content='How can I help you?'
        )
        
        self.assertEqual(message.session, session)
        self.assertEqual(message.role, 'assistant')
        self.assertEqual(message.content, 'How can I help you?')
    
    def test_get_conversation_history(self):
        """Test retrieving conversation history."""
        session = self.conversation_manager.start_conversation(self.user)
        
        # Add some messages
        self.conversation_manager.add_message(session, 'user', 'Message 1')
        self.conversation_manager.add_message(session, 'assistant', 'Response 1')
        self.conversation_manager.add_message(session, 'user', 'Message 2')
        
        history = self.conversation_manager.get_conversation_history(session)
        
        self.assertEqual(len(history), 3)
        self.assertEqual(history[0]['content'], 'Message 1')
        self.assertEqual(history[1]['content'], 'Response 1')
        self.assertEqual(history[2]['content'], 'Message 2')


class AIServiceAPITestCase(APITestCase):
    """Test cases for the AI service API endpoints."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)
    
    def test_interpret_query_no_api_key(self):
        """Test query interpretation without API key configured."""
        with patch.object(settings, 'OPENAI_API_KEY', None):
            response = self.client.post('/api/v1/ai/interpret_query/', {
                'query': 'show me sales data'
            })
            
            self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
            self.assertIn('AI service not configured', response.data['error'])
    
    @patch('ai_service.views.AIService')
    def test_interpret_query_success(self, mock_ai_service_class):
        """Test successful query interpretation."""
        # Mock AI service
        mock_ai_service = Mock()
        mock_intent = QueryIntent(
            query_type='metric_query',
            confidence=0.9,
            entities=[],
            metrics=['sales'],
            dimensions=['date'],
            filters=[],
            time_range=None,
            sql_preview='SELECT SUM(sales) FROM sales_table',
            clarification_needed=False,
            clarification_questions=[]
        )
        mock_ai_service.interpret_natural_language.return_value = mock_intent
        mock_ai_service_class.return_value = mock_ai_service
        
        with patch.object(settings, 'OPENAI_API_KEY', 'test-key'):
            response = self.client.post('/api/v1/ai/interpret_query/', {
                'query': 'show me sales data'
            })
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(response.data['confidence_score'], 0.9)
            self.assertEqual(response.data['suggested_metrics'], ['sales'])
            self.assertEqual(response.data['suggested_dimensions'], ['date'])
    
    @patch('ai_service.views.AIService')
    def test_suggest_joins_success(self, mock_ai_service_class):
        """Test successful join suggestions."""
        # Mock AI service
        mock_ai_service = Mock()
        mock_suggestions = [
            {
                'source_table': 'users',
                'target_table': 'orders',
                'suggested_joins': [
                    {
                        'source_column': 'id',
                        'target_column': 'user_id',
                        'join_type': 'inner',
                        'confidence': 0.9
                    }
                ],
                'confidence_score': 0.9,
                'reasoning': 'Foreign key relationship detected'
            }
        ]
        mock_ai_service.suggest_joins.return_value = mock_suggestions
        mock_ai_service_class.return_value = mock_ai_service
        
        with patch.object(settings, 'OPENAI_API_KEY', 'test-key'):
            response = self.client.post('/api/v1/ai/suggest_joins/', {
                'tables': ['users', 'orders']
            })
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(len(response.data), 1)
            self.assertEqual(response.data[0]['source_table'], 'users')
            self.assertEqual(response.data[0]['target_table'], 'orders')
    
    @patch('ai_service.views.AIService')
    def test_generate_metric_success(self, mock_ai_service_class):
        """Test successful metric generation."""
        # Mock AI service
        mock_ai_service = Mock()
        mock_metric = {
            'name': 'customer_lifetime_value',
            'description': 'Total value of a customer over their lifetime',
            'formula': 'SUM(orders.total_amount)',
            'data_type': 'float',
            'suggested_dimensions': ['customer_segment', 'acquisition_date'],
            'business_context': 'Key metric for customer analysis',
            'confidence_score': 0.85,
            'yaml_specification': 'metrics:\n  - name: customer_lifetime_value'
        }
        mock_ai_service.generate_metric_definition.return_value = mock_metric
        mock_ai_service_class.return_value = mock_ai_service
        
        with patch.object(settings, 'OPENAI_API_KEY', 'test-key'):
            response = self.client.post('/api/v1/ai/generate_metric/', {
                'description': 'Calculate customer lifetime value',
                'business_context': 'For customer segmentation analysis'
            })
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(response.data['name'], 'customer_lifetime_value')
            self.assertEqual(response.data['confidence_score'], 0.85)
    
    def test_start_conversation_success(self):
        """Test starting a conversation."""
        response = self.client.post('/api/v1/ai/start_conversation/', {
            'initial_message': 'Hello, I need help with data analysis'
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('session_id', response.data)
        self.assertEqual(response.data['messages'], [])
    
    def test_invalid_request_data(self):
        """Test API with invalid request data."""
        response = self.client.post('/api/v1/ai/interpret_query/', {
            # Missing required 'query' field
        })
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('query', response.data)