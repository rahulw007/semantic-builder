"""
DuckDB adapter example usage.
Demonstrates DuckDB-specific features including file-based data sources,
analytical functions, and columnar processing optimizations.
"""

import os
import tempfile
from datetime import datetime, date
from typing import List, Dict, Any

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from query_engine.adapters.duckdb_adapter import DuckDBAdapter
from query_engine.adapters.base import ConnectionConfig
from query_engine.query_models import (
    LogicalPlan, Operation, OperationType, Filter, FilterOperator,
    Join, JoinType, JoinCondition, Aggregation, AggregationFunction, DataSource, SQLQuery
)


def create_sample_data_files():
    """Create sample data files for demonstration."""
    # Create sample CSV file
    csv_content = """id,name,category,price,quantity,date
1,Laptop,Electronics,999.99,10,2023-01-15
2,Mouse,Electronics,29.99,50,2023-01-16
3,Keyboard,Electronics,79.99,25,2023-01-17
4,T-Shirt,Clothing,19.99,100,2023-01-18
5,Jeans,Clothing,59.99,30,2023-01-19
6,Sneakers,Footwear,89.99,20,2023-01-20
7,Tablet,Electronics,499.99,15,2023-01-21
8,Headphones,Electronics,149.99,35,2023-01-22
"""
    
    csv_file = tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False)
    csv_file.write(csv_content)
    csv_file.close()
    
    # Create sample JSON file
    json_content = """{"store_id": 1, "store_name": "Downtown Store", "city": "New York", "state": "NY"}
{"store_id": 2, "store_name": "Mall Store", "city": "Los Angeles", "state": "CA"}
{"store_id": 3, "store_name": "Outlet Store", "city": "Chicago", "state": "IL"}
{"store_id": 4, "store_name": "Online Store", "city": "Seattle", "state": "WA"}
"""
    
    json_file = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False)
    json_file.write(json_content)
    json_file.close()
    
    return csv_file.name, json_file.name


def example_basic_usage():
    """Demonstrate basic DuckDB adapter usage."""
    print("=== DuckDB Adapter Basic Usage ===")
    
    # Create adapter with in-memory database
    config = ConnectionConfig(database=":memory:")
    adapter = DuckDBAdapter(config)
    
    print(f"Engine: {adapter.engine_name}")
    print(f"Version: {adapter.engine_version}")
    print(f"Connected: {adapter.connect()}")
    
    # Show capabilities
    capabilities = adapter.capabilities
    print(f"Supports CTEs: {capabilities.supports_cte}")
    print(f"Supports Window Functions: {capabilities.supports_window_functions}")
    print(f"Supports Parallel Execution: {capabilities.supports_parallel_execution}")
    print(f"Max Concurrent Queries: {capabilities.max_concurrent_queries}")
    
    print()


def example_in_memory_analytics():
    """Demonstrate in-memory analytical processing."""
    print("=== In-Memory Analytics Example ===")
    
    config = ConnectionConfig(database=":memory:")
    adapter = DuckDBAdapter(config)
    
    # Create sample data
    
    # Create table
    create_table_sql = SQLQuery(
        sql="""
        CREATE TABLE sales AS 
        SELECT * FROM VALUES
            (1, 'Electronics', 'Laptop', 999.99, 5, '2023-01-01'::DATE),
            (2, 'Electronics', 'Mouse', 29.99, 20, '2023-01-02'::DATE),
            (3, 'Clothing', 'T-Shirt', 19.99, 50, '2023-01-03'::DATE),
            (4, 'Electronics', 'Keyboard', 79.99, 15, '2023-01-04'::DATE),
            (5, 'Clothing', 'Jeans', 59.99, 25, '2023-01-05'::DATE)
        AS t(id, category, product, price, quantity, sale_date)
        """,
        parameters={},
        engine="duckdb"
    )
    
    result = adapter.execute_query(create_table_sql)
    print(f"Created sales table")
    
    # Analytical query with window functions
    analytical_sql = SQLQuery(
        sql="""
        SELECT 
            category,
            product,
            price,
            quantity,
            price * quantity as revenue,
            SUM(price * quantity) OVER (PARTITION BY category) as category_revenue,
            RANK() OVER (PARTITION BY category ORDER BY price * quantity DESC) as revenue_rank,
            ROW_NUMBER() OVER (ORDER BY price * quantity DESC) as overall_rank
        FROM sales
        ORDER BY revenue DESC
        """,
        parameters={},
        engine="duckdb"
    )
    
    result = adapter.execute_query(analytical_sql)
    
    print(f"Analytical Results ({result.row_count} rows):")
    for row in result.data:
        print(f"  {row['category']:<12} {row['product']:<10} "
              f"Revenue: ${row['revenue']:>8.2f} "
              f"Cat Rank: {row['revenue_rank']} "
              f"Overall: {row['overall_rank']}")
    
    print(f"Execution time: {result.execution_time_ms:.2f}ms")
    print()


