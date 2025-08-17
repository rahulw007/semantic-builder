# Design Document

## Overview

The AI-Powered Semantic Data Platform implements a modern three-tier architecture that separates presentation, business logic, and data access concerns. The system uses Angular for the frontend, Django for the backend semantic layer, and supports multiple SQL engines through a pluggable adapter pattern. The design emphasizes modularity, extensibility, and AI-enhanced user experiences while maintaining strong governance and security.

The platform follows a spec-driven development approach where all data models, metrics, and relationships are defined declaratively in YAML/JSON specifications. These specifications serve as the single source of truth for the semantic layer, enabling consistent query generation and AI-assisted development workflows.

## Architecture

### High-Level System Architecture

```mermaid
graph TB
    subgraph "Frontend Tier"
        UI[Angular UI]
        Explorer[Model Explorer]
        Builder[Model Builder]
        NLQuery[NL Query Interface]
    end
    
    subgraph "Backend Tier"
        API[Django REST API]
        Semantic[Semantic Layer]
        Catalog[Catalog Manager]
        Planner[Query Planner]
        AI[AI Service Layer]
    end
    
    subgraph "Data Tier"
        Snowflake[Snowflake]
        DuckDB[DuckDB]
        BigQuery[BigQuery]
        Cache[Redis Cache]
    end
    
    subgraph "External Services"
        LLM[LLM Provider]
        Auth[SSO/OAuth]
    end
    
    UI --> API
    Explorer --> API
    Builder --> API
    NLQuery --> API
    
    API --> Semantic
    API --> Catalog
    API --> Planner
    API --> AI
    
    Planner --> Snowflake
    Planner --> DuckDB
    Planner --> BigQuery
    Planner --> Cache
    
    AI --> LLM
    API --> Auth
```

### Data Flow Architecture

The system processes requests through a structured pipeline:

1. **Request Ingestion**: Angular frontend captures user interactions (model building, natural language queries, data exploration)
2. **Semantic Processing**: Django backend interprets requests using the catalog and AI assistance
3. **Query Planning**: Logical plans are generated and optimized for the target execution environment
4. **Execution**: SQL queries are dispatched to appropriate engines with result caching
5. **Response Delivery**: Results are formatted and delivered through APIs or UI components

### Technology Stack

- **Frontend**: Angular 17+ with TypeScript, Angular Material for UI components
- **Backend**: Django 4.2+ with Django REST Framework, Celery for async tasks
- **Database Adapters**: SQLAlchemy for connection management, custom dialect handlers
- **Caching**: Redis for query result caching and session management
- **AI Integration**: OpenAI API or Azure OpenAI with custom prompt engineering
- **Authentication**: Django-allauth with OAuth2/OIDC support
- **Monitoring**: Prometheus metrics, structured logging with ELK stack

## Components and Interfaces

### Frontend Components

#### Model Explorer Component
- **Purpose**: Browse and search the semantic catalog
- **Key Features**: 
  - Hierarchical tree view of data assets
  - Advanced search with filtering by type, domain, owner
  - Metadata display with descriptions and lineage
  - Visual relationship mapping
- **Interface**: Consumes `/api/v1/catalog/` endpoints for model discovery

#### Model Builder Component
- **Purpose**: Create and edit semantic model definitions
- **Key Features**:
  - Form-based metric and dimension definition
  - Real-time validation and preview
  - AI-assisted suggestions for joins and formulas
  - Visual relationship designer
- **Interface**: Uses `/api/v1/models/` CRUD endpoints with WebSocket for real-time updates

#### Natural Language Query Interface
- **Purpose**: Accept plain English queries and display SQL translations
- **Key Features**:
  - Chat-like query input with auto-complete
  - Real-time query interpretation feedback
  - SQL preview with syntax highlighting
  - Conversational follow-up support
- **Interface**: Communicates with `/api/v1/query/natural-language/` endpoint

### Backend Components

#### Semantic Layer Service
```python
class SemanticLayer:
    def resolve_metric(self, metric_name: str) -> MetricDefinition
    def get_join_path(self, source: str, target: str) -> List[Join]
    def validate_query_plan(self, plan: LogicalPlan) -> ValidationResult
    def apply_security_filters(self, plan: LogicalPlan, user: User) -> LogicalPlan
```

#### Query Planner Service
```python
class QueryPlanner:
    def create_logical_plan(self, request: QueryRequest) -> LogicalPlan
    def optimize_plan(self, plan: LogicalPlan) -> LogicalPlan
    def compile_to_sql(self, plan: LogicalPlan, engine: str) -> SQLQuery
    def estimate_cost(self, plan: LogicalPlan) -> CostEstimate
```

#### AI Service Layer
```python
class AIService:
    def interpret_natural_language(self, query: str, context: CatalogContext) -> QueryIntent
    def suggest_joins(self, tables: List[str]) -> List[JoinSuggestion]
    def generate_metric_definition(self, description: str) -> MetricSpec
    def explain_query_results(self, results: DataFrame) -> str
```

