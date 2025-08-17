"""
Integration tests for database adapters with real database connections.
"""
import pytest
import os
import tempfile
from unittest.mock import patch, Mock
from query_engine.adapters.sqlite_adapter import SQLiteAdapter
from query_engine.adapters.duckdb_adapter import DuckDBAdapter
from query_engine.adapters.snowflake_adapter import SnowflakeAdapter
from query_engine.logical_planner import LogicalPlan, Operation, Aggregation, Filter


@pytest.mark.integration
class TestSQLiteAdapterIntegration:
    """Integration tests for SQLite adapter with real database."""
    
    @pytest.fixture
    def adapter(self):
        """Create SQLite adapter instance."""
        return SQLiteAdapter()
    
    @pytest.fixture
    def test_database(self):
        """Create temporary SQLite database with test data."""
        # Create temporary database file
        db_fd, db_path = tempfile.mkstemp(suffix='.db')
        os.close(db_fd)
        
        # Initialize database with test data
        import sqlite3
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Create test table
        cursor.execute('''
            CREATE TABLE sales (
                id INTEGER PRIMARY KEY,
                amount DECIMAL(10,2),
                region TEXT,
                date DATE
            )
        ''')
        
        # Insert test data
        test_data = [
            (1, 100.00, 'North', '2023-01-01'),
            (2, 150.00, 'South', '2023-01-02'),
            (3, 200.00, 'North', '2023-01-03'),
            (4, 120.00, 'East', '2023-01-04'),
            (5, 180.00, 'South', '2023-01-05')
        ]
        
        cursor.executemany(
            'INSERT INTO sales (id, amount, region, date) VALUES (?, ?, ?, ?)',
            test_data
        )
        
        conn.commit()
        conn.close()
        
        yield db_path
        
        # Cleanup
        os.unlink(db_path)
    
    def test_sqlite_connection_and_query_execution(self, adapter, test_database):
        """Test SQLite connection and query execution with real data."""
        # Connect to test database
        connection_params = {'database': test_database}
        connection = adapter.connect(connection_params)
        
        assert connection is not None
        
        # Execute simple query
        sql = "SELECT region, SUM(amount) as total_revenue FROM sales GROUP BY region ORDER BY region"
        result = adapter.execute_query(sql)
        
        assert result is not None
        assert 'data' in result
        assert 'metadata' in result
        
        # Verify data
        data = result['data']
        assert len(data) == 3  # North, South, East
        
        # Check specific values
        region_totals = {row['region']: row['total_revenue'] for row in data}
        assert region_totals['North'] == 300.00  # 100 + 200
        assert region_totals['South'] == 330.00  # 150 + 180
        assert region_totals['East'] == 120.00
        
        # Verify metadata
        metadata = result['metadata']
        assert 'columns' in metadata
        assert 'row_count' in metadata
        assert metadata['row_count'] == 3
    
    def test_sqlite_logical_plan_compilation(self, adapter, test_database):
        """Test compiling logical plan to SQLite SQL."""
        # Connect to database
        connection_params = {'database': test_database}
        adapter.connect(connection_params)
        
        # Create logical plan
        plan = LogicalPlan(
            operations=[
                Operation(type='scan', table='sales'),
                Operation(type='filter', condition='region = "North"'),
                Operation(type='aggregate', function='SUM', column='amount')
            ],
            data_sources=[],
            filters=[Filter(column='region', operator='=', value='North')],
            aggregations=[Aggregation(function='SUM', column='amount', alias='total_amount')]
        )
        
        # Compile to SQL
        sql = adapter.compile_sql(plan)
        
        # Execute compiled SQL
        result = adapter.execute_query(sql)
        
        assert result is not None
        assert len(result['data']) == 1
        assert result['data'][0]['total_amount'] == 300.00
    
    def test_sqlite_schema_introspection(self, adapter, test_database):
        """Test SQLite schema introspection."""
        # Connect to database
        connection_params = {'database': test_database}
        adapter.connect(connection_params)
        
        # Get schema information
        schema_info = adapter.get_schema_info()
        
        assert 'tables' in schema_info
        assert len(schema_info['tables']) >= 1
        
        # Find sales table
        sales_table = next(
            (table for table in schema_info['tables'] if table['name'] == 'sales'),
            None
        )
        
        assert sales_table is not None
        assert 'columns' in sales_table
        
        # Verify columns
        column_names = [col['name'] for col in sales_table['columns']]
        assert 'id' in column_names
        assert 'amount' in column_names
        assert 'region' in column_names
        assert 'date' in column_names
    
    def test_sqlite_error_handling(self, adapter, test_database):
        """Test SQLite error handling."""
        # Connect to database
        connection_params = {'database': test_database}
        adapter.connect(connection_params)
        
        # Execute invalid SQL
        with pytest.raises(Exception):
            adapter.execute_query("SELECT * FROM nonexistent_table")
        
        # Execute SQL with syntax error
        with pytest.raises(Exception):
            adapter.execute_query("SELCT * FROM sales")


@pytest.mark.integration
class TestDuckDBAdapterIntegration:
    """Integration tests for DuckDB adapter."""
    
    @pytest.fixture
    def adapter(self):
        """Create DuckDB adapter instance."""
        return DuckDBAdapter()
    
    def test_duckdb_in_memory_operations(self, adapter):
        """Test DuckDB in-memory operations."""
        # Connect to in-memory database
        connection_params = {'database': ':memory:'}
        connection = adapter.connect(connection_params)
        
        assert connection is not None
        
        # Create test data directly in DuckDB
        setup_sql = """
        CREATE TABLE sales AS 
        SELECT * FROM VALUES 
            (1, 100.00, 'North', '2023-01-01'::DATE),
            (2, 150.00, 'South', '2023-01-02'::DATE),
            (3, 200.00, 'North', '2023-01-03'::DATE)
        AS t(id, amount, region, date)
        """
        
        adapter.execute_query(setup_sql)
        
        # Test analytical query
        sql = """
        SELECT 
            region,
            SUM(amount) as total_revenue,
            AVG(amount) as avg_revenue,
            COUNT(*) as transaction_count
        FROM sales 
        GROUP BY region 
        ORDER BY total_revenue DESC
        """
        
        result = adapter.execute_query(sql)
        
        assert result is not None
        assert len(result['data']) == 2
        
        # Verify analytical results
        north_data = next(row for row in result['data'] if row['region'] == 'North')
        assert north_data['total_revenue'] == 300.00
        assert north_data['avg_revenue'] == 150.00
        assert north_data['transaction_count'] == 2
    
    def test_duckdb_parquet_integration(self, adapter):
        """Test DuckDB Parquet file integration."""
        # Connect to DuckDB
        connection_params = {'database': ':memory:'}
        adapter.connect(connection_params)
        
        # Create test data and export to Parquet (simulated)
        setup_sql = """
        CREATE TABLE test_data AS 
        SELECT 
            i as id,
            random() * 1000 as amount,
            CASE WHEN i % 3 = 0 THEN 'North' 
                 WHEN i % 3 = 1 THEN 'South' 
                 ELSE 'East' END as region
        FROM range(1000) t(i)
        """
        
        adapter.execute_query(setup_sql)
        
        # Test analytical query on large dataset
        analytical_sql = """
        SELECT 
            region,
            COUNT(*) as record_count,
            AVG(amount) as avg_amount,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY amount) as median_amount
        FROM test_data
        GROUP BY region
        ORDER BY region
        """
        
        result = adapter.execute_query(analytical_sql)
        
        assert result is not None
        assert len(result['data']) == 3  # North, South, East
        
        # Verify each region has approximately 333 records
        for row in result['data']:
            assert row['record_count'] > 300
            assert row['record_count'] < 400
    
    def test_duckdb_performance_optimization(self, adapter):
        """Test DuckDB performance optimizations."""
        # Connect to DuckDB
        connection_params = {'database': ':memory:'}
        adapter.connect(connection_params)
        
        # Create larger test dataset
        setup_sql = """
        CREATE TABLE large_sales AS 
        SELECT 
            i as id,
            (random() * 1000)::DECIMAL(10,2) as amount,
            CASE WHEN i % 4 = 0 THEN 'North' 
                 WHEN i % 4 = 1 THEN 'South' 
                 WHEN i % 4 = 2 THEN 'East'
                 ELSE 'West' END as region,
            ('2023-01-01'::DATE + INTERVAL (i % 365) DAY) as date
        FROM range(10000) t(i)
        """
        
        adapter.execute_query(setup_sql)
        
        # Test complex analytical query
        complex_sql = """
        WITH monthly_sales AS (
            SELECT 
                region,
                DATE_TRUNC('month', date) as month,
                SUM(amount) as monthly_total
            FROM large_sales
            GROUP BY region, DATE_TRUNC('month', date)
        ),
        region_stats AS (
            SELECT 
                region,
                AVG(monthly_total) as avg_monthly_sales,
                STDDEV(monthly_total) as stddev_monthly_sales
            FROM monthly_sales
            GROUP BY region
        )
        SELECT 
            region,
            avg_monthly_sales,
            stddev_monthly_sales,
            CASE WHEN stddev_monthly_sales > 0 
                 THEN avg_monthly_sales / stddev_monthly_sales 
                 ELSE NULL END as stability_ratio
        FROM region_stats
        ORDER BY avg_monthly_sales DESC
        """
        
        result = adapter.execute_query(complex_sql)
        
        assert result is not None
        assert len(result['data']) == 4  # Four regions
        
        # Verify execution completed successfully
        assert 'execution_stats' in result
        assert result['execution_stats']['duration'] > 0


