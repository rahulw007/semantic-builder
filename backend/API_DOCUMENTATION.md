# Semantic Catalog API Documentation

## Overview

The Semantic Catalog API provides comprehensive CRUD operations for managing semantic data models, including sources, dimensions, metrics, and relationships. The API supports advanced search, filtering, validation, and specification import/export capabilities.

## Base URL

```
/api/v1/catalog/
```

## Authentication

All endpoints require authentication. Use Django's built-in authentication or token authentication.

## Endpoints

### Source Tables

#### List/Create Source Tables
- **GET** `/sources/` - List all source tables
- **POST** `/sources/` - Create a new source table

**Query Parameters for GET:**
- `database` - Filter by database name
- `schema` - Filter by schema name
- `search` - Search in name, description, database, schema
- `ordering` - Order by name, created_at, updated_at

#### Source Table Details
- **GET** `/sources/{id}/` - Get source table details
- **PUT** `/sources/{id}/` - Update source table
- **PATCH** `/sources/{id}/` - Partial update source table
- **DELETE** `/sources/{id}/` - Delete source table

### Dimensions

#### List/Create Dimensions
- **GET** `/dimensions/` - List all dimensions
- **POST** `/dimensions/` - Create a new dimension

**Query Parameters for GET:**
- `data_type` - Filter by data type
- `source_table` - Filter by source table ID
- `hierarchy_level` - Filter by hierarchy level
- `search` - Search in name, description, tags

#### Dimension Details
- **GET** `/dimensions/{id}/` - Get dimension details
- **PUT** `/dimensions/{id}/` - Update dimension
- **PATCH** `/dimensions/{id}/` - Partial update dimension
- **DELETE** `/dimensions/{id}/` - Delete dimension

#### Dimension Grouping and Usage
- **GET** `/dimensions/by_source_table/` - Group dimensions by source table
- **GET** `/dimensions/{id}/usage/` - Get metrics that use this dimension

### Metrics

#### List/Create Metrics
- **GET** `/metrics/` - List all metrics
- **POST** `/metrics/` - Create a new metric

**Query Parameters for GET:**
- `data_type` - Filter by data type
- `owner` - Filter by owner
- `search` - Search in name, description, owner, tags, business_context

#### Metric Details
- **GET** `/metrics/{id}/` - Get metric details
- **PUT** `/metrics/{id}/` - Update metric
- **PATCH** `/metrics/{id}/` - Partial update metric
- **DELETE** `/metrics/{id}/` - Delete metric

#### Metric Grouping and Dependencies
- **GET** `/metrics/by_owner/` - Group metrics by owner
- **GET** `/metrics/by_tags/?tag={tag_name}` - Filter metrics by tag
- **GET** `/metrics/{id}/dependencies/` - Get metric dependencies (dimensions)

### Relationships

#### List/Create Relationships
- **GET** `/relationships/` - List all relationships
- **POST** `/relationships/` - Create a new relationship

**Query Parameters for GET:**
- `type` - Filter by relationship type
- `source_table` - Filter by source table ID
- `target_table` - Filter by target table ID

#### Relationship Details
- **GET** `/relationships/{id}/` - Get relationship details
- **PUT** `/relationships/{id}/` - Update relationship
- **PATCH** `/relationships/{id}/` - Partial update relationship
- **DELETE** `/relationships/{id}/` - Delete relationship

### Catalog Versions

#### List/Create Versions
- **GET** `/versions/` - List all catalog versions
- **POST** `/versions/` - Create a new catalog version

#### Version Management
- **GET** `/versions/{id}/` - Get version details
- **POST** `/versions/{id}/activate/` - Activate a specific version

### Audit Logs

#### List Audit Logs (Read-only)
- **GET** `/audit/` - List all audit logs

**Query Parameters:**
- `action` - Filter by action (CREATE, UPDATE, DELETE)
- `resource_type` - Filter by resource type
- `user` - Filter by user ID

### Discovery and Search

#### Catalog Summary
- **GET** `/discovery/summary/` - Get catalog summary statistics

**Response:**
```json
{
  "metrics_count": 25,
  "dimensions_count": 45,
  "sources_count": 12,
  "relationships_count": 8,
  "last_updated": "2024-01-15T10:30:00Z"
}
```

#### Advanced Search
- **POST** `/discovery/search/` - Search across all catalog resources

**Request Body:**
```json
{
  "query": "revenue",
  "resource_types": ["metric", "dimension", "source"],
  "tags": ["financial"],
  "limit": 20
}
```

