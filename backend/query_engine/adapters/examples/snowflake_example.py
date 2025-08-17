"""
Example usage of the Snowflake adapter.
Demonstrates connection management, authentication methods, and query execution.
"""

import os
from datetime import datetime
from typing import Dict, Any

from ..snowflake_adapter import SnowflakeAdapter
from ..base import ConnectionConfig
from ...query_models import (
    LogicalPlan, Operation, Filter, Join, Aggregation, DataSource,
    OperationType, FilterOperator, JoinType, AggregationFunction
)


def create_snowflake_config() -> ConnectionConfig:
    """Create Snowflake connection configuration from environment variables."""
    return ConnectionConfig(
        database=os.getenv('SNOWFLAKE_DATABASE', 'DEMO_DB'),
        username=os.getenv('SNOWFLAKE_USER', 'demo_user'),
        password=os.getenv('SNOWFLAKE_PASSWORD', 'demo_password'),
        schema=os.getenv('SNOWFLAKE_SCHEMA', 'PUBLIC'),
        options={
            'account': os.getenv('SNOWFLAKE_ACCOUNT', 'demo_account'),
            'warehouse': os.getenv('SNOWFLAKE_WAREHOUSE', 'DEMO_WH'),
            'role': os.getenv('SNOWFLAKE_ROLE', 'DEMO_ROLE'),
            'authenticator': os.getenv('SNOWFLAKE_AUTHENTICATOR', 'snowflake')
        }
    )


def create_oauth_config() -> ConnectionConfig:
    """Create Snowflake configuration for OAuth authentication."""
    return ConnectionConfig(
        database=os.getenv('SNOWFLAKE_DATABASE', 'DEMO_DB'),
        username=os.getenv('SNOWFLAKE_USER', 'demo_user'),
        schema=os.getenv('SNOWFLAKE_SCHEMA', 'PUBLIC'),
        options={
            'account': os.getenv('SNOWFLAKE_ACCOUNT', 'demo_account'),
            'warehouse': os.getenv('SNOWFLAKE_WAREHOUSE', 'DEMO_WH'),
            'role': os.getenv('SNOWFLAKE_ROLE', 'DEMO_ROLE'),
            'authenticator': 'oauth',
            'oauth_token': os.getenv('SNOWFLAKE_OAUTH_TOKEN')
        }
    )


def create_keypair_config() -> ConnectionConfig:
    """Create Snowflake configuration for key pair authentication."""
    return ConnectionConfig(
        database=os.getenv('SNOWFLAKE_DATABASE', 'DEMO_DB'),
        username=os.getenv('SNOWFLAKE_USER', 'demo_user'),
        schema=os.getenv('SNOWFLAKE_SCHEMA', 'PUBLIC'),
        options={
            'account': os.getenv('SNOWFLAKE_ACCOUNT', 'demo_account'),
            'warehouse': os.getenv('SNOWFLAKE_WAREHOUSE', 'DEMO_WH'),
            'role': os.getenv('SNOWFLAKE_ROLE', 'DEMO_ROLE'),
            'authenticator': 'keypair',
            'private_key': os.getenv('SNOWFLAKE_PRIVATE_KEY')
        }
    )


def basic_connection_example():
    """Demonstrate basic Snowflake connection and simple query."""
    print("=== Basic Connection Example ===")
    
    # Create adapter with basic authentication
    config = create_snowflake_config()
    adapter = SnowflakeAdapter(config)
    
    try:
        # Test connection
        if adapter.connect():
            print(f"✓ Connected to Snowflake")
            print(f"  Engine: {adapter.engine_name}")
            print(f"  Version: {adapter.engine_version}")
            
            # Execute a simple query
            from ...query_models import SQLQuery
            sql_query = SQLQuery(
                sql="SELECT CURRENT_TIMESTAMP() as current_time, CURRENT_USER() as current_user",
                parameters={},
                engine="snowflake"
            )
            
            result = adapter.execute_query(sql_query)
            print(f"  Query executed successfully")
            print(f"  Rows returned: {result.row_count}")
            print(f"  Execution time: {result.execution_time_ms:.2f}ms")
            print(f"  Data: {result.data}")
            
        else:
            print("✗ Failed to connect to Snowflake")
            
    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        adapter.disconnect()


