"""
Demo script showing AI service capabilities.
This script demonstrates the natural language processing features.
"""

import os
import sys
import django
from unittest.mock import Mock, patch
import json

# Setup Django
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'semantic_platform.settings')
django.setup()

from ai_service.services import AIService, CatalogContext


def create_mock_catalog_context():
    """Create a mock catalog context for demonstration."""
    return CatalogContext(
        metrics=[
            {
                'name': 'total_revenue',
                'description': 'Total revenue from all sales',
                'formula': 'SUM(orders.total_amount)',
                'data_type': 'float',
                'dimensions': ['order_date', 'customer_segment'],
                'tags': ['revenue', 'financial'],
                'business_context': 'Key metric for business performance'
            },
            {
                'name': 'customer_count',
                'description': 'Total number of unique customers',
                'formula': 'COUNT(DISTINCT customers.id)',
                'data_type': 'integer',
                'dimensions': ['signup_date', 'customer_segment'],
                'tags': ['customers', 'growth'],
                'business_context': 'Tracks customer base growth'
            }
        ],
        dimensions=[
            {
                'name': 'order_date',
                'description': 'Date when order was placed',
                'data_type': 'date',
                'source_table': 'orders',
                'source_column': 'order_date',
                'tags': ['time', 'date']
            },
            {
                'name': 'customer_segment',
                'description': 'Customer segmentation category',
                'data_type': 'string',
                'source_table': 'customers',
                'source_column': 'segment',
                'tags': ['customer', 'category']
            }
        ],
        tables=[
            {
                'name': 'orders',
                'description': 'Order transactions',
                'columns': ['id', 'customer_id', 'total_amount', 'order_date', 'status'],
                'full_spec': {
                    'columns': [
                        {'name': 'id', 'data_type': 'integer', 'nullable': False},
                        {'name': 'customer_id', 'data_type': 'integer', 'nullable': False},
                        {'name': 'total_amount', 'data_type': 'float', 'nullable': False},
                        {'name': 'order_date', 'data_type': 'date', 'nullable': False},
                        {'name': 'status', 'data_type': 'string', 'nullable': False}
                    ]
                }
            },
            {
                'name': 'customers',
                'description': 'Customer information',
                'columns': ['id', 'email', 'segment', 'signup_date'],
                'full_spec': {
                    'columns': [
                        {'name': 'id', 'data_type': 'integer', 'nullable': False},
                        {'name': 'email', 'data_type': 'string', 'nullable': False},
                        {'name': 'segment', 'data_type': 'string', 'nullable': True},
                        {'name': 'signup_date', 'data_type': 'date', 'nullable': False}
                    ]
                }
            }
        ],
        relationships=[
            {
                'type': 'one_to_many',
                'source_table': 'customers',
                'target_table': 'orders',
                'join_keys': [{'source_column': 'id', 'target_column': 'customer_id'}],
                'description': 'Customers can have multiple orders'
            }
        ],
        common_patterns=[
            'show me total revenue',
            'what is the customer count',
            'revenue by date',
            'top customers by orders'
        ]
    )