#### Data Lineage
- **GET** `/discovery/lineage/?type={resource_type}&id={resource_id}` - Get data lineage

#### Relationships Graph
- **GET** `/discovery/relationships_graph/` - Get relationship graph for visualization

### Validation

#### Validate Metric
- **POST** `/validation/validate_metric/` - Validate a metric definition

**Request Body:**
```json
{
  "name": "total_revenue",
  "formula": "SUM(orders.amount)",
  "dimensions": ["date", "region"],
  "data_type": "float"
}
```

#### Validate Dimension
- **POST** `/validation/validate_dimension/` - Validate a dimension definition

#### Validate Relationship
- **POST** `/validation/validate_relationship/` - Validate a relationship definition

#### Bulk Validation
- **POST** `/validation/bulk_validate/` - Validate multiple definitions

**Request Body:**
```json
{
  "items": [
    {
      "type": "metric",
      "data": {
        "name": "total_revenue",
        "formula": "SUM(orders.amount)",
        "dimensions": ["date"],
        "data_type": "float"
      }
    }
  ]
}
```

### Specifications

#### Validate Specification
- **POST** `/specifications/validate/` - Validate YAML/JSON specification

**Request Body:**
```json
{
  "content": "version: 1.0.0\nmetadata:\n  name: Test Catalog",
  "format": "yaml"
}
```

#### Import Specification
- **POST** `/specifications/import_spec/` - Import catalog specification

#### Export Current State
- **GET** `/specifications/export_current/?format={yaml|json}` - Export current catalog state

## Data Models

### Source Table
```json
{
  "id": "uuid",
  "name": "string",
  "schema": "string", 
  "database": "string",
  "description": "string",
  "columns_spec": {
    "columns": [
      {
        "name": "string",
        "data_type": "string",
        "nullable": "boolean",
        "description": "string"
      }
    ]
  },
  "created_at": "datetime",
  "updated_at": "datetime",
  "created_by": "user_object",
  "updated_by": "user_object"
}
```

### Dimension Definition
```json
{
  "id": "uuid",
  "name": "string",
  "description": "string",
  "data_type": "string",
  "source_table": "uuid",
  "source_column": "string",
  "hierarchy_level": "integer",
  "tags": ["string"],
  "created_at": "datetime",
  "updated_at": "datetime",
  "created_by": "user_object",
  "updated_by": "user_object"
}
```

### Metric Definition
```json
{
  "id": "uuid",
  "name": "string",
  "description": "string",
  "formula": "string",
  "data_type": "string",
  "owner": "string",
  "dimensions": ["string"],
  "tags": ["string"],
  "business_context": "string",
  "calculation_notes": "string",
  "created_at": "datetime",
  "updated_at": "datetime",
  "created_by": "user_object",
  "updated_by": "user_object"
}
```

### Relationship
```json
{
  "id": "uuid",
  "type": "one_to_one|one_to_many|many_to_many",
  "source_table": "uuid",
  "target_table": "uuid",
  "join_keys": [
    {
      "source_column": "string",
      "target_column": "string"
    }
  ],
  "description": "string",
  "created_at": "datetime",
  "updated_at": "datetime",
  "created_by": "user_object",
  "updated_by": "user_object"
}
```

## Error Responses

All endpoints return consistent error responses:

```json
{
  "error": "Error message",
  "details": "Additional error details",
  "field_errors": {
    "field_name": ["Field-specific error messages"]
  }
}
```

## Status Codes

- `200 OK` - Successful GET, PUT, PATCH
- `201 Created` - Successful POST
- `204 No Content` - Successful DELETE
- `400 Bad Request` - Invalid request data
- `401 Unauthorized` - Authentication required
- `403 Forbidden` - Permission denied
- `404 Not Found` - Resource not found
- `500 Internal Server Error` - Server error

## Rate Limiting

API requests are subject to rate limiting. Check response headers for current limits:
- `X-RateLimit-Limit` - Request limit per time window
- `X-RateLimit-Remaining` - Remaining requests in current window
- `X-RateLimit-Reset` - Time when the rate limit resets

## Pagination

List endpoints support pagination:

**Query Parameters:**
- `page` - Page number (default: 1)
- `page_size` - Items per page (default: 100, max: 1000)

**Response:**
```json
{
  "count": 150,
  "next": "http://api/endpoint/?page=2",
  "previous": null,
  "results": [...]
}
```