def logical_plan_example():
    """Demonstrate compiling and executing a logical plan."""
    print("\n=== Logical Plan Example ===")
    
    config = create_snowflake_config()
    adapter = SnowflakeAdapter(config)
    
    try:
        if not adapter.connect():
            print("✗ Failed to connect to Snowflake")
            return
        
        # Create a logical plan for: SELECT name, email FROM users WHERE age > 25
        data_source = DataSource(
            name="USERS",
            type="table",
            connection="snowflake",
            schema="PUBLIC"
        )
        
        select_op = Operation(
            type=OperationType.SELECT,
            parameters={"columns": ["name", "email"]}
        )
        
        filter_op = Filter(
            column="age",
            operator=FilterOperator.GREATER_THAN,
            value=25
        )
        
        logical_plan = LogicalPlan(
            operations=[select_op],
            data_sources=[data_source],
            filters=[filter_op],
            joins=[],
            aggregations=[]
        )
        
        # Compile to SQL
        sql_query = adapter.compile_sql(logical_plan)
        print(f"✓ Compiled SQL: {sql_query.sql}")
        print(f"  Parameters: {sql_query.parameters}")
        
        # Execute the query (would fail if table doesn't exist)
        # result = adapter.execute_query(sql_query)
        # print(f"  Rows returned: {result.row_count}")
        
    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        adapter.disconnect()


def aggregation_example():
    """Demonstrate aggregation queries."""
    print("\n=== Aggregation Example ===")
    
    config = create_snowflake_config()
    adapter = SnowflakeAdapter(config)
    
    try:
        if not adapter.connect():
            print("✗ Failed to connect to Snowflake")
            return
        
        # Create a logical plan for: SELECT region, COUNT(*) as user_count, AVG(age) as avg_age 
        # FROM users GROUP BY region
        data_source = DataSource(
            name="USERS",
            type="table",
            connection="snowflake",
            schema="PUBLIC"
        )
        
        select_op = Operation(
            type=OperationType.SELECT,
            parameters={"columns": ["region"]}
        )
        
        count_agg = Aggregation(
            function=AggregationFunction.COUNT,
            column="*",
            alias="user_count"
        )
        
        avg_agg = Aggregation(
            function=AggregationFunction.AVG,
            column="age",
            alias="avg_age"
        )
        
        group_by_op = Operation(
            type=OperationType.GROUP_BY,
            parameters={"columns": ["region"]}
        )
        
        logical_plan = LogicalPlan(
            operations=[select_op, group_by_op],
            data_sources=[data_source],
            filters=[],
            joins=[],
            aggregations=[count_agg, avg_agg]
        )
        
        # Compile to SQL
        sql_query = adapter.compile_sql(logical_plan)
        print(f"✓ Compiled aggregation SQL: {sql_query.sql}")
        
    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        adapter.disconnect()


def join_example():
    """Demonstrate JOIN queries."""
    print("\n=== JOIN Example ===")
    
    config = create_snowflake_config()
    adapter = SnowflakeAdapter(config)
    
    try:
        if not adapter.connect():
            print("✗ Failed to connect to Snowflake")
            return
        
        # Create a logical plan for: SELECT u.name, p.title FROM users u 
        # LEFT JOIN posts p ON u.id = p.user_id WHERE u.active = true
        users_source = DataSource(
            name="USERS",
            type="table",
            connection="snowflake",
            schema="PUBLIC",
            alias="u"
        )
        
        select_op = Operation(
            type=OperationType.SELECT,
            parameters={"columns": ["u.name", "p.title"]}
        )
        
        from ...query_models import JoinCondition
        join_condition = JoinCondition(
            left_column="u.id",
            right_column="p.user_id",
            operator="="
        )
        
        join_op = Join(
            type=JoinType.LEFT,
            right_table="POSTS",
            right_alias="p",
            conditions=[join_condition]
        )
        
        filter_op = Filter(
            column="u.active",
            operator=FilterOperator.EQUALS,
            value=True
        )
        
        logical_plan = LogicalPlan(
            operations=[select_op],
            data_sources=[users_source],
            filters=[filter_op],
            joins=[join_op],
            aggregations=[]
        )
        
        # Compile to SQL
        sql_query = adapter.compile_sql(logical_plan)
        print(f"✓ Compiled JOIN SQL: {sql_query.sql}")
        print(f"  Parameters: {sql_query.parameters}")
        
    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        adapter.disconnect()


