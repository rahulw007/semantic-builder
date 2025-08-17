#!/usr/bin/env python3
"""
Simple integration test for DuckDB adapter.
Tests basic functionality, file support, and analytical features.
"""

import tempfile
import os
from query_engine.adapters.duckdb_adapter import DuckDBAdapter
from query_engine.adapters.base import ConnectionConfig
from query_engine.query_models import SQLQuery


def test_basic_functionality():
    """Test basic DuckDB adapter functionality."""
    print("Testing basic functionality...")
    
    config = ConnectionConfig(database=":memory:")
    adapter = DuckDBAdapter(config)
    
    # Test connection
    assert adapter.connect(), "Failed to connect"
    print(f"✓ Connected to DuckDB {adapter.engine_version}")
    
    # Test simple query
    sql = SQLQuery(sql="SELECT 1 as test, 'hello' as greeting", parameters={}, engine="duckdb")
    result = adapter.execute_query(sql)
    
    assert result.row_count == 1
    assert result.data[0]["test"] == 1
    assert result.data[0]["greeting"] == "hello"
    print("✓ Simple query execution works")
    
    # Test table creation and data insertion
    create_sql = SQLQuery(
        sql="CREATE TABLE test_table (id INTEGER, name VARCHAR, value DOUBLE)",
        parameters={},
        engine="duckdb"
    )
    adapter.execute_query(create_sql)
    
    insert_sql = SQLQuery(
        sql="INSERT INTO test_table VALUES (1, 'Alice', 100.5), (2, 'Bob', 200.7)",
        parameters={},
        engine="duckdb"
    )
    adapter.execute_query(insert_sql)
    
    select_sql = SQLQuery(
        sql="SELECT * FROM test_table ORDER BY id",
        parameters={},
        engine="duckdb"
    )
    result = adapter.execute_query(select_sql)
    
    assert result.row_count == 2
    assert result.data[0]["name"] == "Alice"
    assert result.data[1]["name"] == "Bob"
    print("✓ Table operations work")


def test_analytical_features():
    """Test analytical and window functions."""
    print("Testing analytical features...")
    
    config = ConnectionConfig(database=":memory:")
    adapter = DuckDBAdapter(config)
    
    # Create test data
    setup_sql = SQLQuery(
        sql="""
        CREATE TABLE sales AS 
        SELECT * FROM VALUES
            (1, 'Electronics', 'Laptop', 999.99, 5),
            (2, 'Electronics', 'Mouse', 29.99, 20),
            (3, 'Clothing', 'T-Shirt', 19.99, 50),
            (4, 'Electronics', 'Keyboard', 79.99, 15),
            (5, 'Clothing', 'Jeans', 59.99, 25)
        AS t(id, category, product, price, quantity)
        """,
        parameters={},
        engine="duckdb"
    )
    adapter.execute_query(setup_sql)
    
    # Test analytical query with window functions
    analytical_sql = SQLQuery(
        sql="""
        SELECT 
            category,
            product,
            price * quantity as revenue,
            RANK() OVER (PARTITION BY category ORDER BY price * quantity DESC) as category_rank,
            SUM(price * quantity) OVER (PARTITION BY category) as category_total
        FROM sales
        ORDER BY revenue DESC
        """,
        parameters={},
        engine="duckdb"
    )
    
    result = adapter.execute_query(analytical_sql)
    
    assert result.row_count == 5
    # Check that window functions worked
    assert all("category_rank" in row for row in result.data)
    assert all("category_total" in row for row in result.data)
    print("✓ Analytical queries with window functions work")
    
    # Test aggregation
    agg_sql = SQLQuery(
        sql="""
        SELECT 
            category,
            COUNT(*) as product_count,
            SUM(price * quantity) as total_revenue,
            ARRAY_AGG(product) as products
        FROM sales
        GROUP BY category
        ORDER BY total_revenue DESC
        """,
        parameters={},
        engine="duckdb"
    )
    
    result = adapter.execute_query(agg_sql)
    
    assert result.row_count == 2
    # Check array aggregation
    assert all(isinstance(row["products"], list) for row in result.data)
    print("✓ Aggregation with array functions works")


def test_file_support():
    """Test file-based data source support."""
    print("Testing file support...")
    
    config = ConnectionConfig(database=":memory:")
    adapter = DuckDBAdapter(config)
    
    # Create temporary CSV file
    csv_content = """id,name,category,price
1,Laptop,Electronics,999.99
2,Mouse,Electronics,29.99
3,T-Shirt,Clothing,19.99
"""
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
        f.write(csv_content)
        csv_path = f.name
    
    try:
        # Test CSV reading
        csv_sql = SQLQuery(
            sql=f"SELECT * FROM read_csv_auto('{csv_path}') ORDER BY id",
            parameters={},
            engine="duckdb"
        )
        
        result = adapter.execute_query(csv_sql)
        
        assert result.row_count == 3
        assert result.data[0]["name"] == "Laptop"
        assert result.data[1]["name"] == "Mouse"
        print("✓ CSV file reading works")
        
        # Test aggregation on CSV data
        agg_csv_sql = SQLQuery(
            sql=f"""
            SELECT 
                category,
                COUNT(*) as count,
                AVG(price) as avg_price
            FROM read_csv_auto('{csv_path}')
            GROUP BY category
            ORDER BY avg_price DESC
            """,
            parameters={},
            engine="duckdb"
        )
        
        result = adapter.execute_query(agg_csv_sql)
        
        assert result.row_count == 2
        print("✓ CSV aggregation works")
        
    finally:
        os.unlink(csv_path)


def test_schema_introspection():
    """Test schema introspection capabilities."""
    print("Testing schema introspection...")
    
    config = ConnectionConfig(database=":memory:")
    adapter = DuckDBAdapter(config)
    
    # Create test schema
    setup_sql = SQLQuery(
        sql="""
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            name VARCHAR(100),
            email VARCHAR(255)
        );
        
        CREATE VIEW customer_summary AS
        SELECT id, name FROM customers;
        """,
        parameters={},
        engine="duckdb"
    )
    adapter.execute_query(setup_sql)
    
    # Get schema info
    schema_info = adapter.get_schema_info()
    
    # Check tables
    table_names = [table['name'] for table in schema_info.tables]
    assert 'customers' in table_names
    print("✓ Table introspection works")
    
    # Check views
    view_names = [view['name'] for view in schema_info.views]
    assert 'customer_summary' in view_names
    print("✓ View introspection works")
    
    # Check columns
    assert 'customers' in schema_info.columns
    customer_columns = [col['name'] for col in schema_info.columns['customers']]
    assert 'id' in customer_columns
    assert 'name' in customer_columns
    assert 'email' in customer_columns
    print("✓ Column introspection works")


def main():
    """Run all integration tests."""
    print("DuckDB Adapter Integration Tests")
    print("=" * 40)
    
    try:
        test_basic_functionality()
        test_analytical_features()
        test_file_support()
        test_schema_introspection()
        
        print("\n" + "=" * 40)
        print("✅ All tests passed! DuckDB adapter is working correctly.")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())