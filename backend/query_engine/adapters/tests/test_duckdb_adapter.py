"""
Test suite for DuckDB adapter implementation.
Tests connection management, SQL compilation, query execution,
and file-based data source support.
"""

import pytest
import tempfile
import os
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

try:
    import duckdb
    DUCKDB_AVAILABLE = True
except ImportError:
    DUCKDB_AVAILABLE = False

from ..duckdb_adapter import DuckDBAdapter, DuckDBConnectionManager, DuckDBQueryCompiler
from ..base import ConnectionConfig, EngineCapabilities
from ..exceptions import ConnectionError, QueryExecutionError, UnsupportedOperationError
from ...query_models import (
    LogicalPlan, SQLQuery, Operation, OperationType, Filter, FilterOperator,
    Join, JoinType, JoinCondition, Aggregation, AggregationFunction, DataSource
)


@pytest.fixture
def connection_config():
    """Create a test connection configuration."""
    return ConnectionConfig(
        database=":memory:",
        timeout=30,
        options={}
    )


@pytest.fixture
def file_connection_config():
    """Create a test connection configuration for file-based database."""
    # Create a temporary directory and file path (don't create the file)
    import tempfile
    temp_dir = tempfile.mkdtemp()
    db_path = os.path.join(temp_dir, 'test.duckdb')
    
    yield ConnectionConfig(
        database=db_path,
        timeout=30,
        options={}
    )
    
    # Clean up
    try:
        if os.path.exists(db_path):
            os.unlink(db_path)
        os.rmdir(temp_dir)
    except OSError:
        pass


@pytest.fixture
def duckdb_adapter(connection_config):
    """Create a DuckDB adapter instance."""
    return DuckDBAdapter(connection_config)


@pytest.fixture
def sample_logical_plan():
    """Create a sample logical plan for testing."""
    return LogicalPlan(
        operations=[
            Operation(
                type=OperationType.SELECT,
                parameters={"columns": ["id", "name", "value"]}
            )
        ],
        data_sources=[
            DataSource(name="test_table", type="table", connection="duckdb", schema="main", alias="t")
        ],
        filters=[
            Filter(
                column="value",
                operator=FilterOperator.GREATER_THAN,
                value=100
            )
        ],
        joins=[],
        aggregations=[]
    )


class TestDuckDBConnectionManager:
    """Test DuckDB connection manager functionality."""
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_create_connection_memory(self, connection_config):
        """Test creating an in-memory DuckDB connection."""
        manager = DuckDBConnectionManager(connection_config)
        
        connection = manager.create_connection()
        assert connection is not None
        
        # Test that we can execute a simple query
        result = connection.execute("SELECT 1 as test").fetchone()
        assert result[0] == 1
        
        manager.close_connection(connection)
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_create_connection_file(self, file_connection_config):
        """Test creating a file-based DuckDB connection."""
        manager = DuckDBConnectionManager(file_connection_config)
        
        connection = manager.create_connection()
        assert connection is not None
        
        # Test that we can execute a simple query
        result = connection.execute("SELECT 1 as test").fetchone()
        assert result[0] == 1
        
        manager.close_connection(connection)
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_connection_reuse_memory(self, connection_config):
        """Test that in-memory connections are reused."""
        manager = DuckDBConnectionManager(connection_config)
        
        conn1 = manager.create_connection()
        conn2 = manager.create_connection()
        
        # For in-memory databases, should be the same connection
        assert conn1 is conn2
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_test_connection(self, connection_config):
        """Test connection health check."""
        manager = DuckDBConnectionManager(connection_config)
        
        assert manager.test_connection() is True
    
    def test_create_connection_without_duckdb(self, connection_config):
        """Test connection creation when DuckDB is not available."""
        with patch('query_engine.adapters.duckdb_adapter.DUCKDB_AVAILABLE', False):
            manager = DuckDBConnectionManager(connection_config)
            
            with pytest.raises(ConnectionError) as exc_info:
                manager.create_connection()
            
            assert "DuckDB not available" in str(exc_info.value)


class TestDuckDBQueryCompiler:
    """Test DuckDB SQL query compiler."""
    
    def test_compiler_initialization(self):
        """Test compiler initialization."""
        capabilities = EngineCapabilities()
        compiler = DuckDBQueryCompiler(capabilities)
        
        assert compiler.capabilities == capabilities
        assert compiler.parameter_counter == 0
        assert compiler.parameters == {}
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_compile_simple_select(self, sample_logical_plan):
        """Test compiling a simple SELECT query."""
        capabilities = EngineCapabilities()
        compiler = DuckDBQueryCompiler(capabilities)
        
        sql_query = compiler.compile(sample_logical_plan)
        
        assert isinstance(sql_query, SQLQuery)
        assert sql_query.engine == "duckdb"
        assert "SELECT id, name, value" in sql_query.sql
        assert "FROM main.test_table AS t" in sql_query.sql
        assert "WHERE value > $1" in sql_query.sql
        assert len(sql_query.parameters) == 1
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_compile_with_aggregations(self):
        """Test compiling query with aggregations."""
        capabilities = EngineCapabilities()
        compiler = DuckDBQueryCompiler(capabilities)
        
        plan = LogicalPlan(
            operations=[
                Operation(
                    type=OperationType.SELECT,
                    parameters={"columns": ["category"]}
                )
            ],
            data_sources=[DataSource(name="sales", type="table", connection="duckdb", schema="main")],
            filters=[],
            joins=[],
            aggregations=[
                Aggregation(
                    function=AggregationFunction.SUM,
                    column="amount",
                    alias="total_amount"
                ),
                Aggregation(
                    function=AggregationFunction.COUNT,
                    column="*",
                    alias="count_records"
                )
            ]
        )
        
        sql_query = compiler.compile(plan)
        
        assert "SUM(amount) AS total_amount" in sql_query.sql
        assert "COUNT(*) AS count_records" in sql_query.sql
        assert "GROUP BY category" in sql_query.sql
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_compile_with_file_sources(self):
        """Test compiling query with file-based data sources."""
        capabilities = EngineCapabilities()
        compiler = DuckDBQueryCompiler(capabilities)
        
        plan = LogicalPlan(
            operations=[
                Operation(
                    type=OperationType.SELECT,
                    parameters={"columns": ["*"]}
                )
            ],
            data_sources=[
                DataSource(name="data.parquet", type="file", connection="duckdb", schema=None, alias="p"),
                DataSource(name="data.csv", type="file", connection="duckdb", schema=None, alias="c")
            ],
            filters=[],
            joins=[
                Join(
                    type=JoinType.INNER,
                    right_table="data.csv",
                    conditions=[
                        JoinCondition(
                            left_column="p.id",
                            operator="=",
                            right_column="c.id"
                        )
                    ],
                    right_alias="c"
                )
            ],
            aggregations=[]
        )
        
        sql_query = compiler.compile(plan)
        
        assert "read_parquet('data.parquet') AS p" in sql_query.sql
        assert "INNER JOIN read_csv_auto('data.csv') AS c" in sql_query.sql
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_compile_with_window_functions(self):
        """Test compiling query with window functions."""
        capabilities = EngineCapabilities()
        compiler = DuckDBQueryCompiler(capabilities)
        
        plan = LogicalPlan(
            operations=[
                Operation(
                    type=OperationType.WINDOW,
                    parameters={
                        "function": "ROW_NUMBER",
                        "column": "",
                        "partition_by": ["category"],
                        "order_by": [{"column": "amount", "direction": "DESC"}],
                        "alias": "row_num"
                    }
                )
            ],
            data_sources=[DataSource(name="sales", type="table", connection="duckdb", schema="main")],
            filters=[],
            joins=[],
            aggregations=[]
        )
        
        sql_query = compiler.compile(plan)
        
        assert "ROW_NUMBER() OVER (PARTITION BY category ORDER BY amount DESC) AS row_num" in sql_query.sql
    
    def test_compile_without_duckdb(self, sample_logical_plan):
        """Test compilation when DuckDB is not available."""
        with patch('query_engine.adapters.duckdb_adapter.DUCKDB_AVAILABLE', False):
            capabilities = EngineCapabilities()
            compiler = DuckDBQueryCompiler(capabilities)
            
            with pytest.raises(UnsupportedOperationError) as exc_info:
                compiler.compile(sample_logical_plan)
            
            assert "DuckDB not available" in str(exc_info.value)


class TestDuckDBAdapter:
    """Test DuckDB adapter functionality."""
    
    def test_adapter_properties(self, duckdb_adapter):
        """Test adapter basic properties."""
        assert duckdb_adapter.engine_name == "duckdb"
        
        if DUCKDB_AVAILABLE:
            assert duckdb_adapter.engine_version != "unavailable"
        else:
            assert duckdb_adapter.engine_version == "unavailable"
    
    def test_capabilities(self, duckdb_adapter):
        """Test adapter capabilities."""
        capabilities = duckdb_adapter.capabilities
        
        assert isinstance(capabilities, EngineCapabilities)
        assert capabilities.supports_cte is True
        assert capabilities.supports_window_functions is True
        assert capabilities.supports_recursive_cte is True
        assert capabilities.supports_lateral_joins is True
        assert capabilities.supports_parallel_execution is True
        
        # Check for DuckDB-specific data types
        assert 'ARRAY' in capabilities.supported_data_types
        assert 'JSON' in capabilities.supported_data_types
        assert 'STRUCT' in capabilities.supported_data_types
        
        # Check for analytical functions
        assert 'array_agg' in capabilities.supported_functions
        assert 'read_parquet' in capabilities.supported_functions
        assert 'read_csv' in capabilities.supported_functions
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_connect(self, duckdb_adapter):
        """Test adapter connection."""
        assert duckdb_adapter.connect() is True
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_compile_sql(self, duckdb_adapter, sample_logical_plan):
        """Test SQL compilation."""
        sql_query = duckdb_adapter.compile_sql(sample_logical_plan)
        
        assert isinstance(sql_query, SQLQuery)
        assert sql_query.engine == "duckdb"
        assert "SELECT" in sql_query.sql
        assert "FROM" in sql_query.sql
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_execute_query_simple(self, duckdb_adapter):
        """Test executing a simple query."""
        sql_query = SQLQuery(
            sql="SELECT 1 as test_col, 'hello' as text_col",
            parameters={},
            engine="duckdb"
        )
        
        result = duckdb_adapter.execute_query(sql_query)
        
        assert result.engine == "duckdb"
        assert result.row_count == 1
        assert len(result.data) == 1
        assert result.data[0]["test_col"] == 1
        assert result.data[0]["text_col"] == "hello"
        assert result.execution_time_ms > 0
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_execute_query_with_parameters(self, duckdb_adapter):
        """Test executing query with parameters."""
        sql_query = SQLQuery(
            sql="SELECT $1 as param_col, $2 as param2_col",
            parameters={"param_0": 42, "param_1": "test"},
            engine="duckdb"
        )
        
        result = duckdb_adapter.execute_query(sql_query)
        
        assert result.row_count == 1
        assert result.data[0]["param_col"] == 42
        assert result.data[0]["param2_col"] == "test"
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_execute_query_create_and_select(self, duckdb_adapter):
        """Test creating a table and selecting from it."""
        # Create table
        create_sql = SQLQuery(
            sql="CREATE TABLE test_table (id INTEGER, name VARCHAR, value DOUBLE)",
            parameters={},
            engine="duckdb"
        )
        duckdb_adapter.execute_query(create_sql)
        
        # Insert data
        insert_sql = SQLQuery(
            sql="INSERT INTO test_table VALUES (1, 'Alice', 100.5), (2, 'Bob', 200.7)",
            parameters={},
            engine="duckdb"
        )
        duckdb_adapter.execute_query(insert_sql)
        
        # Select data
        select_sql = SQLQuery(
            sql="SELECT * FROM test_table ORDER BY id",
            parameters={},
            engine="duckdb"
        )
        
        result = duckdb_adapter.execute_query(select_sql)
        
        assert result.row_count == 2
        assert result.data[0]["id"] == 1
        assert result.data[0]["name"] == "Alice"
        assert result.data[0]["value"] == 100.5
        assert result.data[1]["id"] == 2
        assert result.data[1]["name"] == "Bob"
        assert result.data[1]["value"] == 200.7
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_execute_query_error_handling(self, duckdb_adapter):
        """Test query execution error handling."""
        # Test syntax error
        sql_query = SQLQuery(
            sql="INVALID SQL SYNTAX",
            parameters={},
            engine="duckdb"
        )
        
        with pytest.raises(QueryExecutionError) as exc_info:
            duckdb_adapter.execute_query(sql_query)
        
        assert "SYNTAX_ERROR" in str(exc_info.value)
        
        # Test table not found
        sql_query = SQLQuery(
            sql="SELECT * FROM nonexistent_table",
            parameters={},
            engine="duckdb"
        )
        
        with pytest.raises(QueryExecutionError) as exc_info:
            duckdb_adapter.execute_query(sql_query)
        
        assert "TABLE_NOT_FOUND" in str(exc_info.value)
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_get_schema_info(self, duckdb_adapter):
        """Test getting schema information."""
        # Create a test table first
        create_sql = SQLQuery(
            sql="CREATE TABLE schema_test (id INTEGER, name VARCHAR(50))",
            parameters={},
            engine="duckdb"
        )
        duckdb_adapter.execute_query(create_sql)
        
        schema_info = duckdb_adapter.get_schema_info()
        
        assert hasattr(schema_info, 'tables')
        assert hasattr(schema_info, 'views')
        assert hasattr(schema_info, 'columns')
        
        # Check if our test table is in the schema
        table_names = [table['name'] for table in schema_info.tables]
        assert 'schema_test' in table_names
        
        # Check column information
        assert 'schema_test' in schema_info.columns
        columns = schema_info.columns['schema_test']
        assert len(columns) == 2
        
        column_names = [col['name'] for col in columns]
        assert 'id' in column_names
        assert 'name' in column_names
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_estimate_query_cost(self, duckdb_adapter, sample_logical_plan):
        """Test query cost estimation."""
        cost_estimate = duckdb_adapter.estimate_query_cost(sample_logical_plan)
        
        assert hasattr(cost_estimate, 'estimated_cost')
        assert hasattr(cost_estimate, 'estimated_rows')
        assert hasattr(cost_estimate, 'estimated_bytes')
        assert hasattr(cost_estimate, 'execution_time_ms')
        assert cost_estimate.engine == "duckdb"
        assert cost_estimate.estimated_cost > 0
    
    def test_execute_query_without_duckdb(self, duckdb_adapter):
        """Test query execution when DuckDB is not available."""
        with patch('query_engine.adapters.duckdb_adapter.DUCKDB_AVAILABLE', False):
            sql_query = SQLQuery(
                sql="SELECT 1",
                parameters={},
                engine="duckdb"
            )
            
            with pytest.raises(QueryExecutionError) as exc_info:
                duckdb_adapter.execute_query(sql_query)
            
            assert "DuckDB not available" in str(exc_info.value)
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_async_query_operations(self, duckdb_adapter):
        """Test asynchronous query operations."""
        sql_query = SQLQuery(
            sql="SELECT 1 as test",
            parameters={},
            engine="duckdb"
        )
        
        # Execute async (returns immediately with query ID)
        query_id = duckdb_adapter.execute_query_async(sql_query)
        assert query_id is not None
        
        # Check status (should be completed for DuckDB)
        status = duckdb_adapter.get_query_status(query_id)
        assert status["status"] == "completed"
        assert status["query_id"] == query_id
        
        # Cancel query (should return False for DuckDB)
        cancelled = duckdb_adapter.cancel_query(query_id)
        assert cancelled is False
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_health_check(self, duckdb_adapter):
        """Test adapter health check."""
        health = duckdb_adapter.health_check()
        
        assert isinstance(health, dict)
        assert "healthy" in health
        assert "engine" in health
        assert "version" in health
        assert "timestamp" in health
        assert health["engine"] == "duckdb"
        assert health["healthy"] is True


