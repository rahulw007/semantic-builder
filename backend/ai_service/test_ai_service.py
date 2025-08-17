"""
Unit tests for AI service components.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from ai_service.services import AIService, QueryInterpretationService, DevelopmentAssistantService
from ai_service.models import QueryIntent, JoinSuggestion, MetricSuggestion


@pytest.mark.django_db
class TestAIService:
    """Test cases for main AI service."""

    @pytest.fixture
    def ai_service(self):
        """Create AIService instance."""
        return AIService()

    @pytest.fixture
    def mock_openai_client(self):
        """Mock OpenAI client."""
        with patch('ai_service.services.openai.OpenAI') as mock_client:
            mock_instance = Mock()
            mock_client.return_value = mock_instance
            yield mock_instance

    def test_ai_service_initialization(self, ai_service):
        """Test AI service initialization."""
        assert ai_service is not None
        assert hasattr(ai_service, 'client')
        assert hasattr(ai_service, 'query_interpreter')
        assert hasattr(ai_service, 'development_assistant')

    @patch('ai_service.services.openai.OpenAI')
    def test_interpret_natural_language_query(self, mock_openai, ai_service):
        """Test natural language query interpretation."""
        # Mock OpenAI response
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = '''
        {
            "intent": "aggregate",
            "entities": ["revenue", "region"],
            "metrics": ["total_revenue"],
            "dimensions": ["sales_region"],
            "filters": [],
            "confidence": 0.95,
            "sql": "SELECT region, SUM(amount) as total_revenue FROM sales GROUP BY region"
        }
        '''
        
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client

        query = "Show me total revenue by region"
        catalog_context = {
            'metrics': ['total_revenue'],
            'dimensions': ['sales_region'],
            'tables': ['sales']
        }

        result = ai_service.interpret_natural_language(query, catalog_context)

        assert isinstance(result, QueryIntent)
        assert result.intent == 'aggregate'
        assert 'revenue' in result.entities
        assert 'region' in result.entities
        assert result.confidence == 0.95

    @patch('ai_service.services.openai.OpenAI')
    def test_suggest_joins(self, mock_openai, ai_service):
        """Test join relationship suggestions."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = '''
        [
            {
                "source_table": "customers",
                "target_table": "orders",
                "join_type": "one_to_many",
                "join_keys": [{"source_key": "id", "target_key": "customer_id"}],
                "confidence": 0.9,
                "reasoning": "Primary key to foreign key relationship"
            }
        ]
        '''

        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client

        tables = ['customers', 'orders']
        suggestions = ai_service.suggest_joins(tables)

        assert len(suggestions) == 1
        assert isinstance(suggestions[0], JoinSuggestion)
        assert suggestions[0].source_table == 'customers'
        assert suggestions[0].target_table == 'orders'
        assert suggestions[0].join_type == 'one_to_many'

    @patch('ai_service.services.openai.OpenAI')
    def test_generate_metric_definition(self, mock_openai, ai_service):
        """Test metric definition generation."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = '''
        {
            "name": "customer_lifetime_value",
            "description": "Total value of all orders for a customer",
            "formula": "SUM(orders.total_amount)",
            "data_type": "number",
            "dimensions": ["customer_id", "date"],
            "tags": ["customer", "revenue"],
            "reasoning": "Aggregates order amounts per customer"
        }
        '''

        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client

        description = "Calculate the total lifetime value for each customer"
        result = ai_service.generate_metric_definition(description)

        assert isinstance(result, MetricSuggestion)
        assert result.name == 'customer_lifetime_value'
        assert result.formula == 'SUM(orders.total_amount)'
        assert result.data_type == 'number'

    @patch('ai_service.services.openai.OpenAI')
    def test_explain_query_results(self, mock_openai, ai_service, mock_query_result):
        """Test query result explanation."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = '''
        The query results show revenue by region. The North region generated $100,000 
        while the South region generated $150,000, indicating that the South region 
        outperformed the North region by 50%.
        '''

        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client

        explanation = ai_service.explain_query_results(mock_query_result['data'])

        assert isinstance(explanation, str)
        assert 'North region' in explanation
        assert 'South region' in explanation
        assert '$100,000' in explanation

    def test_handle_ai_service_error(self, ai_service):
        """Test AI service error handling."""
        with patch.object(ai_service, 'client') as mock_client:
            mock_client.chat.completions.create.side_effect = Exception("API Error")

            # Should handle errors gracefully
            result = ai_service.interpret_natural_language("test query", {})
            
            # Should return a default/error response
            assert result is not None
            assert hasattr(result, 'confidence')
            assert result.confidence < 0.5  # Low confidence for errors

    def test_validate_ai_response_format(self, ai_service):
        """Test AI response format validation."""
        # Valid JSON response
        valid_response = '{"intent": "aggregate", "confidence": 0.9}'
        assert ai_service._validate_json_response(valid_response) is True

        # Invalid JSON response
        invalid_response = '{"intent": "aggregate", "confidence":}'
        assert ai_service._validate_json_response(invalid_response) is False

        # Non-JSON response
        non_json_response = 'This is not JSON'
        assert ai_service._validate_json_response(non_json_response) is False


@pytest.mark.django_db
class TestQueryInterpretationService:
    """Test cases for query interpretation service."""

    @pytest.fixture
    def interpretation_service(self):
        """Create QueryInterpretationService instance."""
        return QueryInterpretationService()

    def test_extract_entities_from_query(self, interpretation_service):
        """Test entity extraction from natural language query."""
        query = "Show me total revenue and profit by region and date"
        catalog_context = {
            'metrics': ['total_revenue', 'profit'],
            'dimensions': ['region', 'date'],
            'tables': ['sales']
        }

        entities = interpretation_service.extract_entities(query, catalog_context)

        assert 'revenue' in entities
        assert 'profit' in entities
        assert 'region' in entities
        assert 'date' in entities

    def test_determine_query_intent(self, interpretation_service):
        """Test query intent determination."""
        # Aggregation query
        agg_query = "Show me total sales by region"
        assert interpretation_service.determine_intent(agg_query) == 'aggregate'

        # Filter query
        filter_query = "Show me sales where region is North"
        assert interpretation_service.determine_intent(filter_query) == 'filter'

        # Comparison query
        comp_query = "Compare sales between North and South regions"
        assert interpretation_service.determine_intent(comp_query) == 'compare'

        # Trend query
        trend_query = "Show me sales trend over time"
        assert interpretation_service.determine_intent(trend_query) == 'trend'

    def test_parse_filters_from_query(self, interpretation_service):
        """Test filter parsing from natural language."""
        query = "Show me sales where region is North and amount > 1000"
        
        filters = interpretation_service.parse_filters(query)

        assert len(filters) >= 1
        # Should identify region and amount filters

    def test_map_to_catalog_entities(self, interpretation_service):
        """Test mapping natural language to catalog entities."""
        query_terms = ['revenue', 'sales', 'region', 'location']
        catalog_context = {
            'metrics': ['total_revenue', 'sales_amount'],
            'dimensions': ['sales_region', 'customer_location'],
            'tables': ['sales', 'customers']
        }

        mappings = interpretation_service.map_to_catalog(query_terms, catalog_context)

        assert 'revenue' in mappings
        assert mappings['revenue'] == 'total_revenue'
        assert 'region' in mappings
        assert mappings['region'] == 'sales_region'

    def test_calculate_interpretation_confidence(self, interpretation_service):
        """Test confidence calculation for interpretations."""
        # High confidence scenario
        high_conf_query = "Show me total_revenue by sales_region"
        high_conf_context = {
            'metrics': ['total_revenue'],
            'dimensions': ['sales_region']
        }
        
        high_confidence = interpretation_service.calculate_confidence(
            high_conf_query, high_conf_context
        )
        assert high_confidence > 0.8

        # Low confidence scenario
        low_conf_query = "Show me some data"
        low_conf_context = {
            'metrics': ['total_revenue'],
            'dimensions': ['sales_region']
        }
        
        low_confidence = interpretation_service.calculate_confidence(
            low_conf_query, low_conf_context
        )
        assert low_confidence < 0.5


@pytest.mark.django_db
class TestDevelopmentAssistantService:
    """Test cases for development assistant service."""

    @pytest.fixture
    def dev_assistant(self):
        """Create DevelopmentAssistantService instance."""
        return DevelopmentAssistantService()

    @patch('ai_service.services.openai.OpenAI')
    def test_generate_sql_from_description(self, mock_openai, dev_assistant):
        """Test SQL generation from natural language description."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = '''
        SELECT 
            region,
            SUM(amount) as total_revenue
        FROM sales 
        GROUP BY region
        ORDER BY total_revenue DESC
        '''

        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client

        description = "Get total revenue by region, ordered by revenue descending"
        schema_context = {
            'tables': {
                'sales': ['id', 'amount', 'region', 'date']
            }
        }

        sql = dev_assistant.generate_sql(description, schema_context)

        assert 'SELECT' in sql
        assert 'SUM(amount)' in sql
        assert 'GROUP BY region' in sql
        assert 'ORDER BY' in sql

    @patch('ai_service.services.openai.OpenAI')
    def test_generate_dbt_model(self, mock_openai, dev_assistant):
        """Test dbt model generation."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = '''
        {{ config(materialized='table') }}

        SELECT 
            region,
            SUM(amount) as total_revenue,
            COUNT(*) as transaction_count,
            AVG(amount) as avg_transaction_value
        FROM {{ ref('raw_sales') }}
        GROUP BY region
        '''

        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client

        description = "Create a dbt model for sales metrics by region"
        dependencies = ['raw_sales']

        dbt_model = dev_assistant.generate_dbt_model(description, dependencies)

        assert '{{ config(' in dbt_model
        assert "{{ ref('raw_sales') }}" in dbt_model
        assert 'SUM(amount)' in dbt_model

    def test_suggest_model_improvements(self, dev_assistant):
        """Test model improvement suggestions."""
        existing_model = {
            'name': 'revenue_by_region',
            'formula': 'SUM(sales.amount)',
            'dimensions': ['region']
        }

        suggestions = dev_assistant.suggest_improvements(existing_model)

        assert isinstance(suggestions, list)
        assert len(suggestions) > 0
        # Should suggest improvements like adding time dimensions, filters, etc.

    def test_validate_generated_code(self, dev_assistant):
        """Test validation of AI-generated code."""
        # Valid SQL
        valid_sql = "SELECT region, SUM(amount) FROM sales GROUP BY region"
        assert dev_assistant.validate_sql(valid_sql) is True

        # Invalid SQL
        invalid_sql = "SELCT region FORM sales"
        assert dev_assistant.validate_sql(invalid_sql) is False

    def test_explain_code_functionality(self, dev_assistant):
        """Test code explanation functionality."""
        sql_code = """
        SELECT 
            region,
            SUM(amount) as total_revenue,
            COUNT(*) as transaction_count
        FROM sales 
        WHERE date >= '2023-01-01'
        GROUP BY region
        HAVING SUM(amount) > 10000
        ORDER BY total_revenue DESC
        """

        explanation = dev_assistant.explain_code(sql_code)

        assert isinstance(explanation, str)
        assert len(explanation) > 0
        # Should explain the query functionality

    @patch('ai_service.services.openai.OpenAI')
    def test_generate_test_cases(self, mock_openai, dev_assistant):
        """Test test case generation for models."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = '''
        [
            {
                "description": "Test basic aggregation",
                "input_data": [
                    {"region": "North", "amount": 100},
                    {"region": "North", "amount": 200}
                ],
                "expected_output": [
                    {"region": "North", "total_revenue": 300}
                ]
            }
        ]
        '''

        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client

        model_definition = {
            'name': 'revenue_by_region',
            'formula': 'SUM(sales.amount)',
            'dimensions': ['region']
        }

        test_cases = dev_assistant.generate_test_cases(model_definition)

        assert isinstance(test_cases, list)
        assert len(test_cases) > 0
        assert 'description' in test_cases[0]
        assert 'input_data' in test_cases[0]
        assert 'expected_output' in test_cases[0]