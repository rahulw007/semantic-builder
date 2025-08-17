"""
Comprehensive test suite for Snowflake adapter implementation.
Tests SQL compilation, connection management, authentication, and error handling.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

# Mock snowflake connector before importing the adapter
with patch.dict('sys.modules', {
    'snowflake': MagicMock(),
    'snowflake.connector': MagicMock(),
    'snowflake.connector.errors': MagicMock()
}):
    from query_engine.adapters.snowflake_adapter import (
        SnowflakeAdapter, SnowflakeConnectionManager, SnowflakeQueryCompiler,
        SNOWFLAKE_AVAILABLE
    )

from query_engine.adapters.base import ConnectionConfig, EngineCapabilities
from query_engine.adapters.exceptions import (
    QueryExecutionError, UnsupportedOperationError, ConnectionError,
    AuthenticationError, QueryTimeoutError
)
from query_engine.query_models import (
    LogicalPlan, SQLQuery, Operation, Filter, Join, Aggregation, DataSource,
    OperationType, FilterOperator, JoinType, AggregationFunction
)


class TestSnowflakeConnectionManager:
    """Test Snowflake connection management and authentication."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.config = ConnectionConfig(
            host="account.snowflakecomputing.com",
            database="TEST_DB",
            username="test_user",
            password="test_password",
            schema="PUBLIC",
            options={
                'account': 'test_account',
                'warehouse': 'TEST_WH',
                'role': 'TEST_ROLE'
            }
        )
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_basic_connection(self, mock_connect):
        """Test basic Snowflake connection."""
        mock_conn = Mock()
        mock_connect.return_value = mock_conn
        
        manager = SnowflakeConnectionManager(self.config)
        connection = manager.create_connection()
        
        assert connection == mock_conn
        mock_connect.assert_called_once()
        
        # Verify connection parameters
        call_args = mock_connect.call_args[1]
        assert call_args['account'] == 'test_account'
        assert call_args['user'] == 'test_user'
        assert call_args['password'] == 'test_password'
        assert call_args['database'] == 'TEST_DB'
        assert call_args['schema'] == 'PUBLIC'
        assert call_args['warehouse'] == 'TEST_WH'
        assert call_args['role'] == 'TEST_ROLE'
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_oauth_authentication(self, mock_connect):
        """Test OAuth authentication method."""
        oauth_config = ConnectionConfig(
            database="TEST_DB",
            username="test_user",
            options={
                'account': 'test_account',
                'authenticator': 'oauth',
                'oauth_token': 'test_token'
            }
        )
        
        mock_conn = Mock()
        mock_connect.return_value = mock_conn
        
        manager = SnowflakeConnectionManager(oauth_config)
        manager.create_connection()
        
        call_args = mock_connect.call_args[1]
        assert call_args['authenticator'] == 'oauth'
        assert call_args['token'] == 'test_token'
        assert 'password' not in call_args
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_keypair_authentication(self, mock_connect):
        """Test key pair authentication method."""
        keypair_config = ConnectionConfig(
            database="TEST_DB",
            username="test_user",
            options={
                'account': 'test_account',
                'authenticator': 'keypair',
                'private_key': 'test_private_key'
            }
        )
        
        mock_conn = Mock()
        mock_connect.return_value = mock_conn
        
        manager = SnowflakeConnectionManager(keypair_config)
        manager.create_connection()
        
        call_args = mock_connect.call_args[1]
        assert call_args['private_key'] == 'test_private_key'
        assert 'password' not in call_args
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_connection_error_handling(self, mock_connect):
        """Test connection error handling."""
        mock_connect.side_effect = Exception("Connection failed")
        
        manager = SnowflakeConnectionManager(self.config)
        
        with pytest.raises(ConnectionError) as exc_info:
            manager.create_connection()
        
        assert "Failed to connect to Snowflake" in str(exc_info.value)
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_authentication_error_handling(self, mock_connect):
        """Test authentication error handling."""
        mock_connect.side_effect = Exception("Authentication failed")
        
        manager = SnowflakeConnectionManager(self.config)
        
        with pytest.raises(AuthenticationError) as exc_info:
            manager.create_connection()
        
        assert "Snowflake authentication failed" in str(exc_info.value)
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_session_parameters(self, mock_connect):
        """Test setting session parameters."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        manager = SnowflakeConnectionManager(self.config)
        manager.set_session_parameter('QUERY_TAG', 'test_tag')
        
        connection = manager.create_connection()
        
        # Verify session parameter was set
        mock_cursor.execute.assert_called_with("ALTER SESSION SET QUERY_TAG = %s", ('test_tag',))
        mock_cursor.close.assert_called_once()
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', False)
    def test_snowflake_unavailable(self):
        """Test behavior when Snowflake connector is not available."""
        manager = SnowflakeConnectionManager(self.config)
        
        with pytest.raises(ConnectionError) as exc_info:
            manager.create_connection()
        
        assert "Snowflake connector not available" in str(exc_info.value)


class TestSnowflakeQueryCompiler:
    """Test Snowflake SQL query compilation."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.capabilities = EngineCapabilities(
            supports_cte=True,
            supports_window_functions=True,
            supports_recursive_cte=True,
            supports_lateral_joins=True
        )
        self.compiler = SnowflakeQueryCompiler(self.capabilities)
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    def test_simple_select_compilation(self):
        """Test compilation of simple SELECT query."""
        data_source = DataSource(name="users", type="table", connection="snowflake", schema="PUBLIC")
        select_op = Operation(
            type=OperationType.SELECT,
            parameters={"columns": ["id", "name", "email"]}
        )
        
        plan = LogicalPlan(
            operations=[select_op],
            data_sources=[data_source],
            filters=[],
            joins=[],
            aggregations=[]
        )
        
        sql_query = self.compiler.compile(plan)
        
        assert "SELECT id, name, email" in sql_query.sql
        assert "FROM PUBLIC.users" in sql_query.sql
        assert sql_query.engine == "snowflake"
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    def test_select_with_database_schema_table(self):
        """Test SELECT with full database.schema.table format."""
        data_source = DataSource(
            name="users", 
            type="table", 
            connection="snowflake", 
            schema="PUBLIC"
        )
        data_source.database = "TEST_DB"  # Add database attribute
        
        select_op = Operation(
            type=OperationType.SELECT,
            parameters={"columns": ["*"]}
        )
        
        plan = LogicalPlan(
            operations=[select_op],
            data_sources=[data_source],
            filters=[],
            joins=[],
            aggregations=[]
        )
        
        sql_query = self.compiler.compile(plan)
        
        assert "FROM TEST_DB.PUBLIC.users" in sql_query.sql
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    def test_select_with_filters(self):
        """Test SELECT with WHERE clause and parameter binding."""
        data_source = DataSource(name="users", type="table", connection="snowflake")
        select_op = Operation(
            type=OperationType.SELECT,
            parameters={"columns": ["*"]}
        )
        filter_op = Filter(
            column="age",
            operator=FilterOperator.GREATER_THAN,
            value=25
        )
        
        plan = LogicalPlan(
            operations=[select_op],
            data_sources=[data_source],
            filters=[filter_op],
            joins=[],
            aggregations=[]
        )
        
        sql_query = self.compiler.compile(plan)
        
        assert "WHERE age > %(param_0)s" in sql_query.sql
        assert sql_query.parameters["param_0"] == 25
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    def test_ilike_filter(self):
        """Test ILIKE filter for case-insensitive matching."""
        data_source = DataSource(name="products", type="table", connection="snowflake")
        select_op = Operation(
            type=OperationType.SELECT,
            parameters={"columns": ["*"]}
        )
        filter_op = Filter(
            column="name",
            operator=FilterOperator.LIKE,  # Will be converted to ILIKE in Snowflake
            value="%laptop%"
        )
        
        plan = LogicalPlan(
            operations=[select_op],
            data_sources=[data_source],
            filters=[filter_op],
            joins=[],
            aggregations=[]
        )
        
        sql_query = self.compiler.compile(plan)
        
        # Should use LIKE (Snowflake supports both LIKE and ILIKE)
        assert "name LIKE %(param_0)s" in sql_query.sql
        assert sql_query.parameters["param_0"] == "%laptop%"
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    def test_in_filter_with_list(self):
        """Test IN filter with list of values."""
        data_source = DataSource(name="products", type="table", connection="snowflake")
        select_op = Operation(
            type=OperationType.SELECT,
            parameters={"columns": ["*"]}
        )
        filter_op = Filter(
            column="category",
            operator=FilterOperator.IN,
            value=["electronics", "books", "clothing"]
        )
        
        plan = LogicalPlan(
            operations=[select_op],
            data_sources=[data_source],
            filters=[filter_op],
            joins=[],
            aggregations=[]
        )
        
        sql_query = self.compiler.compile(plan)
        
        assert "category IN (%(param_0)s, %(param_1)s, %(param_2)s)" in sql_query.sql
        assert sql_query.parameters["param_0"] == "electronics"
        assert sql_query.parameters["param_1"] == "books"
        assert sql_query.parameters["param_2"] == "clothing"
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    def test_aggregation_functions(self):
        """Test aggregation function compilation."""
        data_source = DataSource(name="orders", type="table", connection="snowflake")
        
        count_agg = Aggregation(
            function=AggregationFunction.COUNT,
            column="id",
            alias="order_count"
        )
        
        sum_agg = Aggregation(
            function=AggregationFunction.SUM,
            column="amount",
            alias="total_amount"
        )
        
        plan = LogicalPlan(
            operations=[],
            data_sources=[data_source],
            filters=[],
            joins=[],
            aggregations=[count_agg, sum_agg]
        )
        
        sql_query = self.compiler.compile(plan)
        
        assert "COUNT(id) AS order_count" in sql_query.sql
        assert "SUM(amount) AS total_amount" in sql_query.sql
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    def test_distinct_count_aggregation(self):
        """Test DISTINCT COUNT aggregation."""
        data_source = DataSource(name="users", type="table", connection="snowflake")
        
        distinct_count_agg = Aggregation(
            function=AggregationFunction.DISTINCT_COUNT,
            column="email",
            alias="unique_emails"
        )
        
        plan = LogicalPlan(
            operations=[],
            data_sources=[data_source],
            filters=[],
            joins=[],
            aggregations=[distinct_count_agg]
        )
        
        sql_query = self.compiler.compile(plan)
        
        assert "COUNT(DISTINCT email) AS unique_emails" in sql_query.sql
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    def test_window_functions(self):
        """Test window function compilation."""
        data_source = DataSource(name="sales", type="table", connection="snowflake")
        
        window_op = Operation(
            type=OperationType.WINDOW,
            parameters={
                "function": "ROW_NUMBER",
                "column": "*",
                "partition_by": ["region"],
                "order_by": [{"column": "sales_date", "direction": "DESC"}],
                "alias": "row_num"
            }
        )
        
        plan = LogicalPlan(
            operations=[window_op],
            data_sources=[data_source],
            filters=[],
            joins=[],
            aggregations=[]
        )
        
        sql_query = self.compiler.compile(plan)
        
        expected = "ROW_NUMBER(*) OVER (PARTITION BY region ORDER BY sales_date DESC) AS row_num"
        assert expected in sql_query.sql
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    def test_joins_compilation(self):
        """Test JOIN compilation."""
        users_source = DataSource(name="users", type="table", connection="snowflake", alias="u")
        select_op = Operation(
            type=OperationType.SELECT,
            parameters={"columns": ["u.name", "p.title"]}
        )
        
        join_condition = Mock()
        join_condition.left_column = "u.id"
        join_condition.operator = "="
        join_condition.right_column = "p.user_id"
        
        join_op = Join(
            type=JoinType.LEFT,
            right_table="posts",
            right_alias="p",
            conditions=[join_condition]
        )
        
        plan = LogicalPlan(
            operations=[select_op],
            data_sources=[users_source],
            filters=[],
            joins=[join_op],
            aggregations=[]
        )
        
        sql_query = self.compiler.compile(plan)
        
        assert "LEFT JOIN posts AS p ON u.id = p.user_id" in sql_query.sql
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', False)
    def test_compilation_without_snowflake(self):
        """Test compilation fails when Snowflake is not available."""
        data_source = DataSource(name="users", type="table", connection="snowflake")
        select_op = Operation(
            type=OperationType.SELECT,
            parameters={"columns": ["*"]}
        )
        
        plan = LogicalPlan(
            operations=[select_op],
            data_sources=[data_source],
            filters=[],
            joins=[],
            aggregations=[]
        )
        
        with pytest.raises(UnsupportedOperationError) as exc_info:
            self.compiler.compile(plan)
        
        assert "Snowflake connector not available" in str(exc_info.value)