class TestDuckDBFileSupport:
    """Test DuckDB file-based data source support."""
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_csv_file_support(self, duckdb_adapter):
        """Test CSV file reading support."""
        # Create a temporary CSV file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            f.write("id,name,value\n")
            f.write("1,Alice,100\n")
            f.write("2,Bob,200\n")
            csv_path = f.name
        
        try:
            sql_query = SQLQuery(
                sql=f"SELECT * FROM read_csv_auto('{csv_path}') ORDER BY id",
                parameters={},
                engine="duckdb"
            )
            
            result = duckdb_adapter.execute_query(sql_query)
            
            assert result.row_count == 2
            assert result.data[0]["id"] == 1
            assert result.data[0]["name"] == "Alice"
            assert result.data[0]["value"] == 100
            
        finally:
            os.unlink(csv_path)
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_json_file_support(self, duckdb_adapter):
        """Test JSON file reading support."""
        # Create a temporary JSON file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write('{"id": 1, "name": "Alice", "value": 100}\n')
            f.write('{"id": 2, "name": "Bob", "value": 200}\n')
            json_path = f.name
        
        try:
            sql_query = SQLQuery(
                sql=f"SELECT * FROM read_json_auto('{json_path}') ORDER BY id",
                parameters={},
                engine="duckdb"
            )
            
            result = duckdb_adapter.execute_query(sql_query)
            
            assert result.row_count == 2
            assert result.data[0]["id"] == 1
            assert result.data[0]["name"] == "Alice"
            
        finally:
            os.unlink(json_path)


