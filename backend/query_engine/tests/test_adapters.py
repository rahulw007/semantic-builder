"""
Unit tests for the database engine adapter framework.
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

from django.test import TestCase

from query_engine.query_models import LogicalPlan, SQLQuery, DataSource, Operation, OperationType
from query_engine.adapters.base import (
    EngineAdapter, ConnectionConfig, QueryResult, EngineCapabilities, ConnectionManager
)
from query_engine.adapters.registry import EngineAdapterRegistry
from query_engine.adapters.factory import EngineAdapterFactory
from query_engine.adapters.exceptions import EngineAdapterError, QueryExecutionError


class MockEngineAdapter(EngineAdapter):
    """Mock engine adapter for testing."""
    
    @property
    def engine_name(self) -> str:
        return "mock_engine"
    
    @property
    def engine_version(self) -> str:
        return "1.0.0"
    
    def _create_connection_manager(self, config: ConnectionConfig) -> ConnectionManager:
        return Mock(spec=ConnectionManager)
    
    def _get_engine_capabilities(self) -> EngineCapabilities:
        return EngineCapabilities(
            supports_cte=True,
            supports_window_functions=True,
            supported_data_types=['string', 'integer', 'float'],
            supported_functions=['sum', 'count', 'avg']
        )
    
    def connect(self) -> bool:
        return True
    
    def disconnect(self):
        pass
    
    def compile_sql(self, logical_plan: LogicalPlan) -> SQLQuery:
        return SQLQuery(
            sql="SELECT * FROM test_table",
            engine=self.engine_name
        )
    
    def execute_query(self, sql_query: SQLQuery) -> QueryResult:
        return QueryResult(
            data=[{"id": 1, "name": "test"}],
            columns=[
                {"name": "id", "type": "integer", "nullable": False},
                {"name": "name", "type": "string", "nullable": True}
            ],
            row_count=1,
            execution_time_ms=100.0,
            engine=self.engine_name
        )
    
    def execute_query_async(self, sql_query: SQLQuery) -> str:
        return "query_123"
    
    def get_query_status(self, query_id: str) -> dict:
        return {"status": "completed", "query_id": query_id}
    
    def get_query_results(self, query_id: str) -> QueryResult:
        return self.execute_query(SQLQuery(sql="", engine=self.engine_name))
    
    def cancel_query(self, query_id: str) -> bool:
        return True
    
    def get_schema_info(self, schema_name=None):
        from query_engine.adapters.base import SchemaInfo
        return SchemaInfo(
            tables=[{"name": "test_table", "schema": "public"}],
            views=[],
            columns={"test_table": [{"name": "id", "type": "integer"}]}
        )
    
    def estimate_query_cost(self, logical_plan: LogicalPlan):
        from query_engine.query_models import CostEstimate
        return CostEstimate(
            estimated_rows=1000,
            estimated_bytes=10000,
            estimated_time_ms=500.0,
            complexity_score=1.5
        )


class TestEngineCapabilities(TestCase):
    """Test EngineCapabilities dataclass."""
    
    def test_default_capabilities(self):
        """Test default capability values."""
        caps = EngineCapabilities()
        
        self.assertTrue(caps.supports_cte)
        self.assertTrue(caps.supports_window_functions)
        self.assertFalse(caps.supports_recursive_cte)
        self.assertFalse(caps.supports_lateral_joins)
        self.assertEqual(caps.supported_data_types, [])
        self.assertEqual(caps.supported_functions, [])
    
    def test_custom_capabilities(self):
        """Test custom capability values."""
        caps = EngineCapabilities(
            supports_cte=False,
            supported_data_types=['string', 'integer'],
            max_query_size=1000000
        )
        
        self.assertFalse(caps.supports_cte)
        self.assertEqual(caps.supported_data_types, ['string', 'integer'])
        self.assertEqual(caps.max_query_size, 1000000)


class TestConnectionConfig(TestCase):
    """Test ConnectionConfig dataclass."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = ConnectionConfig()
        
        self.assertIsNone(config.host)
        self.assertIsNone(config.port)
        self.assertEqual(config.database, "")
        self.assertEqual(config.timeout, 30)
        self.assertEqual(config.pool_size, 5)
        self.assertEqual(config.options, {})
    
    def test_custom_config(self):
        """Test custom configuration values."""
        config = ConnectionConfig(
            host="localhost",
            port=5432,
            database="test_db",
            username="user",
            password="pass",
            timeout=60,
            options={"ssl": True}
        )
        
        self.assertEqual(config.host, "localhost")
        self.assertEqual(config.port, 5432)
        self.assertEqual(config.database, "test_db")
        self.assertEqual(config.username, "user")
        self.assertEqual(config.password, "pass")
        self.assertEqual(config.timeout, 60)
        self.assertEqual(config.options, {"ssl": True})