def async_query_example():
    """Demonstrate asynchronous query execution."""
    print("\n=== Async Query Example ===")
    
    config = create_snowflake_config()
    adapter = SnowflakeAdapter(config)
    
    try:
        if not adapter.connect():
            print("✗ Failed to connect to Snowflake")
            return
        
        # Execute a long-running query asynchronously
        from ...query_models import SQLQuery
        sql_query = SQLQuery(
            sql="SELECT COUNT(*) as total_rows FROM INFORMATION_SCHEMA.TABLES",
            parameters={},
            engine="snowflake"
        )
        
        # Start async execution
        query_id = adapter.execute_query_async(sql_query)
        print(f"✓ Started async query: {query_id}")
        
        # Check status
        status = adapter.get_query_status(query_id)
        print(f"  Query status: {status.get('status', 'unknown')}")
        
        # If completed, get results
        if status.get('status') == 'completed':
            result = adapter.get_query_results(query_id)
            print(f"  Results: {result.data}")
        
    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        adapter.disconnect()


def schema_info_example():
    """Demonstrate schema information retrieval."""
    print("\n=== Schema Info Example ===")
    
    config = create_snowflake_config()
    adapter = SnowflakeAdapter(config)
    
    try:
        if not adapter.connect():
            print("✗ Failed to connect to Snowflake")
            return
        
        # Get schema information
        schema_info = adapter.get_schema_info()
        
        print(f"✓ Retrieved schema information")
        print(f"  Tables found: {len(schema_info.tables)}")
        print(f"  Views found: {len(schema_info.views)}")
        
        # Show first few tables
        for i, table in enumerate(schema_info.tables[:3]):
            print(f"    Table {i+1}: {table.get('schema_name', '')}.{table.get('table_name', '')}")
            print(f"      Rows: {table.get('ROW_COUNT', 'unknown')}")
            print(f"      Size: {table.get('BYTES', 'unknown')} bytes")
        
        # Show column information for first table
        if schema_info.tables:
            first_table = schema_info.tables[0]
            table_key = f"{first_table.get('schema_name')}.{first_table.get('table_name')}"
            if table_key in schema_info.columns:
                columns = schema_info.columns[table_key]
                print(f"    Columns in {table_key}:")
                for col in columns[:5]:  # Show first 5 columns
                    print(f"      {col['name']} ({col['type']})")
        
    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        adapter.disconnect()


def cost_estimation_example():
    """Demonstrate query cost estimation."""
    print("\n=== Cost Estimation Example ===")
    
    config = create_snowflake_config()
    adapter = SnowflakeAdapter(config)
    
    try:
        if not adapter.connect():
            print("✗ Failed to connect to Snowflake")
            return
        
        # Create a complex logical plan
        data_source = DataSource(
            name="LARGE_TABLE",
            type="table",
            connection="snowflake",
            schema="PUBLIC"
        )
        
        select_op = Operation(
            type=OperationType.SELECT,
            parameters={"columns": ["region", "category"]}
        )
        
        filter_op = Filter(
            column="created_date",
            operator=FilterOperator.GREATER_THAN,
            value="2023-01-01"
        )
        
        count_agg = Aggregation(
            function=AggregationFunction.COUNT,
            column="*",
            alias="record_count"
        )
        
        logical_plan = LogicalPlan(
            operations=[select_op],
            data_sources=[data_source],
            filters=[filter_op],
            joins=[],
            aggregations=[count_agg]
        )
        
        # Estimate cost
        cost_estimate = adapter.estimate_query_cost(logical_plan)
        
        print(f"✓ Query cost estimation:")
        print(f"  Estimated rows: {cost_estimate.estimated_rows:,}")
        print(f"  Estimated bytes: {cost_estimate.estimated_bytes:,}")
        print(f"  Estimated time: {cost_estimate.estimated_time_ms:.2f}ms")
        print(f"  Complexity score: {cost_estimate.complexity_score:.2f}")
        
    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        adapter.disconnect()


