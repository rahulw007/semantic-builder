# Database Engine Adapter Framework

The Database Engine Adapter Framework provides a unified interface for connecting to and querying multiple SQL database engines. It implements the adapter pattern to abstract away engine-specific differences while maintaining the ability to leverage engine-specific optimizations.

## Architecture Overview

The framework consists of several key components:

- **EngineAdapter**: Abstract base class defining the interface for all database adapters
- **ConnectionManager**: Handles connection pooling and health monitoring
- **Registry**: Manages registration and discovery of available adapters
- **Factory**: Creates and configures adapter instances
- **Executor**: High-level query execution with caching and monitoring

## Key Features

### Multi-Engine Support
- Pluggable adapter architecture for different SQL engines
- Consistent query semantics across engines
- Engine-specific SQL dialect generation
- Unified result format

### Connection Management
- Connection pooling with health monitoring
- Automatic failover and retry logic
- Configurable timeouts and limits
- Resource cleanup and lifecycle management

### Query Processing
- Logical plan compilation to engine-specific SQL
- Query optimization and cost estimation
- Synchronous and asynchronous execution
- Result caching and pagination

### Monitoring & Observability
- Performance metrics collection
- Query execution tracking
- Health checks and status monitoring
- Comprehensive error handling

## Usage Examples

### Basic Adapter Usage

```python
from query_engine.adapters.factory import EngineAdapterFactory
from query_engine.adapters.base import ConnectionConfig
from query_engine.query_models import SQLQuery

# Create adapter factory
factory = EngineAdapterFactory()

# Configure connection
config = ConnectionConfig(
    host='localhost',
    port=5432,
    database='mydb',
    username='user',
    password='pass'
)

# Create adapter instance
adapter = factory.create_adapter('postgresql', config)

# Execute query
sql_query = SQLQuery(sql="SELECT * FROM users", engine="postgresql")
result = adapter.execute_query(sql_query)

print(f"Found {result.row_count} rows")
for row in result.data:
    print(row)
```

### Logical Plan Compilation

```python
from query_engine.query_models import (
    LogicalPlan, Operation, OperationType, DataSource, Filter, FilterOperator
)

# Create logical plan
plan = LogicalPlan(
    operations=[
        Operation(type=OperationType.SELECT, parameters={'columns': ['name', 'email']})
    ],
    data_sources=[
        DataSource(name='users', type='table', connection='main')
    ],
    filters=[
        Filter(column='active', operator=FilterOperator.EQUALS, value=True)
    ]
)

# Compile to SQL
sql_query = adapter.compile_sql(plan)
print(f"Generated SQL: {sql_query.sql}")

# Execute compiled query
result = adapter.execute_query(sql_query)
```

### Registry and Discovery

```python
from query_engine.adapters.registry import registry
from query_engine.adapters import list_engines

# List available engines
engines = list_engines()
print(f"Available engines: {engines}")

# Check if engine is registered
if registry.is_registered('sqlite'):
    print("SQLite adapter is available")

# Get adapter class
adapter_class = registry.get_adapter_class('sqlite')
print(f"Adapter class: {adapter_class}")
```

## Implementing Custom Adapters

To create a custom adapter for a new database engine:

### 1. Inherit from EngineAdapter

```python
from query_engine.adapters.base import EngineAdapter, ConnectionConfig, QueryResult

class MyDatabaseAdapter(EngineAdapter):
    @property
    def engine_name(self) -> str:
        return "mydatabase"
    
    @property
    def engine_version(self) -> str:
        return "1.0.0"
    
    def _create_connection_manager(self, config: ConnectionConfig):
        return MyDatabaseConnectionManager(config)
    
    def _get_engine_capabilities(self):
        return EngineCapabilities(
            supports_cte=True,
            supports_window_functions=False,
            supported_data_types=['string', 'integer', 'float'],
            supported_functions=['sum', 'count', 'avg']
        )
```

### 2. Implement Required Methods

```python
def connect(self) -> bool:
    """Establish connection to the database."""
    return self.connection_manager.health_check()

def compile_sql(self, logical_plan: LogicalPlan) -> SQLQuery:
    """Compile logical plan to engine-specific SQL."""
    # Implement SQL generation logic
    sql = self._generate_sql(logical_plan)
    return SQLQuery(sql=sql, engine=self.engine_name)

def execute_query(self, sql_query: SQLQuery) -> QueryResult:
    """Execute SQL query and return results."""
    with self.connection_manager.get_connection() as conn:
        # Execute query and return results
        pass
```

### 3. Register the Adapter

