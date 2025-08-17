"""
Standalone test for result delivery functionality without Django dependencies.
"""

import json
import csv
import io
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional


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


# Standalone result formatter (without Django dependencies)
class ResultFormatter:
    """Handles formatting query results into different output formats."""
    
    @staticmethod
    def to_json(query_result: QueryResult, pretty: bool = False) -> str:
        """Format result as JSON."""
        result_dict = {
            'data': query_result.data,
            'metadata': asdict(query_result.metadata),
            'execution_stats': asdict(query_result.execution_stats),
            'cache_info': asdict(query_result.cache_info)
        }
        
        if pretty:
            return json.dumps(result_dict, indent=2, default=str)
        return json.dumps(result_dict, default=str)
    
    @staticmethod
    def to_csv(query_result: QueryResult) -> str:
        """Format result as CSV."""
        if not query_result.data:
            return ""
        
        output = io.StringIO()
        
        # Get column names from first row
        fieldnames = list(query_result.data[0].keys())
        
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        
        for row in query_result.data:
            # Convert any non-string values to strings for CSV
            csv_row = {k: str(v) if v is not None else '' for k, v in row.items()}
            writer.writerow(csv_row)
        
        return output.getvalue()


class ResultPaginator:
    """Handles pagination of large query results."""
    
    def __init__(self, page_size: int = 100):
        self.page_size = page_size
    
    def paginate_result(self, query_result: QueryResult, page: int = 1) -> Dict[str, Any]:
        """Paginate query result data."""
        total_count = len(query_result.data)
        total_pages = (total_count + self.page_size - 1) // self.page_size
        
        if page < 1 or page > total_pages:
            raise ValueError(f"Invalid page number: {page}")
        
        start_idx = (page - 1) * self.page_size
        end_idx = min(start_idx + self.page_size, total_count)
        
        page_data = query_result.data[start_idx:end_idx]
        
        return {
            'data': page_data,
            'pagination': {
                'page': page,
                'page_size': self.page_size,
                'total_pages': total_pages,
                'total_count': total_count,
                'has_next': page < total_pages,
                'has_previous': page > 1,
                'next_page': page + 1 if page < total_pages else None,
                'previous_page': page - 1 if page > 1 else None
            },
            'metadata': asdict(query_result.metadata),
            'execution_stats': asdict(query_result.execution_stats),
            'cache_info': asdict(query_result.cache_info)
        }


class ResultStreamer:
    """Handles streaming of large query results."""
    
    @staticmethod
    def stream_json(query_result: QueryResult, chunk_size: int = 1000):
        """Stream result as JSON chunks."""
        # Start JSON response
        yield '{"data": ['
        
        # Stream data in chunks
        for i, row in enumerate(query_result.data):
            if i > 0:
                yield ','
            if i % chunk_size == 0 and i > 0:
                yield '\n'  # Add newlines for readability
            yield json.dumps(row, default=str)
        
        # End data array and add metadata
        yield '], "metadata": '
        yield json.dumps(asdict(query_result.metadata), default=str)
        yield ', "execution_stats": '
        yield json.dumps(asdict(query_result.execution_stats), default=str)
        yield ', "cache_info": '
        yield json.dumps(asdict(query_result.cache_info), default=str)
        yield '}'
    
    @staticmethod
    def stream_csv(query_result: QueryResult):
        """Stream result as CSV chunks."""
        if not query_result.data:
            return
        
        # Get column names
        fieldnames = list(query_result.data[0].keys())
        
        # Yield header
        yield ','.join(fieldnames) + '\n'
        
        # Yield data rows
        for row in query_result.data:
            csv_row = [str(row.get(field, '')) for field in fieldnames]
            yield ','.join(csv_row) + '\n'


# API Generator classes (simplified without Django dependencies)
@dataclass
class APIEndpoint:
    """Represents a generated API endpoint."""
    name: str
    path: str
    methods: List[str]
    description: str
    parameters: List[Dict[str, Any]]
    response_schema: Dict[str, Any]


