"""
Test script for result delivery and API generation functionality.
"""

import json
from datetime import datetime
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from enum import Enum

# Mock data structures for testing
@dataclass
class ColumnMetadata:
    name: str
    data_type: str
    nullable: bool


@dataclass
class ResultMetadata:
    columns: List[ColumnMetadata]
    row_count: int
    execution_time: float
    engine: str


@dataclass
class ExecutionStats:
    query_time: float
    planning_time: float
    execution_time: float
    rows_processed: int
    bytes_processed: int


@dataclass
class CacheInfo:
    cached: bool
    cache_key: Optional[str] = None
    cache_hit: Optional[bool] = None
    ttl: Optional[int] = None


@dataclass
class QueryResult:
    data: List[Dict[str, Any]]
    metadata: ResultMetadata
    execution_stats: ExecutionStats
    cache_info: CacheInfo


# Import the services we want to test
from query_engine.result_delivery import ResultFormatter, ResultPaginator, ResultStreamer
from query_engine.api_generator import APIGenerator, SemanticModelAPI


def create_test_query_result() -> QueryResult:
    """Create a test query result for testing."""
    return QueryResult(
        data=[
            {'id': 1, 'name': 'Product A', 'sales': 15000, 'category': 'Electronics'},
            {'id': 2, 'name': 'Product B', 'sales': 25000, 'category': 'Clothing'},
            {'id': 3, 'name': 'Product C', 'sales': 18000, 'category': 'Electronics'},
            {'id': 4, 'name': 'Product D', 'sales': 32000, 'category': 'Home'},
            {'id': 5, 'name': 'Product E', 'sales': 12000, 'category': 'Clothing'}
        ],
        metadata=ResultMetadata(
            columns=[
                ColumnMetadata('id', 'integer', False),
                ColumnMetadata('name', 'string', False),
                ColumnMetadata('sales', 'integer', False),
                ColumnMetadata('category', 'string', False)
            ],
            row_count=5,
            execution_time=0.125,
            engine='snowflake'
        ),
        execution_stats=ExecutionStats(
            query_time=0.125,
            planning_time=0.025,
            execution_time=0.100,
            rows_processed=5,
            bytes_processed=2048
        ),
        cache_info=CacheInfo(
            cached=False,
            cache_key=None,
            cache_hit=False
        )
    )


def test_result_formatter():
    """Test result formatting functionality."""
    print("Testing result formatting...")
    
    formatter = ResultFormatter()
    query_result = create_test_query_result()
    
    # Test JSON formatting
    json_output = formatter.to_json(query_result)
    print(f"JSON output length: {len(json_output)} characters")
    
    # Verify JSON is valid
    try:
        parsed_json = json.loads(json_output)
        assert 'data' in parsed_json
        assert 'metadata' in parsed_json
        assert len(parsed_json['data']) == 5
        print("✓ JSON formatting test passed")
    except Exception as e:
        print(f"✗ JSON formatting test failed: {e}")
        return False
    
    # Test CSV formatting
    csv_output = formatter.to_csv(query_result)
    lines = csv_output.strip().split('\n')
    print(f"CSV output: {len(lines)} lines")
    
    # Verify CSV structure
    if len(lines) == 6:  # Header + 5 data rows
        print("✓ CSV formatting test passed")
    else:
        print(f"✗ CSV formatting test failed: expected 6 lines, got {len(lines)}")
        return False
    
    return True


def test_result_paginator():
    """Test result pagination functionality."""
    print("\nTesting result pagination...")
    
    paginator = ResultPaginator(page_size=2)
    query_result = create_test_query_result()
    
    # Test first page
    page1 = paginator.paginate_result(query_result, page=1)
    
    if len(page1['data']) == 2:
        print("✓ First page contains correct number of items")
    else:
        print(f"✗ First page test failed: expected 2 items, got {len(page1['data'])}")
        return False
    
    # Test pagination metadata
    pagination_info = page1['pagination']
    expected_total_pages = 3  # 5 items / 2 per page = 3 pages
    
    if pagination_info['total_pages'] == expected_total_pages:
        print("✓ Pagination metadata is correct")
    else:
        print(f"✗ Pagination metadata test failed: expected {expected_total_pages} pages, got {pagination_info['total_pages']}")
        return False
    
    # Test last page
    page3 = paginator.paginate_result(query_result, page=3)
    
    if len(page3['data']) == 1:  # Last page should have 1 item
        print("✓ Last page contains correct number of items")
    else:
        print(f"✗ Last page test failed: expected 1 item, got {len(page3['data'])}")
        return False
    
    return True