class TestDuckDBAnalyticalFeatures:
    """Test DuckDB analytical and columnar processing features."""
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_array_aggregation(self, duckdb_adapter):
        """Test array aggregation functions."""
        # Create test data
        create_sql = SQLQuery(
            sql="CREATE TABLE array_test (category VARCHAR, value INTEGER)",
            parameters={},
            engine="duckdb"
        )
        duckdb_adapter.execute_query(create_sql)
        
        insert_sql = SQLQuery(
            sql="INSERT INTO array_test VALUES ('A', 1), ('A', 2), ('B', 3), ('B', 4)",
            parameters={},
            engine="duckdb"
        )
        duckdb_adapter.execute_query(insert_sql)
        
        # Test array aggregation
        select_sql = SQLQuery(
            sql="SELECT category, ARRAY_AGG(value) as values FROM array_test GROUP BY category ORDER BY category",
            parameters={},
            engine="duckdb"
        )
        
        result = duckdb_adapter.execute_query(select_sql)
        
        assert result.row_count == 2
        assert result.data[0]["category"] == "A"
        assert set(result.data[0]["values"]) == {1, 2}
        assert result.data[1]["category"] == "B"
        assert set(result.data[1]["values"]) == {3, 4}
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_window_functions(self, duckdb_adapter):
        """Test window functions for analytical queries."""
        # Create test data
        create_sql = SQLQuery(
            sql="CREATE TABLE window_test (id INTEGER, category VARCHAR, value INTEGER)",
            parameters={},
            engine="duckdb"
        )
        duckdb_adapter.execute_query(create_sql)
        
        insert_sql = SQLQuery(
            sql="""INSERT INTO window_test VALUES 
                   (1, 'A', 100), (2, 'A', 200), (3, 'B', 150), (4, 'B', 250)""",
            parameters={},
            engine="duckdb"
        )
        duckdb_adapter.execute_query(insert_sql)
        
        # Test window functions
        select_sql = SQLQuery(
            sql="""SELECT id, category, value,
                          ROW_NUMBER() OVER (PARTITION BY category ORDER BY value) as row_num,
                          SUM(value) OVER (PARTITION BY category) as category_total
                   FROM window_test ORDER BY id""",
            parameters={},
            engine="duckdb"
        )
        
        result = duckdb_adapter.execute_query(select_sql)
        
        assert result.row_count == 4
        
        # Check row numbering within categories
        category_a_rows = [row for row in result.data if row["category"] == "A"]
        assert len(category_a_rows) == 2
        assert category_a_rows[0]["row_num"] == 1  # value 100
        assert category_a_rows[1]["row_num"] == 2  # value 200
        
        # Check category totals
        assert all(row["category_total"] == 300 for row in category_a_rows)  # 100 + 200
        
        category_b_rows = [row for row in result.data if row["category"] == "B"]
        assert all(row["category_total"] == 400 for row in category_b_rows)  # 150 + 250
    
    @pytest.mark.skipif(not DUCKDB_AVAILABLE, reason="DuckDB not available")
    def test_complex_analytical_query(self, duckdb_adapter):
        """Test complex analytical query with multiple features."""
        # Create sales data
        create_sql = SQLQuery(
            sql="""CREATE TABLE sales_data (
                       date DATE, 
                       product VARCHAR, 
                       category VARCHAR, 
                       amount DECIMAL(10,2),
                       quantity INTEGER
                   )""",
            parameters={},
            engine="duckdb"
        )
        duckdb_adapter.execute_query(create_sql)
        
        insert_sql = SQLQuery(
            sql="""INSERT INTO sales_data VALUES 
                   ('2023-01-01', 'Product A', 'Electronics', 100.00, 2),
                   ('2023-01-02', 'Product B', 'Electronics', 150.00, 1),
                   ('2023-01-03', 'Product C', 'Clothing', 75.00, 3),
                   ('2023-01-04', 'Product A', 'Electronics', 100.00, 1),
                   ('2023-01-05', 'Product D', 'Clothing', 50.00, 2)""",
            parameters={},
            engine="duckdb"
        )
        duckdb_adapter.execute_query(insert_sql)
        
        # Simpler analytical query to avoid memory issues
        analytical_sql = SQLQuery(
            sql="""
                SELECT 
                    category,
                    SUM(amount) as total_revenue,
                    AVG(amount) as avg_revenue,
                    COUNT(*) as transaction_count,
                    RANK() OVER (ORDER BY SUM(amount) DESC) as revenue_rank
                FROM sales_data
                GROUP BY category
                ORDER BY total_revenue DESC
            """,
            parameters={},
            engine="duckdb"
        )
        
        result = duckdb_adapter.execute_query(analytical_sql)
        
        assert result.row_count == 2
        
        # Electronics should have higher revenue
        electronics_row = next(row for row in result.data if row["category"] == "Electronics")
        clothing_row = next(row for row in result.data if row["category"] == "Clothing")
        
        assert electronics_row["total_revenue"] > clothing_row["total_revenue"]
        assert electronics_row["revenue_rank"] == 1
        assert clothing_row["revenue_rank"] == 2


if __name__ == "__main__":
    pytest.main([__file__])