class SemanticModelAPI:
    """Dynamically generated API for a semantic model."""
    
    def __init__(self, model_name: str, model_definition: Dict[str, Any]):
        self.model_name = model_name
        self.model_definition = model_definition
        self.base_path = f"api/v1/models/{model_name}"
    
    def get_endpoints(self) -> List[APIEndpoint]:
        """Get all available endpoints for this model."""
        endpoints = []
        
        # Basic CRUD endpoints
        endpoints.extend(self._generate_crud_endpoints())
        
        # Metric-specific endpoints
        if 'metrics' in self.model_definition:
            endpoints.extend(self._generate_metric_endpoints())
        
        # Dimension-specific endpoints
        if 'dimensions' in self.model_definition:
            endpoints.extend(self._generate_dimension_endpoints())
        
        # Aggregation endpoints
        endpoints.extend(self._generate_aggregation_endpoints())
        
        return endpoints
    
    def _generate_crud_endpoints(self) -> List[APIEndpoint]:
        """Generate basic CRUD endpoints."""
        return [
            APIEndpoint(
                name=f"{self.model_name}_list",
                path=f"{self.base_path}/",
                methods=["GET"],
                description=f"List all records from {self.model_name}",
                parameters=[
                    {"name": "limit", "type": "integer", "description": "Number of records to return"},
                    {"name": "offset", "type": "integer", "description": "Number of records to skip"},
                    {"name": "format", "type": "string", "description": "Response format (json, csv, excel)"}
                ],
                response_schema=self._get_response_schema()
            ),
            APIEndpoint(
                name=f"{self.model_name}_detail",
                path=f"{self.base_path}/{{id}}/",
                methods=["GET"],
                description=f"Get a specific record from {self.model_name}",
                parameters=[
                    {"name": "id", "type": "string", "description": "Record identifier"},
                    {"name": "format", "type": "string", "description": "Response format (json, csv, excel)"}
                ],
                response_schema=self._get_response_schema()
            )
        ]
    
    def _generate_metric_endpoints(self) -> List[APIEndpoint]:
        """Generate metric-specific endpoints."""
        endpoints = []
        
        for metric_name, metric_def in self.model_definition.get('metrics', {}).items():
            endpoints.append(
                APIEndpoint(
                    name=f"{self.model_name}_{metric_name}",
                    path=f"{self.base_path}/metrics/{metric_name}/",
                    methods=["GET"],
                    description=f"Get {metric_name} metric from {self.model_name}",
                    parameters=[
                        {"name": "group_by", "type": "string", "description": "Dimensions to group by"},
                        {"name": "filter", "type": "string", "description": "Filter conditions"},
                        {"name": "date_range", "type": "string", "description": "Date range filter"},
                        {"name": "format", "type": "string", "description": "Response format"}
                    ],
                    response_schema=self._get_metric_response_schema(metric_name, metric_def)
                )
            )
        
        return endpoints
    
    def _generate_dimension_endpoints(self) -> List[APIEndpoint]:
        """Generate dimension-specific endpoints."""
        endpoints = []
        
        for dim_name, dim_def in self.model_definition.get('dimensions', {}).items():
            endpoints.append(
                APIEndpoint(
                    name=f"{self.model_name}_{dim_name}_values",
                    path=f"{self.base_path}/dimensions/{dim_name}/values/",
                    methods=["GET"],
                    description=f"Get unique values for {dim_name} dimension",
                    parameters=[
                        {"name": "search", "type": "string", "description": "Search term"},
                        {"name": "limit", "type": "integer", "description": "Number of values to return"}
                    ],
                    response_schema=self._get_dimension_response_schema(dim_name, dim_def)
                )
            )
        
        return endpoints
    
    def _generate_aggregation_endpoints(self) -> List[APIEndpoint]:
        """Generate aggregation endpoints."""
        return [
            APIEndpoint(
                name=f"{self.model_name}_aggregate",
                path=f"{self.base_path}/aggregate/",
                methods=["POST"],
                description=f"Perform custom aggregation on {self.model_name}",
                parameters=[
                    {"name": "metrics", "type": "array", "description": "Metrics to calculate"},
                    {"name": "dimensions", "type": "array", "description": "Dimensions to group by"},
                    {"name": "filters", "type": "object", "description": "Filter conditions"},
                    {"name": "format", "type": "string", "description": "Response format"}
                ],
                response_schema=self._get_response_schema()
            )
        ]
    
    def _get_response_schema(self) -> Dict[str, Any]:
        """Get the response schema for this model."""
        return {
            "type": "object",
            "properties": {
                "data": {
                    "type": "array",
                    "items": {"type": "object"}
                },
                "metadata": {
                    "type": "object",
                    "properties": {
                        "row_count": {"type": "integer"},
                        "execution_time": {"type": "number"},
                        "engine": {"type": "string"}
                    }
                }
            }
        }
    
    def _get_metric_response_schema(self, metric_name: str, metric_def: Dict[str, Any]) -> Dict[str, Any]:
        """Get response schema for a specific metric."""
        schema = self._get_response_schema()
        schema["properties"]["data"]["items"]["properties"] = {
            metric_name: {"type": "number", "description": metric_def.get("description", "")}
        }
        return schema
    
    def _get_dimension_response_schema(self, dim_name: str, dim_def: Dict[str, Any]) -> Dict[str, Any]:
        """Get response schema for dimension values."""
        return {
            "type": "object",
            "properties": {
                "values": {
                    "type": "array",
                    "items": {"type": "string"}
                },
                "count": {"type": "integer"}
            }
        }


