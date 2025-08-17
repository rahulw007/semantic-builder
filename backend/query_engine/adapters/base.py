"""
Abstract base classes for database engine adapters.
Implements the adapter pattern for multi-engine SQL compatibility.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Union, Iterator
from datetime import datetime
import logging
from contextlib import contextmanager

from ..query_models import LogicalPlan, SQLQuery, CostEstimate


logger = logging.getLogger(__name__)


@dataclass
class EngineCapabilities:
    """Describes the capabilities of a database engine."""
    
    # Basic SQL features
    supports_cte: bool = True
    supports_window_functions: bool = True
    supports_recursive_cte: bool = False
    supports_lateral_joins: bool = False
    
    # Data types
    supported_data_types: List[str] = field(default_factory=list)
    
    # Functions
    supported_functions: List[str] = field(default_factory=list)
    
    # Limits
    max_query_size: Optional[int] = None
    max_result_rows: Optional[int] = None
    max_concurrent_queries: Optional[int] = None
    
    # Performance features
    supports_query_hints: bool = False
    supports_parallel_execution: bool = True
    supports_result_caching: bool = False
    
    # Security features
    supports_row_level_security: bool = False
    supports_column_masking: bool = False


@dataclass
class ConnectionConfig:
    """Configuration for database engine connections."""
    
    host: Optional[str] = None
    port: Optional[int] = None
    database: str = ""
    username: Optional[str] = None
    password: Optional[str] = None
    schema: Optional[str] = None
    
    # Connection options
    timeout: int = 30
    pool_size: int = 5
    max_overflow: int = 10
    
    # Engine-specific options
    options: Dict[str, Any] = field(default_factory=dict)


@dataclass
class QueryResult:
    """Standardized query result format across all engines."""
    
    # Result data
    data: List[Dict[str, Any]]
    columns: List[Dict[str, Any]]  # Column metadata
    
    # Execution metadata
    row_count: int
    execution_time_ms: float
    bytes_processed: Optional[int] = None
    
    # Engine information
    engine: str = ""
    query_id: Optional[str] = None
    
    # Performance metrics
    compilation_time_ms: Optional[float] = None
    planning_time_ms: Optional[float] = None
    
    # Additional metadata
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SchemaInfo:
    """Schema information from database engines."""
    
    tables: List[Dict[str, Any]]
    views: List[Dict[str, Any]]
    columns: Dict[str, List[Dict[str, Any]]]  # table_name -> columns
    
    # Additional schema metadata
    functions: List[Dict[str, Any]] = field(default_factory=list)
    procedures: List[Dict[str, Any]] = field(default_factory=list)


class ConnectionManager:
    """Manages database connections with pooling and health monitoring."""
    
    def __init__(self, config: ConnectionConfig):
        self.config = config
        self._connection_pool = None
        self._is_healthy = False
        self._last_health_check = None
        
    @abstractmethod
    def create_connection(self):
        """Create a new database connection."""
        pass
        
    @abstractmethod
    def test_connection(self) -> bool:
        """Test if the connection is working."""
        pass
        
    @abstractmethod
    def close_connection(self, connection):
        """Close a database connection."""
        pass
        
    @contextmanager
    def get_connection(self):
        """Get a connection from the pool."""
        connection = None
        try:
            connection = self.create_connection()
            yield connection
        finally:
            if connection:
                self.close_connection(connection)
    
    def health_check(self) -> bool:
        """Perform a health check on the connection."""
        try:
            self._is_healthy = self.test_connection()
            self._last_health_check = datetime.now()
            return self._is_healthy
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            self._is_healthy = False
            return False
    
    @property
    def is_healthy(self) -> bool:
        """Check if the connection is healthy."""
        return self._is_healthy


class EngineAdapter(ABC):
    """Abstract base class for database engine adapters.
    
    Implements the adapter pattern to provide a unified interface
    for different SQL database engines while maintaining engine-specific
    optimizations and capabilities.
    """
    
    def __init__(self, config: ConnectionConfig):
        self.config = config
        self.connection_manager = self._create_connection_manager(config)
        self._capabilities = None
        
    @property
    @abstractmethod
    def engine_name(self) -> str:
        """Return the name of the database engine."""
        pass
        
    @property
    @abstractmethod
    def engine_version(self) -> str:
        """Return the version of the database engine."""
        pass
        
    @property
    def capabilities(self) -> EngineCapabilities:
        """Get the capabilities of this engine."""
        if self._capabilities is None:
            self._capabilities = self._get_engine_capabilities()
        return self._capabilities
    
    @abstractmethod
    def _create_connection_manager(self, config: ConnectionConfig) -> ConnectionManager:
        """Create a connection manager for this engine."""
        pass
        
    @abstractmethod
    def _get_engine_capabilities(self) -> EngineCapabilities:
        """Get the capabilities of this engine."""
        pass
    
    @abstractmethod
    def connect(self) -> bool:
        """Establish connection to the database engine."""
        pass
        
    @abstractmethod
    def disconnect(self):
        """Close connection to the database engine."""
        pass
        
    @abstractmethod
    def compile_sql(self, logical_plan: LogicalPlan) -> SQLQuery:
        """Compile a logical plan into engine-specific SQL.
        
        Args:
            logical_plan: The logical query plan to compile
            
        Returns:
            SQLQuery: The compiled SQL query with engine-specific optimizations
            
        Raises:
            UnsupportedOperationError: If the logical plan contains unsupported operations
            QueryCompilationError: If SQL compilation fails
        """
        pass
        
    @abstractmethod
    def execute_query(self, sql_query: SQLQuery) -> QueryResult:
        """Execute a SQL query and return results.
        
        Args:
            sql_query: The SQL query to execute
            
        Returns:
            QueryResult: Standardized query results
            
        Raises:
            QueryExecutionError: If query execution fails
            QueryTimeoutError: If query execution times out
        """
        pass
        
    @abstractmethod
    def execute_query_async(self, sql_query: SQLQuery) -> str:
        """Execute a SQL query asynchronously and return query ID.
        
        Args:
            sql_query: The SQL query to execute
            
        Returns:
            str: Query ID for tracking execution status
            
        Raises:
            QueryExecutionError: If query submission fails
        """
        pass
        
    @abstractmethod
    def get_query_status(self, query_id: str) -> Dict[str, Any]:
        """Get the status of an asynchronous query.
        
        Args:
            query_id: The query ID returned by execute_query_async
            
        Returns:
            Dict containing query status information
        """
        pass
        
    @abstractmethod
    def get_query_results(self, query_id: str) -> QueryResult:
        """Get results from an asynchronous query.
        
        Args:
            query_id: The query ID returned by execute_query_async
            
        Returns:
            QueryResult: Standardized query results
            
        Raises:
            QueryExecutionError: If results retrieval fails
        """
        pass
        
    @abstractmethod
    def cancel_query(self, query_id: str) -> bool:
        """Cancel a running query.
        
        Args:
            query_id: The query ID to cancel
            
        Returns:
            bool: True if cancellation was successful
        """
        pass
        
    @abstractmethod
    def get_schema_info(self, schema_name: Optional[str] = None) -> SchemaInfo:
        """Get schema information from the database.
        
        Args:
            schema_name: Optional schema name to filter results
            
        Returns:
            SchemaInfo: Schema metadata including tables, columns, etc.
        """
        pass
        
    @abstractmethod
    def estimate_query_cost(self, logical_plan: LogicalPlan) -> CostEstimate:
        """Estimate the cost of executing a logical plan.
        
        Args:
            logical_plan: The logical query plan to estimate
            
        Returns:
            CostEstimate: Estimated execution cost and resource usage
        """
        pass
        
    def validate_sql(self, sql: str) -> Dict[str, Any]:
        """Validate SQL syntax without executing.
        
        Args:
            sql: The SQL query to validate
            
        Returns:
            Dict containing validation results
        """
        # Default implementation - can be overridden by specific adapters
        try:
            # Basic validation by attempting to parse/prepare
            with self.connection_manager.get_connection() as conn:
                # This is a placeholder - specific adapters should implement
                # engine-specific validation
                return {"valid": True, "errors": []}
        except Exception as e:
            return {"valid": False, "errors": [str(e)]}
    
    def get_table_stats(self, table_name: str, schema_name: Optional[str] = None) -> Dict[str, Any]:
        """Get statistics for a table.
        
        Args:
            table_name: Name of the table
            schema_name: Optional schema name
            
        Returns:
            Dict containing table statistics
        """
        # Default implementation - can be overridden by specific adapters
        return {
            "row_count": None,
            "size_bytes": None,
            "last_updated": None
        }
    
    def optimize_query(self, logical_plan: LogicalPlan) -> LogicalPlan:
        """Apply engine-specific optimizations to a logical plan.
        
        Args:
            logical_plan: The logical plan to optimize
            
        Returns:
            LogicalPlan: Optimized logical plan
        """
        # Default implementation returns the plan unchanged
        # Specific adapters can override to add engine-specific optimizations
        return logical_plan
    
    def health_check(self) -> Dict[str, Any]:
        """Perform a comprehensive health check.
        
        Returns:
            Dict containing health check results
        """
        try:
            is_healthy = self.connection_manager.health_check()
            return {
                "healthy": is_healthy,
                "engine": self.engine_name,
                "version": self.engine_version,
                "timestamp": datetime.now().isoformat(),
                "connection_pool_status": "active" if is_healthy else "inactive"
            }
        except Exception as e:
            return {
                "healthy": False,
                "engine": self.engine_name,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }