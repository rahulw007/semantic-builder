"""
Automatic REST API generation for semantic models.
Creates dynamic endpoints based on semantic catalog definitions.
"""

import logging
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from datetime import datetime

from django.urls import path, include
from django.http import JsonResponse
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.request import Request

from .result_delivery import result_delivery_service
from .query_models import QueryResult, ResultMetadata, ExecutionStats, CacheInfo

logger = logging.getLogger(__name__)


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
                },
                "pagination": {
                    "type": "object",
                    "properties": {
                        "page": {"type": "integer"},
                        "total_pages": {"type": "integer"},
                        "total_count": {"type": "integer"}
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
        
        logger.info(f"Registered semantic model API: {model_name}")
    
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
                path_key = endpoint.path.replace("{", "{").replace("}", "}")
                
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


class DynamicModelViewSet(viewsets.ViewSet):
    """Dynamic ViewSet for semantic model APIs."""
    
    def __init__(self, model_name: str, model_definition: Dict[str, Any], **kwargs):
        super().__init__(**kwargs)
        self.model_name = model_name
        self.model_definition = model_definition
    
    def list(self, request: Request) -> Response:
        """List records from the semantic model."""
        try:
            # Extract query parameters
            limit = int(request.query_params.get('limit', 100))
            offset = int(request.query_params.get('offset', 0))
            format_type = request.query_params.get('format', 'json')
            
            # Mock query execution - in real implementation, this would use the query engine
            mock_data = self._generate_mock_data(limit, offset)
            
            query_result = QueryResult(
                data=mock_data,
                metadata=ResultMetadata(
                    columns=[],
                    row_count=len(mock_data),
                    execution_time=0.1,
                    engine='mock'
                ),
                execution_stats=ExecutionStats(
                    query_time=0.1,
                    planning_time=0.01,
                    execution_time=0.09,
                    rows_processed=len(mock_data),
                    bytes_processed=1024
                ),
                cache_info=CacheInfo(cached=False)
            )
            
            # Use result delivery service for formatting
            return result_delivery_service.deliver_result(
                query_result,
                format_type=format_type,
                page=None if offset == 0 else (offset // limit) + 1,
                page_size=limit
            )
            
        except Exception as e:
            logger.error(f"Error in model list API: {e}")
            return Response({
                'error': 'Failed to retrieve data',
                'details': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def retrieve(self, request: Request, pk: str = None) -> Response:
        """Retrieve a specific record."""
        try:
            format_type = request.query_params.get('format', 'json')
            
            # Mock single record retrieval
            mock_data = [self._generate_mock_record(pk)]
            
            query_result = QueryResult(
                data=mock_data,
                metadata=ResultMetadata(
                    columns=[],
                    row_count=1,
                    execution_time=0.05,
                    engine='mock'
                ),
                execution_stats=ExecutionStats(
                    query_time=0.05,
                    planning_time=0.01,
                    execution_time=0.04,
                    rows_processed=1,
                    bytes_processed=256
                ),
                cache_info=CacheInfo(cached=False)
            )
            
            return result_delivery_service.deliver_result(
                query_result,
                format_type=format_type
            )
            
        except Exception as e:
            logger.error(f"Error in model retrieve API: {e}")
            return Response({
                'error': 'Failed to retrieve record',
                'details': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'])
    def metrics(self, request: Request) -> Response:
        """Get available metrics for this model."""
        metrics = self.model_definition.get('metrics', {})
        return Response({
            'model': self.model_name,
            'metrics': [
                {
                    'name': name,
                    'description': definition.get('description', ''),
                    'type': definition.get('type', 'number'),
                    'formula': definition.get('formula', '')
                }
                for name, definition in metrics.items()
            ]
        })
    
    @action(detail=False, methods=['get'])
    def dimensions(self, request: Request) -> Response:
        """Get available dimensions for this model."""
        dimensions = self.model_definition.get('dimensions', {})
        return Response({
            'model': self.model_name,
            'dimensions': [
                {
                    'name': name,
                    'description': definition.get('description', ''),
                    'type': definition.get('type', 'string'),
                    'source': definition.get('source', '')
                }
                for name, definition in dimensions.items()
            ]
        })
    
    def _generate_mock_data(self, limit: int, offset: int) -> List[Dict[str, Any]]:
        """Generate mock data for testing."""
        data = []
        for i in range(offset, offset + limit):
            data.append(self._generate_mock_record(str(i)))
        return data
    
    def _generate_mock_record(self, record_id: str) -> Dict[str, Any]:
        """Generate a mock record."""
        return {
            'id': record_id,
            'model': self.model_name,
            'timestamp': datetime.now().isoformat(),
            'value': hash(record_id) % 10000,
            'category': f'category_{hash(record_id) % 5}'
        }


# Global API generator instance
api_generator = APIGenerator()