class APIGenerator:
    """Generates REST APIs for semantic models."""
    
    def __init__(self):
        self.registered_models = {}
        self.generated_endpoints = {}
    
    def register_model(self, model_name: str, model_definition: Dict[str, Any]) -> None:
        """Register a semantic model for API generation."""
        self.registered_models[model_name] = model_definition
        
        # Generate API endpoints
        model_api = SemanticModelAPI(model_name, model_definition)
        self.generated_endpoints[model_name] = model_api.get_endpoints()
    
    def get_model_endpoints(self, model_name: str) -> List[APIEndpoint]:
        """Get endpoints for a specific model."""
        return self.generated_endpoints.get(model_name, [])
    
    def get_all_endpoints(self) -> Dict[str, List[APIEndpoint]]:
        """Get all generated endpoints."""
        return self.generated_endpoints
    
    def generate_openapi_spec(self) -> Dict[str, Any]:
        """Generate OpenAPI specification for all registered models."""
        spec = {
            "openapi": "3.0.0",
            "info": {
                "title": "Semantic Data Platform API",
                "version": "1.0.0",
                "description": "Auto-generated API for semantic data models"
            },
            "servers": [
                {"url": "/api/v1", "description": "API v1"}
            ],
            "paths": {},
            "components": {
                "schemas": {}
            }
        }
        
        # Generate paths for each model
        for model_name, endpoints in self.generated_endpoints.items():
            for endpoint in endpoints:
                path_key = endpoint.path
                
                if path_key not in spec["paths"]:
                    spec["paths"][path_key] = {}
                
                for method in endpoint.methods:
                    spec["paths"][path_key][method.lower()] = {
                        "summary": endpoint.description,
                        "parameters": [
                            {
                                "name": param["name"],
                                "in": "query" if method == "GET" else "body",
                                "schema": {"type": param["type"]},
                                "description": param["description"]
                            }
                            for param in endpoint.parameters
                        ],
                        "responses": {
                            "200": {
                                "description": "Successful response",
                                "content": {
                                    "application/json": {
                                        "schema": endpoint.response_schema
                                    }
                                }
                            }
                        }
                    }
        
        return spec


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