class TestQueryResult(TestCase):
    """Test QueryResult dataclass."""
    
    def test_query_result_creation(self):
        """Test QueryResult creation and properties."""
        result = QueryResult(
            data=[{"id": 1, "name": "test"}],
            columns=[{"name": "id", "type": "integer"}],
            row_count=1,
            execution_time_ms=150.5,
            engine="test_engine",
            query_id="query_123"
        )
        
        self.assertEqual(len(result.data), 1)
        self.assertEqual(result.data[0]["id"], 1)
        self.assertEqual(result.row_count, 1)
        self.assertEqual(result.execution_time_ms, 150.5)
        self.assertEqual(result.engine, "test_engine")
        self.assertEqual(result.query_id, "query_123")


class TestEngineAdapterRegistry(TestCase):
    """Test EngineAdapterRegistry functionality."""
    
    def setUp(self):
        self.registry = EngineAdapterRegistry()
    
    def test_register_adapter(self):
        """Test adapter registration."""
        self.registry.register_adapter("mock", MockEngineAdapter)
        
        self.assertTrue(self.registry.is_registered("mock"))
        self.assertIn("mock", self.registry.list_engines())
        self.assertEqual(
            self.registry.get_adapter_class("mock"),
            MockEngineAdapter
        )
    
    def test_register_duplicate_adapter(self):
        """Test registering duplicate adapter raises error."""
        self.registry.register_adapter("mock", MockEngineAdapter)
        
        with self.assertRaises(ValueError):
            self.registry.register_adapter("mock", MockEngineAdapter)
    
    def test_register_invalid_adapter(self):
        """Test registering invalid adapter class raises error."""
        class InvalidAdapter:
            pass
        
        with self.assertRaises(ValueError):
            self.registry.register_adapter("invalid", InvalidAdapter)
    
    def test_unregister_adapter(self):
        """Test adapter unregistration."""
        self.registry.register_adapter("mock", MockEngineAdapter)
        self.assertTrue(self.registry.is_registered("mock"))
        
        self.registry.unregister_adapter("mock")
        self.assertFalse(self.registry.is_registered("mock"))
        self.assertNotIn("mock", self.registry.list_engines())
    
    def test_get_adapter_instance(self):
        """Test getting adapter instance."""
        self.registry.register_adapter("mock", MockEngineAdapter)
        config = ConnectionConfig(database="test")
        
        adapter = self.registry.get_adapter("mock", config)
        
        self.assertIsInstance(adapter, MockEngineAdapter)
        self.assertEqual(adapter.engine_name, "mock_engine")
    
    def test_get_unregistered_adapter(self):
        """Test getting unregistered adapter raises error."""
        config = ConnectionConfig()
        
        with self.assertRaises(EngineAdapterError):
            self.registry.get_adapter("nonexistent", config)


class TestEngineAdapterFactory(TestCase):
    """Test EngineAdapterFactory functionality."""
    
    def setUp(self):
        self.factory = EngineAdapterFactory()
        # Register mock adapter for testing
        from query_engine.adapters.registry import registry
        registry.register_adapter("mock", MockEngineAdapter)
    
    def tearDown(self):
        # Clean up
        from query_engine.adapters.registry import registry
        registry.unregister_adapter("mock")
    
    def test_create_adapter(self):
        """Test adapter creation."""
        config = ConnectionConfig(database="test")
        adapter = self.factory.create_adapter("mock", config)
        
        self.assertIsInstance(adapter, MockEngineAdapter)
        self.assertEqual(adapter.config.database, "test")
    
    def test_create_adapter_with_overrides(self):
        """Test adapter creation with config overrides."""
        config = ConnectionConfig(database="test")
        adapter = self.factory.create_adapter(
            "mock", 
            config, 
            host="localhost",
            port=5432
        )
        
        self.assertEqual(adapter.config.database, "test")
        self.assertEqual(adapter.config.host, "localhost")
        self.assertEqual(adapter.config.port, 5432)
    
    def test_get_available_engines(self):
        """Test getting available engines."""
        engines = self.factory.get_available_engines()
        
        self.assertIn("mock", engines)
        self.assertEqual(engines["mock"]["name"], "mock")
        self.assertEqual(engines["mock"]["class"], "MockEngineAdapter")
    
    @patch('query_engine.adapters.factory.settings')
    def test_test_connection(self, mock_settings):
        """Test connection testing."""
        mock_settings.TEST_ENGINE_CONNECTIONS = False
        
        result = self.factory.test_connection("mock")
        
        self.assertTrue(result["success"])
        self.assertEqual(result["engine"], "mock")
        self.assertEqual(result["version"], "1.0.0")