def test_result_streamer():
    """Test result streaming functionality."""
    print("\nTesting result streaming...")
    
    streamer = ResultStreamer()
    query_result = create_test_query_result()
    
    # Test JSON streaming
    json_chunks = list(streamer.stream_json(query_result))
    json_output = ''.join(json_chunks)
    
    try:
        parsed_json = json.loads(json_output)
        if 'data' in parsed_json and len(parsed_json['data']) == 5:
            print("✓ JSON streaming test passed")
        else:
            print("✗ JSON streaming test failed: invalid structure")
            return False
    except Exception as e:
        print(f"✗ JSON streaming test failed: {e}")
        return False
    
    # Test CSV streaming
    csv_chunks = list(streamer.stream_csv(query_result))
    csv_output = ''.join(csv_chunks)
    lines = csv_output.strip().split('\n')
    
    if len(lines) == 6:  # Header + 5 data rows
        print("✓ CSV streaming test passed")
    else:
        print(f"✗ CSV streaming test failed: expected 6 lines, got {len(lines)}")
        return False
    
    return True


def test_api_generator():
    """Test API generation functionality."""
    print("\nTesting API generation...")
    
    # Create test model definition
    model_definition = {
        'name': 'sales_model',
        'description': 'Sales analytics model',
        'metrics': {
            'total_sales': {
                'description': 'Total sales amount',
                'type': 'number',
                'formula': 'SUM(sales_amount)'
            },
            'avg_sales': {
                'description': 'Average sales amount',
                'type': 'number',
                'formula': 'AVG(sales_amount)'
            }
        },
        'dimensions': {
            'product_category': {
                'description': 'Product category',
                'type': 'string',
                'source': 'products.category'
            },
            'sales_date': {
                'description': 'Sales date',
                'type': 'date',
                'source': 'sales.date'
            }
        }
    }
    
    # Test SemanticModelAPI
    model_api = SemanticModelAPI('sales_model', model_definition)
    endpoints = model_api.get_endpoints()
    
    print(f"Generated {len(endpoints)} endpoints for sales_model")
    
    # Verify endpoint types
    endpoint_names = [ep.name for ep in endpoints]
    expected_endpoints = [
        'sales_model_list',
        'sales_model_detail',
        'sales_model_total_sales',
        'sales_model_avg_sales',
        'sales_model_product_category_values',
        'sales_model_sales_date_values',
        'sales_model_aggregate'
    ]
    
    for expected in expected_endpoints:
        if expected in endpoint_names:
            print(f"✓ Found expected endpoint: {expected}")
        else:
            print(f"✗ Missing expected endpoint: {expected}")
            return False
    
    # Test APIGenerator
    api_generator = APIGenerator()
    api_generator.register_model('sales_model', model_definition)
    
    all_endpoints = api_generator.get_all_endpoints()
    if 'sales_model' in all_endpoints:
        print("✓ Model registered successfully with APIGenerator")
    else:
        print("✗ Model registration failed")
        return False
    
    # Test OpenAPI spec generation
    openapi_spec = api_generator.generate_openapi_spec()
    
    if 'openapi' in openapi_spec and 'paths' in openapi_spec:
        print("✓ OpenAPI specification generated successfully")
        print(f"  Generated {len(openapi_spec['paths'])} API paths")
    else:
        print("✗ OpenAPI specification generation failed")
        return False
    
    return True


def main():
    """Run all result delivery and API generation tests."""
    print("Starting Result Delivery and API Generation Tests")
    print("=" * 60)
    
    try:
        # Test result formatting
        if not test_result_formatter():
            return
        
        # Test result pagination
        if not test_result_paginator():
            return
        
        # Test result streaming
        if not test_result_streamer():
            return
        
        # Test API generation
        if not test_api_generator():
            return
        
        print("\n" + "=" * 60)
        print("All result delivery and API generation tests completed successfully! ✓")
        
    except Exception as e:
        print(f"\n✗ Test failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()