def example_file_based_processing():
    """Demonstrate file-based data processing."""
    print("=== File-Based Data Processing ===")
    
    config = ConnectionConfig(database=":memory:")
    adapter = DuckDBAdapter(config)
    
    # Create sample files
    csv_file, json_file = create_sample_data_files()
    
    try:
        # Query CSV file directly
        csv_sql = SQLQuery(
            sql=f"""
            SELECT 
                category,
                COUNT(*) as product_count,
                SUM(price * quantity) as total_revenue,
                AVG(price) as avg_price
            FROM read_csv_auto('{csv_file}')
            GROUP BY category
            ORDER BY total_revenue DESC
            """,
            parameters={},
            engine="duckdb"
        )
        
        result = adapter.execute_query(csv_sql)
        
        print("CSV Analysis Results:")
        for row in result.data:
            print(f"  {row['category']:<12} Products: {row['product_count']:>2} "
                  f"Revenue: ${row['total_revenue']:>8.2f} "
                  f"Avg Price: ${row['avg_price']:>6.2f}")
        
        # Query JSON file
        json_sql = SQLQuery(
            sql=f"""
            SELECT 
                state,
                COUNT(*) as store_count,
                ARRAY_AGG(store_name) as store_names
            FROM read_json_auto('{json_file}')
            GROUP BY state
            ORDER BY store_count DESC
            """,
            parameters={},
            engine="duckdb"
        )
        
        result = adapter.execute_query(json_sql)
        
        print("\nJSON Analysis Results:")
        for row in result.data:
            stores = ', '.join(row['store_names'])
            print(f"  {row['state']}: {row['store_count']} stores ({stores})")
        
        # Join CSV and JSON data
        join_sql = SQLQuery(
            sql=f"""
            WITH product_sales AS (
                SELECT category, SUM(price * quantity) as revenue
                FROM read_csv_auto('{csv_file}')
                GROUP BY category
            ),
            store_info AS (
                SELECT state, COUNT(*) as store_count
                FROM read_json_auto('{json_file}')
                GROUP BY state
            )
            SELECT 
                p.category,
                p.revenue,
                s.state,
                s.store_count,
                p.revenue / s.store_count as revenue_per_store
            FROM product_sales p
            CROSS JOIN store_info s
            ORDER BY revenue_per_store DESC
            """,
            parameters={},
            engine="duckdb"
        )
        
        result = adapter.execute_query(join_sql)
        
        print("\nCross-Analysis Results:")
        for row in result.data:
            print(f"  {row['category']:<12} in {row['state']}: "
                  f"${row['revenue_per_store']:>8.2f} revenue per store")
    
    finally:
        # Clean up files
        os.unlink(csv_file)
        os.unlink(json_file)
    
    print()


def example_logical_plan_compilation():
    """Demonstrate logical plan compilation."""
    print("=== Logical Plan Compilation ===")
    
    config = ConnectionConfig(database=":memory:")
    adapter = DuckDBAdapter(config)
    
    # Create a complex logical plan
    logical_plan = LogicalPlan(
        operations=[
            Operation(
                type=OperationType.SELECT,
                parameters={
                    "columns": [
                        {"name": "category", "alias": "product_category"},
                        {"expression": "price * quantity", "alias": "revenue"}
                    ]
                }
            ),
            Operation(
                type=OperationType.GROUP_BY,
                parameters={"columns": ["category"]}
            ),
            Operation(
                type=OperationType.ORDER_BY,
                parameters={
                    "columns": [
                        {"column": "total_revenue", "direction": "DESC"}
                    ]
                }
            )
        ],
        data_sources=[
            DataSource(name="products.csv", type="file", connection="duckdb", schema=None, alias="p")
        ],
        filters=[
            Filter(
                column="price",
                operator=FilterOperator.GREATER_THAN,
                value=50.0
            ),
            Filter(
                column="category",
                operator=FilterOperator.IN,
                value=["Electronics", "Clothing"]
            )
        ],
        joins=[],
        aggregations=[
            Aggregation(
                function=AggregationFunction.SUM,
                column="price * quantity",
                alias="total_revenue"
            ),
            Aggregation(
                function=AggregationFunction.COUNT,
                column="*",
                alias="product_count"
            ),
            Aggregation(
                function=AggregationFunction.AVG,
                column="price",
                alias="avg_price"
            )
        ]
    )
    
    # Compile to SQL
    sql_query = adapter.compile_sql(logical_plan)
    
    print("Generated SQL:")
    print(sql_query.sql)
    print(f"\nParameters: {sql_query.parameters}")
    print(f"Engine: {sql_query.engine}")
    
    print()