class TestMockEngineAdapter(TestCase):
    """Test MockEngineAdapter implementation."""
    
    def setUp(self):
        self.config = ConnectionConfig(database="test")
        self.adapter = MockEngineAdapter(self.config)
    
    def test_engine_properties(self):
        """Test engine name and version properties."""
        self.assertEqual(self.adapter.engine_name, "mock_engine")
        self.assertEqual(self.adapter.engine_version, "1.0.0")
    
    def test_capabilities(self):
        """Test engine capabilities."""
        caps = self.adapter.capabilities
        
        self.assertIsInstance(caps, EngineCapabilities)
        self.assertTrue(caps.supports_cte)
        self.assertTrue(caps.supports_window_functions)
        self.assertIn('string', caps.supported_data_types)
        self.assertIn('sum', caps.supported_functions)
    
    def test_connect_disconnect(self):
        """Test connection and disconnection."""
        self.assertTrue(self.adapter.connect())
        self.adapter.disconnect()  # Should not raise exception
    
    def test_compile_sql(self):
        """Test SQL compilation."""
        logical_plan = LogicalPlan(
            operations=[Operation(type=OperationType.SELECT)],
            data_sources=[DataSource(name="test_table", type="table", connection="")]
        )
        
        sql_query = self.adapter.compile_sql(logical_plan)
        
        self.assertIsInstance(sql_query, SQLQuery)
        self.assertEqual(sql_query.engine, "mock_engine")
        self.assertIn("SELECT", sql_query.sql)
    
    def test_execute_query(self):
        """Test query execution."""
        sql_query = SQLQuery(sql="SELECT * FROM test", engine="mock_engine")
        
        result = self.adapter.execute_query(sql_query)
        
        self.assertIsInstance(result, QueryResult)
        self.assertEqual(result.row_count, 1)
        self.assertEqual(result.engine, "mock_engine")
        self.assertEqual(len(result.data), 1)
        self.assertEqual(result.data[0]["id"], 1)
    
    def test_async_query_execution(self):
        """Test asynchronous query execution."""
        sql_query = SQLQuery(sql="SELECT * FROM test", engine="mock_engine")
        
        query_id = self.adapter.execute_query_async(sql_query)
        self.assertEqual(query_id, "query_123")
        
        status = self.adapter.get_query_status(query_id)
        self.assertEqual(status["status"], "completed")
        
        result = self.adapter.get_query_results(query_id)
        self.assertIsInstance(result, QueryResult)
    
    def test_cancel_query(self):
        """Test query cancellation."""
        result = self.adapter.cancel_query("query_123")
        self.assertTrue(result)
    
    def test_get_schema_info(self):
        """Test schema information retrieval."""
        schema_info = self.adapter.get_schema_info()
        
        self.assertEqual(len(schema_info.tables), 1)
        self.assertEqual(schema_info.tables[0]["name"], "test_table")
        self.assertIn("test_table", schema_info.columns)
    
    def test_estimate_query_cost(self):
        """Test query cost estimation."""
        logical_plan = LogicalPlan()
        
        cost_estimate = self.adapter.estimate_query_cost(logical_plan)
        
        self.assertEqual(cost_estimate.estimated_rows, 1000)
        self.assertEqual(cost_estimate.estimated_bytes, 10000)
        self.assertEqual(cost_estimate.estimated_time_ms, 500.0)
        self.assertEqual(cost_estimate.complexity_score, 1.5)
    
    def test_health_check(self):
        """Test health check functionality."""
        health_info = self.adapter.health_check()
        
        self.assertIn("healthy", health_info)
        self.assertEqual(health_info["engine"], "mock_engine")
        self.assertEqual(health_info["version"], "1.0.0")


if __name__ == '__main__':
    unittest.main()