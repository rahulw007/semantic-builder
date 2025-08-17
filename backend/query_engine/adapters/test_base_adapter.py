"""
Unit tests for database engine adapters.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from query_engine.adapters.base_adapter import EngineAdapter
from query_engine.adapters.sqlite_adapter import SQLiteAdapter
from query_engine.adapters.snowflake_adapter import SnowflakeAdapter
from query_engine.adapters.duckdb_adapter import DuckDBAdapter
from query_engine.logical_planner import LogicalPlan, Operation, Aggregation, Filter


class TestEngineAdapter:
    """Test cases for base EngineAdapter class."""

    def test_adapter_interface(self):
        """Test that EngineAdapter defines the correct interface."""
        # Should not be able to instantiate abstract base class
        with pytest.raises(TypeError):
            EngineAdapter()

    def test_adapter_methods_are_abstract(self):
        """Test that required methods are abstract."""
        class IncompleteAdapter(EngineAdapter):
            pass

        with pytest.raises(TypeError):
            IncompleteAdapter()


@pytest.mark.django_db
class TestSQLiteAdapter:
    """Test cases for SQLiteAdapter."""

    @pytest.fixture
    def adapter(self):
        """Create SQLiteAdapter instance."""
        return SQLiteAdapter()

    @pytest.fixture
    def sample_logical_plan(self):
        """Create a sample logical plan for testing."""
        return LogicalPlan(
            operations=[
                Operation(type='scan', table='sales'),
                Operation(type='filter', condition='region = "North"'),
                Operation(type='aggregate', function='SUM', column='amount')
            ],
            data_sources=[],
            filters=[Filter(column='region', operator='=', value='North')],
            aggregations=[Aggregation(function='SUM', column='amount', alias='total_amount')]
        )

    def test_connect_in_memory(self, adapter):
        """Test connecting to in-memory SQLite database."""
        connection_params = {'database': ':memory:'}
        connection = adapter.connect(connection_params)
        
        assert connection is not None
        assert hasattr(connection, 'execute')

    def test_connect_file_database(self, adapter, tmp_path):
        """Test connecting to file-based SQLite database."""
        db_file = tmp_path / "test.db"
        connection_params = {'database': str(db_file)}
        connection = adapter.connect(connection_params)
        
        assert connection is not None
        assert db_file.exists()

    def test_compile_sql_simple_select(self, adapter, sample_logical_plan):
        """Test compiling simple SELECT query."""
        sql = adapter.compile_sql(sample_logical_plan)
        
        assert isinstance(sql, str)
        assert 'SELECT' in sql.upper()
        assert 'FROM' in sql.upper()
        assert 'sales' in sql.lower()

    def test_compile_sql_with_aggregation(self, adapter):
        """Test compiling SQL with aggregation."""
        plan = LogicalPlan(
            operations=[
                Operation(type='scan', table='sales'),
                Operation(type='aggregate', function='SUM', column='amount')
            ],
            aggregations=[Aggregation(function='SUM', column='amount', alias='total_amount')],
            data_sources=[]
        )
        
        sql = adapter.compile_sql(plan)
        
        assert 'SUM(' in sql.upper()
        assert 'amount' in sql.lower()

    def test_compile_sql_with_filters(self, adapter):
        """Test compiling SQL with WHERE clause."""
        plan = LogicalPlan(
            operations=[
                Operation(type='scan', table='sales'),
                Operation(type='filter', condition='region = "North"')
            ],
            filters=[Filter(column='region', operator='=', value='North')],
            data_sources=[]
        )
        
        sql = adapter.compile_sql(plan)
        
        assert 'WHERE' in sql.upper()
        assert 'region' in sql.lower()
        assert 'North' in sql

    def test_compile_sql_with_group_by(self, adapter):
        """Test compiling SQL with GROUP BY clause."""
        plan = LogicalPlan(
            operations=[
                Operation(type='scan', table='sales'),
                Operation(type='group_by', columns=['region']),
                Operation(type='aggregate', function='SUM', column='amount')
            ],
            aggregations=[Aggregation(function='SUM', column='amount', alias='total_amount')],
            group_by_columns=['region'],
            data_sources=[]
        )
        
        sql = adapter.compile_sql(plan)
        
        assert 'GROUP BY' in sql.upper()
        assert 'region' in sql.lower()

    @patch('sqlite3.connect')
    def test_execute_query_success(self, mock_connect, adapter):
        """Test successful query execution."""
        # Mock database connection and cursor
        mock_connection = Mock()
        mock_cursor = Mock()
        mock_connection.cursor.return_value = mock_cursor
        mock_cursor.fetchall.return_value = [('North', 100000), ('South', 150000)]
        mock_cursor.description = [('region',), ('total_amount',)]
        mock_connect.return_value = mock_connection

        # Set up adapter connection
        adapter.connection = mock_connection

        sql = "SELECT region, SUM(amount) as total_amount FROM sales GROUP BY region"
        result = adapter.execute_query(sql)

        assert result is not None
        assert 'data' in result
        assert 'metadata' in result
        assert len(result['data']) == 2
        assert result['data'][0] == {'region': 'North', 'total_amount': 100000}

    @patch('sqlite3.connect')
    def test_execute_query_error_handling(self, mock_connect, adapter):
        """Test query execution error handling."""
        mock_connection = Mock()
        mock_cursor = Mock()
        mock_connection.cursor.return_value = mock_cursor
        mock_cursor.execute.side_effect = Exception("SQL Error")
        mock_connect.return_value = mock_connection

        adapter.connection = mock_connection

        with pytest.raises(Exception):
            adapter.execute_query("INVALID SQL")

    def test_get_schema_info(self, adapter):
        """Test retrieving schema information."""
        with patch.object(adapter, 'connection') as mock_connection:
            mock_cursor = Mock()
            mock_connection.cursor.return_value = mock_cursor
            mock_cursor.fetchall.return_value = [
                ('sales', 'table'),
                ('customers', 'table')
            ]

            schema_info = adapter.get_schema_info()

            assert 'tables' in schema_info
            assert len(schema_info['tables']) == 2
            assert 'sales' in [table['name'] for table in schema_info['tables']]

    def test_validate_connection_params(self, adapter):
        """Test connection parameter validation."""
        # Valid params
        valid_params = {'database': 'test.db'}
        assert adapter.validate_connection_params(valid_params) is True

        # Invalid params
        invalid_params = {}
        assert adapter.validate_connection_params(invalid_params) is False

    def test_format_value_for_sql(self, adapter):
        """Test SQL value formatting."""
        # String values
        assert adapter.format_value_for_sql('test') == "'test'"
        
        # Numeric values
        assert adapter.format_value_for_sql(123) == '123'
        assert adapter.format_value_for_sql(123.45) == '123.45'
        
        # Boolean values
        assert adapter.format_value_for_sql(True) == '1'
        assert adapter.format_value_for_sql(False) == '0'
        
        # None values
        assert adapter.format_value_for_sql(None) == 'NULL'


@pytest.mark.django_db
class TestSnowflakeAdapter:
    """Test cases for SnowflakeAdapter."""

    @pytest.fixture
    def adapter(self):
        """Create SnowflakeAdapter instance."""
        return SnowflakeAdapter()

    def test_snowflake_connection_params(self, adapter):
        """Test Snowflake connection parameter validation."""
        valid_params = {
            'account': 'test_account',
            'user': 'test_user',
            'password': 'test_password',
            'warehouse': 'test_warehouse',
            'database': 'test_database',
            'schema': 'test_schema'
        }
        
        assert adapter.validate_connection_params(valid_params) is True

        # Missing required parameter
        invalid_params = {
            'account': 'test_account',
            'user': 'test_user'
            # Missing password, warehouse, etc.
        }
        
        assert adapter.validate_connection_params(invalid_params) is False

    @patch('snowflake.connector.connect')
    def test_snowflake_connect(self, mock_connect, adapter):
        """Test Snowflake connection."""
        mock_connection = Mock()
        mock_connect.return_value = mock_connection

        connection_params = {
            'account': 'test_account',
            'user': 'test_user',
            'password': 'test_password',
            'warehouse': 'test_warehouse',
            'database': 'test_database',
            'schema': 'test_schema'
        }

        connection = adapter.connect(connection_params)

        assert connection == mock_connection
        mock_connect.assert_called_once()

    def test_snowflake_sql_dialect(self, adapter):
        """Test Snowflake-specific SQL compilation."""
        plan = LogicalPlan(
            operations=[
                Operation(type='scan', table='sales'),
                Operation(type='aggregate', function='SUM', column='amount')
            ],
            aggregations=[Aggregation(function='SUM', column='amount', alias='total_amount')],
            data_sources=[]
        )

        sql = adapter.compile_sql(plan)

        # Snowflake uses uppercase for keywords
        assert 'SELECT' in sql
        assert 'FROM' in sql
        # Should handle Snowflake-specific syntax


@pytest.mark.django_db
class TestDuckDBAdapter:
    """Test cases for DuckDBAdapter."""

    @pytest.fixture
    def adapter(self):
        """Create DuckDBAdapter instance."""
        return DuckDBAdapter()

    @patch('duckdb.connect')
    def test_duckdb_connect_in_memory(self, mock_connect, adapter):
        """Test DuckDB in-memory connection."""
        mock_connection = Mock()
        mock_connect.return_value = mock_connection

        connection_params = {'database': ':memory:'}
        connection = adapter.connect(connection_params)

        assert connection == mock_connection
        mock_connect.assert_called_with(':memory:')

    @patch('duckdb.connect')
    def test_duckdb_connect_file(self, mock_connect, adapter):
        """Test DuckDB file-based connection."""
        mock_connection = Mock()
        mock_connect.return_value = mock_connection

        connection_params = {'database': 'test.duckdb'}
        connection = adapter.connect(connection_params)

        assert connection == mock_connection
        mock_connect.assert_called_with('test.duckdb')

    def test_duckdb_analytical_optimizations(self, adapter):
        """Test DuckDB analytical query optimizations."""
        plan = LogicalPlan(
            operations=[
                Operation(type='scan', table='large_table'),
                Operation(type='aggregate', function='COUNT', column='*')
            ],
            aggregations=[Aggregation(function='COUNT', column='*', alias='row_count')],
            data_sources=[]
        )

        sql = adapter.compile_sql(plan)

        # DuckDB should optimize for analytical workloads
        assert 'COUNT(*)' in sql
        # Should include DuckDB-specific optimizations

    def test_duckdb_parquet_support(self, adapter):
        """Test DuckDB Parquet file support."""
        # Test reading from Parquet file
        plan = LogicalPlan(
            operations=[
                Operation(type='scan', table='data.parquet', source_type='parquet')
            ],
            data_sources=[]
        )

        sql = adapter.compile_sql(plan)

        # Should handle Parquet file reading
        assert 'parquet' in sql.lower() or 'data.parquet' in sql

    @patch('duckdb.connect')
    def test_duckdb_execute_analytical_query(self, mock_connect, adapter):
        """Test executing analytical queries in DuckDB."""
        mock_connection = Mock()
        mock_cursor = Mock()
        mock_connection.cursor.return_value = mock_cursor
        mock_cursor.fetchall.return_value = [(1000000,)]
        mock_cursor.description = [('row_count',)]
        mock_connect.return_value = mock_connection

        adapter.connection = mock_connection

        sql = "SELECT COUNT(*) as row_count FROM large_table"
        result = adapter.execute_query(sql)

        assert result is not None
        assert result['data'][0]['row_count'] == 1000000


class TestAdapterFactory:
    """Test cases for adapter factory pattern."""

    def test_get_adapter_by_type(self):
        """Test getting adapter by engine type."""
        from query_engine.adapters.factory import AdapterFactory

        sqlite_adapter = AdapterFactory.get_adapter('sqlite')
        assert isinstance(sqlite_adapter, SQLiteAdapter)

        snowflake_adapter = AdapterFactory.get_adapter('snowflake')
        assert isinstance(snowflake_adapter, SnowflakeAdapter)

        duckdb_adapter = AdapterFactory.get_adapter('duckdb')
        assert isinstance(duckdb_adapter, DuckDBAdapter)

    def test_get_adapter_invalid_type(self):
        """Test getting adapter with invalid type."""
        from query_engine.adapters.factory import AdapterFactory

        with pytest.raises(ValueError):
            AdapterFactory.get_adapter('invalid_engine')

    def test_register_custom_adapter(self):
        """Test registering custom adapter."""
        from query_engine.adapters.factory import AdapterFactory

        class CustomAdapter(EngineAdapter):
            def connect(self, connection_params):
                pass
            
            def compile_sql(self, logical_plan):
                return "SELECT 1"
            
            def execute_query(self, sql):
                return {'data': [], 'metadata': {}}
            
            def get_schema_info(self):
                return {'tables': []}

        AdapterFactory.register_adapter('custom', CustomAdapter)
        custom_adapter = AdapterFactory.get_adapter('custom')
        assert isinstance(custom_adapter, CustomAdapter)