def demo_query_interpretation():
    """Demonstrate natural language query interpretation."""
    print("\n" + "="*60)
    print("DEMO: Natural Language Query Interpretation")
    print("="*60)
    
    # Mock AI service responses
    sample_queries = [
        "Show me total revenue by month",
        "What is the customer count for premium segment?",
        "How many orders were placed last quarter?",
        "Compare revenue between different customer segments"
    ]
    
    mock_responses = [
        {
            'query_type': 'metric_query',
            'confidence': 0.92,
            'entities': [
                {
                    'entity_type': 'metric',
                    'entity_name': 'total_revenue',
                    'confidence_score': 0.95,
                    'start_position': 8,
                    'end_position': 21,
                    'resolved_reference': 'metrics.total_revenue'
                },
                {
                    'entity_type': 'time_period',
                    'entity_name': 'month',
                    'confidence_score': 0.88,
                    'start_position': 25,
                    'end_position': 30,
                    'resolved_reference': 'time.month'
                }
            ],
            'metrics': ['total_revenue'],
            'dimensions': ['order_date'],
            'filters': [],
            'time_range': {'period': 'month'},
            'sql_preview': 'SELECT DATE_TRUNC(\'month\', order_date) as month, SUM(total_amount) as total_revenue FROM orders GROUP BY month',
            'clarification_needed': False,
            'clarification_questions': []
        },
        {
            'query_type': 'metric_query',
            'confidence': 0.87,
            'entities': [
                {
                    'entity_type': 'metric',
                    'entity_name': 'customer_count',
                    'confidence_score': 0.90,
                    'start_position': 12,
                    'end_position': 26,
                    'resolved_reference': 'metrics.customer_count'
                },
                {
                    'entity_type': 'filter',
                    'entity_name': 'premium segment',
                    'confidence_score': 0.85,
                    'start_position': 31,
                    'end_position': 46,
                    'resolved_reference': 'dimensions.customer_segment'
                }
            ],
            'metrics': ['customer_count'],
            'dimensions': ['customer_segment'],
            'filters': [{'column': 'customer_segment', 'operator': '=', 'value': 'premium'}],
            'time_range': None,
            'sql_preview': 'SELECT COUNT(DISTINCT customers.id) as customer_count FROM customers WHERE segment = \'premium\'',
            'clarification_needed': False,
            'clarification_questions': []
        }
    ]
    
    for i, (query, mock_response) in enumerate(zip(sample_queries[:2], mock_responses)):
        print(f"\nQuery {i+1}: \"{query}\"")
        print("-" * 40)
        print(f"Query Type: {mock_response['query_type']}")
        print(f"Confidence: {mock_response['confidence']:.1%}")
        print(f"Recognized Entities: {len(mock_response['entities'])}")
        
        for entity in mock_response['entities']:
            print(f"  - {entity['entity_type']}: {entity['entity_name']} (confidence: {entity['confidence_score']:.1%})")
        
        print(f"Metrics: {', '.join(mock_response['metrics'])}")
        print(f"Dimensions: {', '.join(mock_response['dimensions'])}")
        
        if mock_response['filters']:
            print("Filters:")
            for filter_item in mock_response['filters']:
                print(f"  - {filter_item['column']} {filter_item['operator']} {filter_item['value']}")
        
        print(f"SQL Preview:")
        print(f"  {mock_response['sql_preview']}")


def demo_join_suggestions():
    """Demonstrate join relationship suggestions."""
    print("\n" + "="*60)
    print("DEMO: Join Relationship Suggestions")
    print("="*60)
    
    tables = ['customers', 'orders', 'products']
    
    mock_suggestions = [
        {
            'source_table': 'customers',
            'target_table': 'orders',
            'suggested_joins': [
                {
                    'source_column': 'id',
                    'target_column': 'customer_id',
                    'join_type': 'inner',
                    'confidence': 0.95
                }
            ],
            'confidence_score': 0.95,
            'reasoning': 'Strong foreign key relationship detected based on column naming pattern (id -> customer_id) and data type compatibility'
        },
        {
            'source_table': 'orders',
            'target_table': 'products',
            'suggested_joins': [
                {
                    'source_column': 'product_id',
                    'target_column': 'id',
                    'join_type': 'inner',
                    'confidence': 0.88
                }
            ],
            'confidence_score': 0.88,
            'reasoning': 'Foreign key pattern identified with moderate confidence. Column names suggest product reference relationship'
        }
    ]
    
    print(f"Analyzing tables: {', '.join(tables)}")
    print(f"Found {len(mock_suggestions)} join suggestions:")
    
    for i, suggestion in enumerate(mock_suggestions):
        print(f"\nSuggestion {i+1}:")
        print(f"  {suggestion['source_table']} -> {suggestion['target_table']}")
        print(f"  Confidence: {suggestion['confidence_score']:.1%}")
        
        for join in suggestion['suggested_joins']:
            print(f"  Join: {join['source_column']} = {join['target_column']} ({join['join_type']})")
        
        print(f"  Reasoning: {suggestion['reasoning']}")