def example_advanced_analytics():
    """Demonstrate advanced analytical features."""
    print("=== Advanced Analytics Features ===")
    
    config = ConnectionConfig(database=":memory:")
    adapter = DuckDBAdapter(config)
    
    # Create time series data
    
    create_data_sql = SQLQuery(
        sql="""
        CREATE TABLE time_series AS
        SELECT 
            date_series as date,
            'Product_' || (random() * 5)::INT as product,
            (random() * 100 + 50)::DECIMAL(10,2) as price,
            (random() * 20 + 5)::INT as quantity
        FROM (
            SELECT generate_series('2023-01-01'::DATE, '2023-01-31'::DATE, INTERVAL '1 day') as date_series
        )
        """,
        parameters={},
        engine="duckdb"
    )
    
    adapter.execute_query(create_data_sql)
    print("Created time series data")
    
    # Advanced analytical query
    analytics_sql = SQLQuery(
        sql="""
        WITH daily_metrics AS (
            SELECT 
                date,
                product,
                price,
                quantity,
                price * quantity as revenue,
                LAG(price * quantity) OVER (PARTITION BY product ORDER BY date) as prev_revenue
            FROM time_series
        ),
        product_analytics AS (
            SELECT 
                product,
                COUNT(*) as days_active,
                SUM(revenue) as total_revenue,
                AVG(revenue) as avg_daily_revenue,
                STDDEV(revenue) as revenue_stddev,
                MIN(revenue) as min_revenue,
                MAX(revenue) as max_revenue,
                ARRAY_AGG(revenue ORDER BY date) as revenue_trend,
                SUM(CASE WHEN prev_revenue IS NOT NULL AND revenue > prev_revenue THEN 1 ELSE 0 END) as growth_days
            FROM daily_metrics
            GROUP BY product
        )
        SELECT 
            product,
            total_revenue,
            avg_daily_revenue,
            revenue_stddev,
            min_revenue,
            max_revenue,
            growth_days,
            growth_days::FLOAT / (days_active - 1) as growth_rate,
            RANK() OVER (ORDER BY total_revenue DESC) as revenue_rank,
            NTILE(3) OVER (ORDER BY total_revenue) as revenue_tier
        FROM product_analytics
        WHERE days_active > 1
        ORDER BY total_revenue DESC
        """,
        parameters={},
        engine="duckdb"
    )
    
    result = adapter.execute_query(analytics_sql)
    
    print(f"\nProduct Analytics ({result.row_count} products):")
    for row in result.data:
        print(f"  {row['product']:<12} "
              f"Revenue: ${row['total_revenue']:>8.2f} "
              f"Avg: ${row['avg_daily_revenue']:>6.2f} "
              f"Growth Rate: {row['growth_rate']:>5.1%} "
              f"Tier: {row['revenue_tier']}")
    
    print(f"Query execution time: {result.execution_time_ms:.2f}ms")
    print()


