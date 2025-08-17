#!/usr/bin/env python
"""
Test script for SQLite adapter with Django integration.
"""

import os
import sys

# Set up Django
os.environ['DJANGO_SETTINGS_MODULE'] = 'semantic_platform.settings'

import django
django.setup()

from query_engine.adapters.factory import EngineAdapterFactory
from query_engine.adapters.base import ConnectionConfig
from query_engine.query_models import LogicalPlan, Operation, OperationType, DataSource, SQLQuery

def test_sqlite_adapter():
    print('Testing SQLite Adapter with Django...')
    
    factory = EngineAdapterFactory()
    config = ConnectionConfig(database=':memory:')  # In-memory SQLite
    adapter = factory.create_adapter('sqlite', config)
    
    print(f'Engine: {adapter.engine_name}')
    print(f'Version: {adapter.engine_version}')
    
    # Test connection
    connected = adapter.connect()
    print(f'Connected: {connected}')
    
    # Create a test table and insert data
    import sqlite3
    with adapter.connection_manager.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('CREATE TABLE test_users (id INTEGER PRIMARY KEY, name TEXT, age INTEGER)')
        cursor.execute('INSERT INTO test_users (name, age) VALUES (?, ?)', ('Alice', 30))
        cursor.execute('INSERT INTO test_users (name, age) VALUES (?, ?)', ('Bob', 25))
        conn.commit()
    
    # Test schema info
    schema_info = adapter.get_schema_info()
    print(f'Tables found: {len(schema_info.tables)}')
    for table in schema_info.tables:
        print(f'  - {table["name"]} ({table["type"]})')
    
    # Test query execution
    sql_query = SQLQuery(sql='SELECT * FROM test_users ORDER BY name', engine='sqlite')
    result = adapter.execute_query(sql_query)
    
    print(f'Query result: {result.row_count} rows')
    for row in result.data:
        print(f'  {row}')
    
    # Test logical plan compilation
    print('\nTesting logical plan compilation...')
    plan = LogicalPlan(
        operations=[Operation(type=OperationType.SELECT, parameters={'columns': ['name', 'age']})],
        data_sources=[DataSource(name='test_users', type='table', connection='')]
    )
    
    compiled_sql = adapter.compile_sql(plan)
    print(f'Compiled SQL: {compiled_sql.sql}')
    
    # Execute compiled query
    compiled_result = adapter.execute_query(compiled_sql)
    print(f'Compiled query result: {compiled_result.row_count} rows')
    
    # Test cost estimation
    cost = adapter.estimate_query_cost(plan)
    print(f'Estimated cost: {cost.estimated_time_ms}ms, {cost.estimated_rows} rows')
    
    print('SQLite adapter test completed successfully!')
    return True

if __name__ == "__main__":
    try:
        test_sqlite_adapter()
    except Exception as e:
        print(f"Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)