```python
from query_engine.adapters.registry import register_adapter

register_adapter("mydatabase", MyDatabaseAdapter)
```

## Configuration

### Django Settings

Add engine configurations to your Django settings:

```python
DATABASE_ENGINES = {
    'snowflake': {
        'host': 'myaccount.snowflakecomputing.com',
        'database': 'MYDB',
        'username': 'user',
        'password': 'pass',
        'options': {
            'warehouse': 'COMPUTE_WH',
            'schema': 'PUBLIC'
        }
    },
    'duckdb': {
        'database': '/path/to/database.duckdb',
        'options': {
            'read_only': False
        }
    }
}

# Optional: Test connections on startup
TEST_ENGINE_CONNECTIONS = True

# Query result caching
ENABLE_QUERY_CACHING = True
QUERY_CACHE_TTL = 3600  # 1 hour
MAX_QUERY_RESULT_SIZE = 10000  # Max rows to cache
```

## Available Adapters

### SQLite Adapter

The framework includes a complete SQLite adapter as an example:

```python
from query_engine.adapters.factory import factory
from query_engine.adapters.base import ConnectionConfig

# In-memory database
config = ConnectionConfig(database=':memory:')
adapter = factory.create_adapter('sqlite', config)

# File-based database
config = ConnectionConfig(database='/path/to/database.sqlite')
adapter = factory.create_adapter('sqlite', config)
```

**Features:**
- Full SQL compilation from logical plans
- Schema introspection
- Query cost estimation
- Synchronous and asynchronous execution simulation
- Connection management for in-memory databases

## Management Commands

### Test Adapters

```bash
# List available engines
python manage.py test_adapters --list-engines

# Test specific engine
python manage.py test_adapters --engine sqlite

# Health check all engines
python manage.py test_adapters --health-check
```

## Error Handling

The framework provides comprehensive error handling:

```python
from query_engine.adapters.exceptions import (
    EngineAdapterError,
    ConnectionError,
    QueryExecutionError,
    UnsupportedOperationError
)

try:
    result = adapter.execute_query(sql_query)
except QueryExecutionError as e:
    print(f"Query failed: {e}")
    print(f"Engine: {e.engine}")
    print(f"SQL: {e.sql}")
    print(f"Original error: {e.original_error}")
except ConnectionError as e:
    print(f"Connection failed: {e}")
```

## Performance Monitoring

Query execution is automatically tracked:

```python
from query_engine.models import QueryExecution, QueryPerformanceMetric

# Get execution history
executions = QueryExecution.objects.filter(
    engine_used='sqlite',
    status='success'
).order_by('-created_at')[:10]

for execution in executions:
    print(f"Query: {execution.original_query[:50]}...")
    print(f"Time: {execution.execution_time_ms}ms")
    print(f"Rows: {execution.rows_returned}")
```

## Testing

The framework includes comprehensive tests:

```bash
# Run adapter framework tests
python manage.py test query_engine.tests.test_adapters

# Run standalone tests (no Django required)
python test_adapter_framework.py

# Test SQLite adapter with Django
python test_sqlite_adapter.py
```

## Extension Points

### Custom Connection Managers

```python
from query_engine.adapters.base import ConnectionManager

class MyConnectionManager(ConnectionManager):
    def create_connection(self):
        # Custom connection logic
        pass
    
    def test_connection(self) -> bool:
        # Custom health check
        pass
```

### Query Optimizers

```python
def optimize_query(self, logical_plan: LogicalPlan) -> LogicalPlan:
    """Apply engine-specific optimizations."""
    # Add custom optimization logic
    return optimized_plan
```

### Result Processors

```python
def process_results(self, raw_results) -> QueryResult:
    """Process raw database results."""
    # Custom result processing
    return processed_results
```

## Best Practices

1. **Connection Management**: Always use connection managers for proper resource cleanup
2. **Error Handling**: Catch and handle engine-specific exceptions appropriately
3. **Performance**: Use query caching for frequently executed queries
4. **Security**: Validate and sanitize all user inputs before query execution
5. **Monitoring**: Track query performance and set up appropriate alerts
6. **Testing**: Write comprehensive tests for custom adapters

## Future Enhancements

- Connection pooling improvements
- Advanced query optimization
- Distributed query execution
- Real-time query monitoring
- Automatic schema migration
- Query result streaming
- Advanced caching strategies

## Contributing

To contribute a new adapter:

1. Implement the `EngineAdapter` interface
2. Add comprehensive tests
3. Update documentation
4. Register the adapter in the appropriate module
5. Submit a pull request

For questions or issues, please refer to the project documentation or create an issue in the repository.