def demo_metric_generation():
    """Demonstrate AI-powered metric generation."""
    print("\n" + "="*60)
    print("DEMO: AI-Powered Metric Generation")
    print("="*60)
    
    descriptions = [
        "Calculate the average order value for each customer segment",
        "Track monthly recurring revenue from subscription customers",
        "Measure customer lifetime value based on purchase history"
    ]
    
    mock_metrics = [
        {
            'name': 'average_order_value_by_segment',
            'description': 'Average order value calculated for each customer segment',
            'formula': 'AVG(orders.total_amount)',
            'data_type': 'float',
            'suggested_dimensions': ['customer_segment', 'order_date'],
            'business_context': 'Helps identify which customer segments generate higher value per transaction, enabling targeted marketing and pricing strategies',
            'confidence_score': 0.89,
            'yaml_specification': '''metrics:
  - name: average_order_value_by_segment
    description: Average order value calculated for each customer segment
    formula: AVG(orders.total_amount)
    data_type: float
    dimensions: [customer_segment, order_date]
    owner: Analytics Team
    tags: [revenue, customer_analysis]'''
        },
        {
            'name': 'monthly_recurring_revenue',
            'description': 'Monthly recurring revenue from active subscription customers',
            'formula': 'SUM(CASE WHEN subscription_status = \'active\' THEN monthly_fee ELSE 0 END)',
            'data_type': 'float',
            'suggested_dimensions': ['month', 'subscription_tier'],
            'business_context': 'Critical SaaS metric for tracking predictable revenue streams and business growth sustainability',
            'confidence_score': 0.92,
            'yaml_specification': '''metrics:
  - name: monthly_recurring_revenue
    description: Monthly recurring revenue from active subscription customers
    formula: SUM(CASE WHEN subscription_status = 'active' THEN monthly_fee ELSE 0 END)
    data_type: float
    dimensions: [month, subscription_tier]
    owner: Finance Team
    tags: [revenue, subscription, mrr]'''
        }
    ]
    
    for i, (description, mock_metric) in enumerate(zip(descriptions[:2], mock_metrics)):
        print(f"\nRequest {i+1}: \"{description}\"")
        print("-" * 50)
        print(f"Generated Metric:")
        print(f"  Name: {mock_metric['name']}")
        print(f"  Description: {mock_metric['description']}")
        print(f"  Formula: {mock_metric['formula']}")
        print(f"  Data Type: {mock_metric['data_type']}")
        print(f"  Suggested Dimensions: {', '.join(mock_metric['suggested_dimensions'])}")
        print(f"  Confidence: {mock_metric['confidence_score']:.1%}")
        print(f"  Business Context: {mock_metric['business_context']}")


def main():
    """Run the AI service demonstration."""
    print("AI-Powered Semantic Data Platform")
    print("Natural Language Processing Demo")
    print("=" * 60)
    
    print("\nThis demo showcases the AI service capabilities:")
    print("1. Natural Language Query Interpretation")
    print("2. Join Relationship Suggestions")
    print("3. AI-Powered Metric Generation")
    
    print("\nNote: This demo uses mock responses to show expected functionality.")
    print("In production, these would be powered by OpenAI's language models.")
    
    try:
        demo_query_interpretation()
        demo_join_suggestions()
        demo_metric_generation()
        
        print("\n" + "="*60)
        print("Demo completed successfully!")
        print("The AI service layer is ready for natural language processing.")
        print("="*60)
        
    except Exception as e:
        print(f"\nDemo failed: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()