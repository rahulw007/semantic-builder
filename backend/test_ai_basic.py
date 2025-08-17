#!/usr/bin/env python
"""
Basic test script for AI service without database dependencies.
"""

import os
import sys
import django
from unittest.mock import Mock, patch

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'semantic_platform.settings')
django.setup()

from ai_service.services import CatalogContext, QueryIntent


def test_catalog_context():
    """Test CatalogContext dataclass."""
    print("Testing CatalogContext...")
    
    context = CatalogContext(
        metrics=[{'name': 'test_metric', 'description': 'Test metric'}],
        dimensions=[{'name': 'test_dim', 'description': 'Test dimension'}],
        tables=[{'name': 'test_table', 'columns': ['id', 'name']}],
        relationships=[],
        common_patterns=['test pattern']
    )
    
    assert len(context.metrics) == 1
    assert context.metrics[0]['name'] == 'test_metric'
    print("✓ CatalogContext works correctly")


def test_query_intent():
    """Test QueryIntent dataclass."""
    print("Testing QueryIntent...")
    
    intent = QueryIntent(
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
    
    assert intent.query_type == 'metric_query'
    assert intent.confidence == 0.9
    assert intent.metrics == ['sales']
    print("✓ QueryIntent works correctly")


@patch('ai_service.services.openai.OpenAI')
def test_ai_service_init(mock_openai):
    """Test AIService initialization."""
    print("Testing AIService initialization...")
    
    from ai_service.services import AIService
    
    # Mock OpenAI client
    mock_client = Mock()
    mock_openai.return_value = mock_client
    
    ai_service = AIService()
    
    assert ai_service.client == mock_client
    assert ai_service.model_name == 'gpt-4'  # Default from settings
    print("✓ AIService initializes correctly")


def main():
    """Run all tests."""
    print("Running basic AI service tests...")
    print("=" * 50)
    
    try:
        test_catalog_context()
        test_query_intent()
        test_ai_service_init()
        
        print("=" * 50)
        print("✓ All basic tests passed!")
        
    except Exception as e:
        print(f"✗ Test failed: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()