@pytest.mark.integration
@pytest.mark.skipif(
    not os.getenv('SNOWFLAKE_ACCOUNT'),
    reason="Snowflake credentials not available"
)
class TestSnowflakeAdapterIntegration:
    """Integration tests for Snowflake adapter (requires credentials)."""
    
    @pytest.fixture
    def adapter(self):
        """Create Snowflake adapter instance."""
        return SnowflakeAdapter()
    
    @pytest.fixture
    def snowflake_connection_params(self):
        """Get Snowflake connection parameters from environment."""
        return {
            'account': os.getenv('SNOWFLAKE_ACCOUNT'),
            'user': os.getenv('SNOWFLAKE_USER'),
            'password': os.getenv('SNOWFLAKE_PASSWORD'),
            'warehouse': os.getenv('SNOWFLAKE_WAREHOUSE', 'COMPUTE_WH'),
            'database': os.getenv('SNOWFLAKE_DATABASE', 'TEST_DB'),
            'schema': os.getenv('SNOWFLAKE_SCHEMA', 'PUBLIC')
        }
    
    def test_snowflake_connection(self, adapter, snowflake_connection_params):
        """Test Snowflake connection."""
        connection = adapter.connect(snowflake_connection_params)
        assert connection is not None
        
        # Test simple query
        result = adapter.execute_query("SELECT 1 as test_value")
        assert result is not None
        assert result['data'][0]['test_value'] == 1
    
    def test_snowflake_warehouse_operations(self, adapter, snowflake_connection_params):
        """Test Snowflake warehouse operations."""
        adapter.connect(snowflake_connection_params)
        
        # Test warehouse status
        result = adapter.execute_query("SELECT CURRENT_WAREHOUSE() as warehouse")
        assert result is not None
        assert result['data'][0]['warehouse'] is not None
        
        # Test database and schema context
        result = adapter.execute_query("""
            SELECT 
                CURRENT_DATABASE() as database,
                CURRENT_SCHEMA() as schema
        """)
        
        assert result is not None
        assert result['data'][0]['database'] is not None
        assert result['data'][0]['schema'] is not None
    
    def test_snowflake_sql_dialect(self, adapter, snowflake_connection_params):
        """Test Snowflake SQL dialect features."""
        adapter.connect(snowflake_connection_params)
        
        # Test Snowflake-specific functions
        snowflake_sql = """
        SELECT 
            CURRENT_TIMESTAMP() as current_time,
            DATEADD(day, 1, CURRENT_DATE()) as tomorrow,
            PARSE_JSON('{"key": "value"}') as json_data
        """
        
        result = adapter.execute_query(snowflake_sql)
        assert result is not None
        assert 'current_time' in result['data'][0]
        assert 'tomorrow' in result['data'][0]
        assert 'json_data' in result['data'][0]


@pytest.mark.integration
class TestCrossEngineConsistency:
    """Test query consistency across different database engines."""
    
    def test_aggregation_consistency(self):
        """Test that aggregation queries produce consistent results."""
        # Test data
        test_data = [
            {'region': 'North', 'amount': 100.00},
            {'region': 'South', 'amount': 150.00},
            {'region': 'North', 'amount': 200.00},
            {'region': 'East', 'amount': 120.00}
        ]
        
        expected_results = {
            'North': 300.00,
            'South': 150.00,
            'East': 120.00
        }
        
        # Test with SQLite
        sqlite_adapter = SQLiteAdapter()
        sqlite_results = self._test_aggregation_on_engine(
            sqlite_adapter, test_data, ':memory:'
        )
        
        # Test with DuckDB
        duckdb_adapter = DuckDBAdapter()
        duckdb_results = self._test_aggregation_on_engine(
            duckdb_adapter, test_data, ':memory:'
        )
        
        # Compare results
        assert len(sqlite_results) == len(duckdb_results)
        
        for sqlite_row, duckdb_row in zip(sqlite_results, duckdb_results):
            assert sqlite_row['region'] == duckdb_row['region']
            assert abs(sqlite_row['total_amount'] - duckdb_row['total_amount']) < 0.01
    
    def _test_aggregation_on_engine(self, adapter, test_data, database):
        """Helper method to test aggregation on a specific engine."""
        # Connect to engine
        connection_params = {'database': database}
        adapter.connect(connection_params)
        
        # Create test table and data
        if isinstance(adapter, SQLiteAdapter):
            setup_sql = """
            CREATE TABLE test_sales (region TEXT, amount DECIMAL(10,2));
            """
            adapter.execute_query(setup_sql)
            
            for row in test_data:
                insert_sql = f"INSERT INTO test_sales VALUES ('{row['region']}', {row['amount']})"
                adapter.execute_query(insert_sql)
        
        elif isinstance(adapter, DuckDBAdapter):
            # DuckDB can create table from VALUES
            values_list = ', '.join([
                f"('{row['region']}', {row['amount']})" 
                for row in test_data
            ])
            setup_sql = f"""
            CREATE TABLE test_sales AS 
            SELECT * FROM VALUES {values_list} AS t(region, amount)
            """
            adapter.execute_query(setup_sql)
        
        # Execute aggregation query
        agg_sql = """
        SELECT 
            region, 
            SUM(amount) as total_amount 
        FROM test_sales 
        GROUP BY region 
        ORDER BY region
        """
        
        result = adapter.execute_query(agg_sql)
        return result['data']
    
    def test_join_consistency(self):
        """Test that join queries produce consistent results across engines."""
        # This would test more complex scenarios with multiple tables
        # Implementation would be similar to aggregation test but with joins
        pass
    
    def test_filter_consistency(self):
        """Test that filter operations produce consistent results."""
        # Test various filter conditions across engines
        pass