#### Engine Adapter Interface
```python
class EngineAdapter(ABC):
    @abstractmethod
    def connect(self, connection_params: Dict) -> Connection
    
    @abstractmethod
    def compile_sql(self, logical_plan: LogicalPlan) -> str
    
    @abstractmethod
    def execute_query(self, sql: str) -> QueryResult
    
    @abstractmethod
    def get_schema_info(self) -> SchemaMetadata
```

### Database Engine Adapters

#### Snowflake Adapter
- Handles Snowflake-specific SQL dialect and connection management
- Implements result caching using Snowflake's query result cache
- Supports Snowflake's security model integration

#### DuckDB Adapter  
- Manages embedded or server DuckDB instances
- Optimizes for analytical workloads with columnar processing
- Handles file-based data sources (Parquet, CSV)

#### BigQuery Adapter
- Integrates with Google Cloud authentication
- Implements BigQuery Standard SQL dialect
- Manages job execution and result pagination

## Data Models

### Catalog Schema

```yaml
# Core catalog entities
MetricDefinition:
  name: string
  description: string
  formula: string
  dimensions: List[string]
  data_type: DataType
  owner: string
  tags: List[string]
  
DimensionDefinition:
  name: string
  description: string
  data_type: DataType
  source_column: ColumnReference
  hierarchy_level: int
  
SourceTable:
  name: string
  schema: string
  database: string
  columns: List[ColumnDefinition]
  relationships: List[Relationship]
  
Relationship:
  type: RelationshipType  # one_to_one, one_to_many, many_to_many
  source_table: string
  target_table: string
  join_keys: List[JoinKey]
```

### Query Processing Models

```python
@dataclass
class LogicalPlan:
    operations: List[Operation]
    data_sources: List[DataSource]
    filters: List[Filter]
    aggregations: List[Aggregation]
    joins: List[Join]
    
@dataclass
class QueryRequest:
    type: QueryType  # natural_language, structured, api
    content: str
    user: User
    context: Dict[str, Any]
    
@dataclass
class QueryResult:
    data: DataFrame
    metadata: ResultMetadata
    execution_stats: ExecutionStats
    cache_info: CacheInfo
```

### Security and Governance Models

```python
@dataclass
class AccessPolicy:
    resource_type: ResourceType
    resource_id: str
    permissions: List[Permission]
    conditions: List[AccessCondition]
    
@dataclass
class AuditLog:
    timestamp: datetime
    user_id: str
    action: ActionType
    resource: str
    details: Dict[str, Any]
    ip_address: str
```

## Error Handling

### Frontend Error Handling
- **Network Errors**: Retry logic with exponential backoff for API calls
- **Validation Errors**: Real-time form validation with clear error messages
- **Query Errors**: Contextual error display with suggestions for correction
- **AI Service Errors**: Graceful degradation when AI features are unavailable

### Backend Error Handling
- **Database Connection Errors**: Automatic failover to backup connections
- **Query Execution Errors**: Detailed error parsing with user-friendly messages
- **AI Service Errors**: Fallback to deterministic query processing
- **Authentication Errors**: Clear security error messages without information leakage

### Error Response Format
```json
{
  "error": {
    "code": "QUERY_EXECUTION_FAILED",
    "message": "Query execution failed on Snowflake",
    "details": {
      "engine": "snowflake",
      "sql_error": "Object 'SALES_DATA' does not exist",
      "suggestions": ["Check table name spelling", "Verify database permissions"]
    },
    "request_id": "req_123456789"
  }
}
```

## Testing Strategy

### Unit Testing
- **Frontend**: Angular component testing with Jasmine/Karma
- **Backend**: Django unit tests with pytest and factory_boy
- **AI Integration**: Mock AI responses for deterministic testing
- **Database Adapters**: Adapter-specific test suites with test databases

### Integration Testing
- **API Testing**: Full request/response cycle testing with Django REST framework
- **Database Integration**: Tests against real database instances in CI/CD
- **Multi-Engine Testing**: Query consistency validation across different engines
- **Security Testing**: Authentication and authorization flow validation

### End-to-End Testing
- **User Workflows**: Cypress tests for complete user journeys
- **Natural Language Processing**: Test suite for query interpretation accuracy
- **Performance Testing**: Load testing for concurrent users and large datasets
- **AI Feature Testing**: Validation of AI-generated code and suggestions

### Test Data Management
- **Synthetic Data**: Generated test datasets for consistent testing
- **Schema Fixtures**: Predefined catalog schemas for testing different scenarios
- **Mock Services**: AI service mocking for reliable test execution
- **Database Seeding**: Automated test data setup for integration tests

### Continuous Testing
- **Automated Regression**: Full test suite execution on every commit
- **Performance Benchmarks**: Automated performance regression detection
- **Security Scanning**: Automated vulnerability scanning in CI/CD pipeline
- **Cross-Engine Validation**: Automated testing across all supported database engines