class TestSnowflakeAdapter:
    """Test Snowflake adapter functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.config = ConnectionConfig(
            database="TEST_DB",
            username="test_user",
            password="test_password",
            schema="PUBLIC",
            options={
                'account': 'test_account',
                'warehouse': 'TEST_WH'
            }
        )
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    def test_adapter_properties(self):
        """Test adapter basic properties."""
        adapter = SnowflakeAdapter(self.config)
        
        assert adapter.engine_name == "snowflake"
        assert isinstance(adapter.capabilities, EngineCapabilities)
        assert adapter.capabilities.supports_cte
        assert adapter.capabilities.supports_window_functions
        assert adapter.capabilities.supports_lateral_joins
        assert adapter.capabilities.supports_result_caching
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_connection_management(self, mock_connect):
        """Test connection and disconnection."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_cursor.fetchone.return_value = [1]
        mock_connect.return_value = mock_conn
        
        adapter = SnowflakeAdapter(self.config)
        
        assert adapter.connect()
        adapter.disconnect()  # Should not raise error
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_engine_version(self, mock_connect):
        """Test engine version retrieval."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_cursor.fetchone.return_value = ["7.12.0"]
        mock_connect.return_value = mock_conn
        
        adapter = SnowflakeAdapter(self.config)
        version = adapter.engine_version
        
        mock_cursor.execute.assert_called_with("SELECT CURRENT_VERSION()")
        assert version == "7.12.0"
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', False)
    def test_engine_version_unavailable(self):
        """Test engine version when Snowflake is unavailable."""
        adapter = SnowflakeAdapter(self.config)
        assert adapter.engine_version == "unavailable"
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_query_execution(self, mock_connect):
        """Test successful query execution."""
        # Mock connection and cursor
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        # Mock query results
        mock_cursor.fetchall.return_value = [
            {"id": 1, "name": "John", "email": "john@example.com"},
            {"id": 2, "name": "Jane", "email": "jane@example.com"}
        ]
        
        # Mock cursor description
        mock_desc = Mock()
        mock_desc.name = "id"
        mock_desc.type_code = 0  # NUMBER
        mock_cursor.description = [mock_desc]
        
        # Mock query statistics
        mock_cursor.sfqid = "test_query_id"
        
        adapter = SnowflakeAdapter(self.config)
        
        sql_query = SQLQuery(
            sql="SELECT * FROM users WHERE age > %(age)s",
            parameters={"age": 25},
            engine="snowflake"
        )
        
        result = adapter.execute_query(sql_query)
        
        assert result.engine == "snowflake"
        assert result.row_count == 2
        assert len(result.data) == 2
        assert result.data[0]["name"] == "John"
        assert result.query_id == "test_query_id"
        assert result.execution_time_ms > 0
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', False)
    def test_query_execution_unavailable(self):
        """Test query execution when Snowflake is unavailable."""
        adapter = SnowflakeAdapter(self.config)
        
        sql_query = SQLQuery(
            sql="SELECT * FROM users",
            parameters={},
            engine="snowflake"
        )
        
        with pytest.raises(QueryExecutionError) as exc_info:
            adapter.execute_query(sql_query)
        
        assert "Snowflake connector not available" in str(exc_info.value)
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_programming_error_handling(self, mock_connect):
        """Test handling of Snowflake programming errors."""
        from backend.query_engine.adapters.snowflake_adapter import ProgrammingError
        
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        # Mock programming error
        error = ProgrammingError("Table 'NONEXISTENT' does not exist")
        error.errno = 2003
        mock_cursor.execute.side_effect = error
        
        adapter = SnowflakeAdapter(self.config)
        
        sql_query = SQLQuery(
            sql="SELECT * FROM nonexistent",
            parameters={},
            engine="snowflake"
        )
        
        with pytest.raises(QueryExecutionError) as exc_info:
            adapter.execute_query(sql_query)
        
        assert "OBJECT_NOT_FOUND" in str(exc_info.value)
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_timeout_error_handling(self, mock_connect):
        """Test handling of query timeout errors."""
        from backend.query_engine.adapters.snowflake_adapter import OperationalError
        
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        # Mock timeout error
        mock_cursor.execute.side_effect = OperationalError("Query execution timeout")
        
        adapter = SnowflakeAdapter(self.config)
        
        sql_query = SQLQuery(
            sql="SELECT * FROM large_table",
            parameters={},
            engine="snowflake"
        )
        
        with pytest.raises(QueryTimeoutError) as exc_info:
            adapter.execute_query(sql_query)
        
        assert "Query execution timed out" in str(exc_info.value)
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_async_query_execution(self, mock_connect):
        """Test asynchronous query execution."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        # Mock async execution
        mock_cursor.sfqid = "async_query_id_123"
        
        adapter = SnowflakeAdapter(self.config)
        
        sql_query = SQLQuery(
            sql="SELECT COUNT(*) FROM large_table",
            parameters={},
            engine="snowflake"
        )
        
        query_id = adapter.execute_query_async(sql_query)
        
        assert query_id == "async_query_id_123"
        mock_cursor.execute_async.assert_called_once()
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_query_status_check(self, mock_connect):
        """Test checking query status."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        # Mock query history result
        mock_cursor.fetchone.return_value = [
            "query_123", "SELECT * FROM users", "SUCCESS", None, None,
            "2023-01-01 10:00:00", "2023-01-01 10:00:05", 5000, 1024, 100
        ]
        
        adapter = SnowflakeAdapter(self.config)
        status = adapter.get_query_status("query_123")
        
        assert status["status"] == "completed"
        assert status["query_id"] == "query_123"
        assert status["execution_status"] == "SUCCESS"
        assert status["bytes_scanned"] == 1024
        assert status["rows_produced"] == 100
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_query_cancellation(self, mock_connect):
        """Test query cancellation."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        # Mock cancellation result
        mock_cursor.fetchone.return_value = [True]
        
        adapter = SnowflakeAdapter(self.config)
        result = adapter.cancel_query("query_123")
        
        assert result is True
        mock_cursor.execute.assert_called_with("SELECT SYSTEM$CANCEL_QUERY('query_123')")
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_schema_info_retrieval(self, mock_connect):
        """Test schema information retrieval."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        # Mock schema query results
        mock_cursor.fetchall.side_effect = [
            # Tables
            [{
                'database_name': 'TEST_DB',
                'schema_name': 'PUBLIC',
                'table_name': 'USERS',
                'table_type': 'BASE TABLE',
                'ROW_COUNT': 1000,
                'BYTES': 50000,
                'CREATED': '2023-01-01',
                'LAST_ALTERED': '2023-01-02'
            }],
            # Views
            [{
                'database_name': 'TEST_DB',
                'schema_name': 'PUBLIC',
                'view_name': 'USER_VIEW',
                'VIEW_DEFINITION': 'SELECT * FROM USERS',
                'CREATED': '2023-01-01',
                'LAST_ALTERED': '2023-01-02'
            }],
            # Columns
            [{
                'schema_name': 'PUBLIC',
                'table_name': 'USERS',
                'column_name': 'ID',
                'DATA_TYPE': 'NUMBER',
                'IS_NULLABLE': 'NO',
                'COLUMN_DEFAULT': None,
                'ORDINAL_POSITION': 1,
                'NUMERIC_PRECISION': 38,
                'NUMERIC_SCALE': 0,
                'CHARACTER_MAXIMUM_LENGTH': None
            }]
        ]
        
        adapter = SnowflakeAdapter(self.config)
        schema_info = adapter.get_schema_info()
        
        assert len(schema_info.tables) == 1
        assert schema_info.tables[0]['table_name'] == 'USERS'
        assert len(schema_info.views) == 1
        assert schema_info.views[0]['view_name'] == 'USER_VIEW'
        assert 'PUBLIC.USERS' in schema_info.columns
        assert len(schema_info.columns['PUBLIC.USERS']) == 1
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_cost_estimation(self, mock_connect):
        """Test query cost estimation using EXPLAIN."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        # Mock EXPLAIN result
        mock_cursor.fetchall.return_value = [
            {'operation': 'TableScan'},
            {'operation': 'HashJoin'},
            {'operation': 'Aggregate'}
        ]
        
        adapter = SnowflakeAdapter(self.config)
        
        # Create a simple logical plan
        data_source = DataSource(name="users", type="table", connection="snowflake")
        select_op = Operation(
            type=OperationType.SELECT,
            parameters={"columns": ["*"]}
        )
        
        plan = LogicalPlan(
            operations=[select_op],
            data_sources=[data_source],
            filters=[],
            joins=[],
            aggregations=[]
        )
        
        cost_estimate = adapter.estimate_query_cost(plan)
        
        assert cost_estimate.estimated_rows > 0
        assert cost_estimate.estimated_bytes > 0
        assert cost_estimate.estimated_time_ms > 0
        assert 0 <= cost_estimate.complexity_score <= 1
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_sql_validation(self, mock_connect):
        """Test SQL validation using EXPLAIN."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        adapter = SnowflakeAdapter(self.config)
        
        # Test valid SQL
        mock_cursor.fetchall.return_value = []  # EXPLAIN succeeds
        result = adapter.validate_sql("SELECT * FROM users")
        assert result["valid"] is True
        assert len(result["errors"]) == 0
        
        # Test invalid SQL
        from backend.query_engine.adapters.snowflake_adapter import ProgrammingError
        mock_cursor.execute.side_effect = ProgrammingError("Syntax error")
        result = adapter.validate_sql("SELCT * FROM users")
        assert result["valid"] is False
        assert len(result["errors"]) > 0
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    @patch('backend.query_engine.adapters.snowflake_adapter.snowflake.connector.connect')
    def test_table_statistics(self, mock_connect):
        """Test table statistics retrieval."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn
        
        # Mock table stats result
        mock_cursor.fetchone.return_value = {
            'ROW_COUNT': 1000,
            'BYTES': 50000,
            'CREATED': '2023-01-01',
            'LAST_ALTERED': '2023-01-02'
        }
        
        adapter = SnowflakeAdapter(self.config)
        stats = adapter.get_table_stats("users")
        
        assert stats["row_count"] == 1000
        assert stats["size_bytes"] == 50000
        assert stats["created"] == '2023-01-01'
        assert stats["last_updated"] == '2023-01-02'
    
    @patch('backend.query_engine.adapters.snowflake_adapter.SNOWFLAKE_AVAILABLE', True)
    def test_warehouse_and_role_management(self):
        """Test warehouse and role management."""
        adapter = SnowflakeAdapter(self.config)
        
        # Test setting warehouse
        adapter.set_warehouse("NEW_WAREHOUSE")
        
        # Test setting role
        adapter.set_role("NEW_ROLE")
        
        # Verify session parameters were set
        manager = adapter.connection_manager
        assert manager._session_parameters.get('WAREHOUSE') == "NEW_WAREHOUSE"
        assert manager._session_parameters.get('ROLE') == "NEW_ROLE"
    
    def test_type_mapping(self):
        """Test Snowflake type code mapping."""
        adapter = SnowflakeAdapter(self.config)
        
        # Test various type codes
        assert adapter._map_snowflake_type(0) == "NUMBER"
        assert adapter._map_snowflake_type(1) == "REAL"
        assert adapter._map_snowflake_type(2) == "TEXT"
        assert adapter._map_snowflake_type(3) == "DATE"
        assert adapter._map_snowflake_type(4) == "TIMESTAMP"
        assert adapter._map_snowflake_type(5) == "VARIANT"
        assert adapter._map_snowflake_type(13) == "BOOLEAN"
        assert adapter._map_snowflake_type(999) == "UNKNOWN"
    
    def test_value_conversion(self):
        """Test Snowflake value conversion."""
        adapter = SnowflakeAdapter(self.config)
        
        # Test various value types
        assert adapter._convert_snowflake_value(None) is None
        assert adapter._convert_snowflake_value("text") == "text"
        assert adapter._convert_snowflake_value(123) == 123
        assert adapter._convert_snowflake_value({"key": "value"}) == {"key": "value"}
        assert adapter._convert_snowflake_value([1, 2, 3]) == [1, 2, 3]
        
        # Test datetime conversion
        mock_datetime = Mock()
        mock_datetime.isoformat.return_value = "2023-01-01T10:00:00"
        result = adapter._convert_snowflake_value(mock_datetime)
        assert result == "2023-01-01T10:00:00"


if __name__ == "__main__":
    pytest.main([__file__])