def example_schema_introspection():
    """Demonstrate schema introspection capabilities."""
    print("=== Schema Introspection ===")
    
    config = ConnectionConfig(database=":memory:")
    adapter = DuckDBAdapter(config)
    
    # Create some sample tables
    
    setup_sql = SQLQuery(
        sql="""
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(255),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            customer_id INTEGER,
            amount DECIMAL(10,2),
            order_date DATE
        );
        
        CREATE VIEW customer_summary AS
        SELECT 
            c.id,
            c.name,
            COUNT(o.id) as order_count,
            SUM(o.amount) as total_spent
        FROM customers c
        LEFT JOIN orders o ON c.id = o.customer_id
        GROUP BY c.id, c.name;
        """,
        parameters={},
        engine="duckdb"
    )
    
    adapter.execute_query(setup_sql)
    
    # Get schema information
    schema_info = adapter.get_schema_info()
    
    print("Tables:")
    for table in schema_info.tables:
        print(f"  {table['name']} ({table['type']}) in schema '{table['schema']}'")
    
    print("\nViews:")
    for view in schema_info.views:
        print(f"  {view['name']} in schema '{view['schema']}'")
    
    print("\nColumns:")
    for table_name, columns in schema_info.columns.items():
        print(f"  {table_name}:")
        for col in columns:
            nullable = "NULL" if col['nullable'] else "NOT NULL"
            default = f" DEFAULT {col['default']}" if col['default'] else ""
            print(f"    {col['name']} {col['type']} {nullable}{default}")
    
    print()


def example_performance_monitoring():
    """Demonstrate performance monitoring capabilities."""
    print("=== Performance Monitoring ===")
    
    config = ConnectionConfig(database=":memory:")
    adapter = DuckDBAdapter(config)
    
    # Create large dataset for performance testing
    
    create_large_data_sql = SQLQuery(
        sql="""
        CREATE TABLE large_dataset AS
        SELECT 
            row_number() OVER () as id,
            'Category_' || (random() * 10)::INT as category,
            'Product_' || (random() * 1000)::INT as product,
            (random() * 1000)::DECIMAL(10,2) as price,
            (random() * 100)::INT as quantity,
            ('2023-01-01'::DATE + (random() * 365)::INT * INTERVAL '1 day') as sale_date
        FROM generate_series(1, 10000)
        """,
        parameters={},
        engine="duckdb"
    )
    
    result = adapter.execute_query(create_large_data_sql)
    print(f"Created dataset with 10,000 records")
    
    # Complex analytical query
    complex_query_sql = SQLQuery(
        sql="""
        WITH monthly_sales AS (
            SELECT 
                DATE_TRUNC('month', sale_date) as month,
                category,
                SUM(price * quantity) as revenue,
                COUNT(*) as transaction_count,
                AVG(price) as avg_price
            FROM large_dataset
            GROUP BY DATE_TRUNC('month', sale_date), category
        ),
        category_rankings AS (
            SELECT 
                month,
                category,
                revenue,
                transaction_count,
                avg_price,
                RANK() OVER (PARTITION BY month ORDER BY revenue DESC) as monthly_rank,
                LAG(revenue) OVER (PARTITION BY category ORDER BY month) as prev_month_revenue
            FROM monthly_sales
        )
        SELECT 
            month,
            category,
            revenue,
            transaction_count,
            avg_price,
            monthly_rank,
            CASE 
                WHEN prev_month_revenue IS NOT NULL 
                THEN (revenue - prev_month_revenue) / prev_month_revenue * 100
                ELSE NULL 
            END as growth_rate
        FROM category_rankings
        WHERE monthly_rank <= 5
        ORDER BY month, monthly_rank
        """,
        parameters={},
        engine="duckdb"
    )
    
    result = adapter.execute_query(complex_query_sql)
    
    print(f"\nComplex Query Results:")
    print(f"  Rows returned: {result.row_count}")
    print(f"  Execution time: {result.execution_time_ms:.2f}ms")
    print(f"  Bytes processed: {result.bytes_processed:,} bytes")
    print(f"  Engine: {result.engine}")
    
    # Show sample results
    print(f"\nTop 5 results:")
    for i, row in enumerate(result.data[:5]):
        growth = f"{row['growth_rate']:+.1f}%" if row['growth_rate'] else "N/A"
        print(f"  {i+1}. {row['month']} - {row['category']} "
              f"Revenue: ${row['revenue']:,.2f} "
              f"Growth: {growth}")
    
    # Health check
    health = adapter.health_check()
    print(f"\nHealth Check:")
    print(f"  Healthy: {health['healthy']}")
    print(f"  Engine: {health['engine']}")
    print(f"  Version: {health['version']}")
    
    print()


def main():
    """Run all DuckDB adapter examples."""
    print("DuckDB Adapter Examples")
    print("=" * 50)
    
    try:
        example_basic_usage()
        example_in_memory_analytics()
        example_file_based_processing()
        example_logical_plan_compilation()
        example_advanced_analytics()
        example_schema_introspection()
        example_performance_monitoring()
        
        print("All examples completed successfully!")
        
    except Exception as e:
        print(f"Error running examples: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()