def authentication_examples():
    """Demonstrate different authentication methods."""
    print("\n=== Authentication Examples ===")
    
    # Basic username/password authentication
    print("1. Basic Authentication:")
    try:
        config = create_snowflake_config()
        adapter = SnowflakeAdapter(config)
        if adapter.connect():
            print("   ✓ Basic authentication successful")
        else:
            print("   ✗ Basic authentication failed")
        adapter.disconnect()
    except Exception as e:
        print(f"   ✗ Basic authentication error: {e}")
    
    # OAuth authentication
    print("2. OAuth Authentication:")
    try:
        config = create_oauth_config()
        if config.options.get('oauth_token'):
            adapter = SnowflakeAdapter(config)
            if adapter.connect():
                print("   ✓ OAuth authentication successful")
            else:
                print("   ✗ OAuth authentication failed")
            adapter.disconnect()
        else:
            print("   - OAuth token not configured (set SNOWFLAKE_OAUTH_TOKEN)")
    except Exception as e:
        print(f"   ✗ OAuth authentication error: {e}")
    
    # Key pair authentication
    print("3. Key Pair Authentication:")
    try:
        config = create_keypair_config()
        if config.options.get('private_key'):
            adapter = SnowflakeAdapter(config)
            if adapter.connect():
                print("   ✓ Key pair authentication successful")
            else:
                print("   ✗ Key pair authentication failed")
            adapter.disconnect()
        else:
            print("   - Private key not configured (set SNOWFLAKE_PRIVATE_KEY)")
    except Exception as e:
        print(f"   ✗ Key pair authentication error: {e}")


def warehouse_management_example():
    """Demonstrate warehouse and role management."""
    print("\n=== Warehouse Management Example ===")
    
    config = create_snowflake_config()
    adapter = SnowflakeAdapter(config)
    
    try:
        if not adapter.connect():
            print("✗ Failed to connect to Snowflake")
            return
        
        print("✓ Connected to Snowflake")
        
        # Set different warehouse
        adapter.set_warehouse("COMPUTE_WH")
        print("  Set warehouse to COMPUTE_WH")
        
        # Set different role
        adapter.set_role("ANALYST_ROLE")
        print("  Set role to ANALYST_ROLE")
        
        # Execute a query to show current settings
        from ...query_models import SQLQuery
        sql_query = SQLQuery(
            sql="SELECT CURRENT_WAREHOUSE() as warehouse, CURRENT_ROLE() as role",
            parameters={},
            engine="snowflake"
        )
        
        result = adapter.execute_query(sql_query)
        if result.data:
            settings = result.data[0]
            print(f"  Current warehouse: {settings.get('WAREHOUSE', 'unknown')}")
            print(f"  Current role: {settings.get('ROLE', 'unknown')}")
        
    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        adapter.disconnect()


def main():
    """Run all examples."""
    print("Snowflake Adapter Examples")
    print("=" * 50)
    
    # Check if Snowflake connector is available
    try:
        from ..snowflake_adapter import SNOWFLAKE_AVAILABLE
        if not SNOWFLAKE_AVAILABLE:
            print("⚠️  Snowflake connector not available.")
            print("   Install with: pip install snowflake-connector-python")
            return
    except ImportError:
        print("⚠️  Snowflake adapter not available.")
        return
    
    # Run examples
    basic_connection_example()
    logical_plan_example()
    aggregation_example()
    join_example()
    async_query_example()
    schema_info_example()
    cost_estimation_example()
    authentication_examples()
    warehouse_management_example()
    
    print("\n" + "=" * 50)
    print("Examples completed!")
    print("\nTo run these examples with real Snowflake connection:")
    print("1. Set environment variables:")
    print("   export SNOWFLAKE_ACCOUNT=your_account")
    print("   export SNOWFLAKE_USER=your_username")
    print("   export SNOWFLAKE_PASSWORD=your_password")
    print("   export SNOWFLAKE_DATABASE=your_database")
    print("   export SNOWFLAKE_WAREHOUSE=your_warehouse")
    print("2. Run: python -m backend.query_engine.adapters.examples.snowflake_example")


if __name__ == "__main__":
    main()