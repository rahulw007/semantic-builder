"""
Snowflake adapter implementation.
Provides Snowflake-specific connection management, SQL compilation,
and authentication features for the semantic data platform.
"""

import logging
import re
from typing import Dict, Any, Optional, List, Union
from contextlib import contextmanager
from datetime import datetime
import json

try:
    import snowflake.connector
    from snowflake.connector import DictCursor
    from snowflake.connector.errors import (
        DatabaseError, ProgrammingError, InterfaceError, 
        OperationalError, DataError
    )
    SNOWFLAKE_AVAILABLE = True
except ImportError:
    SNOWFLAKE_AVAILABLE = False
    # Mock classes for when Snowflake connector is not available
    class DatabaseError(Exception): pass
    class ProgrammingError(Exception): pass
    class InterfaceError(Exception): pass
    class OperationalError(Exception): pass
    class DataError(Exception): pass

from ..query_models import LogicalPlan, SQLQuery, CostEstimate, Operation, Filter, Join, Aggregation
from .base import (
    EngineAdapter, ConnectionConfig, QueryResult, EngineCapabilities, 
    ConnectionManager, SchemaInfo
)
from .exceptions import (
    ConnectionError, QueryExecutionError, UnsupportedOperationError,
    AuthenticationError, QueryTimeoutError
)


logger = logging.getLogger(__name__)


class SnowflakeQueryCompiler:
    """Snowflake-specific SQL query compiler with dialect optimizations."""
    
    def __init__(self, capabilities: EngineCapabilities):
        self.capabilities = capabilities
        self.parameter_counter = 0
        self.parameters = {}
    
    def compile(self, logical_plan: LogicalPlan) -> SQLQuery:
        """Compile logical plan to Snowflake SQL."""
        if not SNOWFLAKE_AVAILABLE:
            raise UnsupportedOperationError(
                "Snowflake connector not available. Install snowflake-connector-python.",
                engine="snowflake"
            )
        
        self.parameter_counter = 0
        self.parameters = {}
        
        # Validate plan against Snowflake capabilities
        self._validate_plan(logical_plan)
        
        # Build SQL components
        select_clause = self._build_select_clause(logical_plan)
        from_clause = self._build_from_clause(logical_plan)
        join_clauses = self._build_join_clauses(logical_plan)
        where_clause = self._build_where_clause(logical_plan)
        group_by_clause = self._build_group_by_clause(logical_plan)
        having_clause = self._build_having_clause(logical_plan)
        order_by_clause = self._build_order_by_clause(logical_plan)
        limit_clause = self._build_limit_clause(logical_plan)
        
        # Combine clauses
        sql_parts = [select_clause]
        if from_clause:
            sql_parts.append(from_clause)
        if join_clauses:
            sql_parts.extend(join_clauses)
        if where_clause:
            sql_parts.append(where_clause)
        if group_by_clause:
            sql_parts.append(group_by_clause)
        if having_clause:
            sql_parts.append(having_clause)
        if order_by_clause:
            sql_parts.append(order_by_clause)
        if limit_clause:
            sql_parts.append(limit_clause)
        
        sql = " ".join(sql_parts)
        
        return SQLQuery(
            sql=sql,
            parameters=self.parameters,
            engine="snowflake"
        )
    
    def _validate_plan(self, logical_plan: LogicalPlan):
        """Validate logical plan against Snowflake capabilities."""
        # Snowflake supports most SQL features, minimal validation needed
        pass
    
    def _build_select_clause(self, logical_plan: LogicalPlan) -> str:
        """Build SELECT clause with Snowflake-specific optimizations."""
        select_items = []
        
        # Handle aggregations first
        if logical_plan.aggregations:
            for agg in logical_plan.aggregations:
                agg_expr = self._build_aggregation_expression(agg)
                select_items.append(agg_expr)
        
        # Handle regular select operations
        for operation in logical_plan.operations:
            if operation.type.value == "select":
                columns = operation.parameters.get("columns", ["*"])
                for column in columns:
                    if isinstance(column, dict):
                        expr = column.get("expression", column.get("name", "*"))
                        alias = column.get("alias")
                        if alias:
                            select_items.append(f"{expr} AS {alias}")
                        else:
                            select_items.append(expr)
                    else:
                        select_items.append(str(column))
            elif operation.type.value == "window":
                window_expr = self._build_window_expression(operation)
                select_items.append(window_expr)
        
        if not select_items:
            select_items = ["*"]
        
        # Handle DISTINCT
        distinct = ""
        for operation in logical_plan.operations:
            if operation.type.value == "distinct":
                distinct = "DISTINCT "
                break
        
        return f"SELECT {distinct}{', '.join(select_items)}"
    
    def _build_aggregation_expression(self, agg: Aggregation) -> str:
        """Build aggregation expression with Snowflake functions."""
        func_name = agg.function.value.upper()
        column = agg.column
        
        # Snowflake-specific aggregation functions
        if func_name == "DISTINCT_COUNT":
            expr = f"COUNT(DISTINCT {column})"
        else:
            expr = f"{func_name}({column})"
        
        if agg.alias:
            expr += f" AS {agg.alias}"
        
        return expr
    
    def _build_window_expression(self, operation: Operation) -> str:
        """Build window function expression."""
        func = operation.parameters.get("function")
        column = operation.parameters.get("column", "*")
        partition_by = operation.parameters.get("partition_by", [])
        order_by = operation.parameters.get("order_by", [])
        alias = operation.parameters.get("alias")
        
        window_parts = []
        if partition_by:
            window_parts.append(f"PARTITION BY {', '.join(partition_by)}")
        if order_by:
            order_items = []
            for order_item in order_by:
                if isinstance(order_item, dict):
                    col = order_item.get("column")
                    direction = order_item.get("direction", "ASC")
                    order_items.append(f"{col} {direction}")
                else:
                    order_items.append(str(order_item))
            window_parts.append(f"ORDER BY {', '.join(order_items)}")
        
        window_clause = " ".join(window_parts)
        expr = f"{func}({column}) OVER ({window_clause})"
        
        if alias:
            expr += f" AS {alias}"
        
        return expr
    
    def _build_from_clause(self, logical_plan: LogicalPlan) -> str:
        """Build FROM clause with proper Snowflake identifiers."""
        if not logical_plan.data_sources:
            return ""
        
        from_items = []
        for source in logical_plan.data_sources:
            # Snowflake uses database.schema.table format
            table_parts = []
            if hasattr(source, 'database') and source.database:
                table_parts.append(source.database)
            if source.schema:
                table_parts.append(source.schema)
            table_parts.append(source.name)
            
            table_name = ".".join(table_parts)
            if source.alias:
                table_name += f" AS {source.alias}"
            from_items.append(table_name)
        
        return f"FROM {', '.join(from_items)}"
    
    def _build_join_clauses(self, logical_plan: LogicalPlan) -> List[str]:
        """Build JOIN clauses."""
        join_clauses = []
        
        for join in logical_plan.joins:
            join_type = join.type.value.upper()
            right_table = join.right_table
            
            if hasattr(join, 'right_alias') and join.right_alias:
                right_table += f" AS {join.right_alias}"
            
            conditions = []
            for condition in join.conditions:
                left_col = condition.left_column
                operator = condition.operator
                right_col = condition.right_column
                conditions.append(f"{left_col} {operator} {right_col}")
            
            join_clause = f"{join_type} JOIN {right_table} ON {' AND '.join(conditions)}"
            join_clauses.append(join_clause)
        
        return join_clauses
    
    def _build_where_clause(self, logical_plan: LogicalPlan) -> str:
        """Build WHERE clause with parameter binding."""
        if not logical_plan.filters:
            return ""
        
        conditions = []
        for filter_item in logical_plan.filters:
            condition = self._build_filter_condition(filter_item)
            conditions.append(condition)
        
        return f"WHERE {' AND '.join(conditions)}"
    
    def _build_filter_condition(self, filter_item: Filter) -> str:
        """Build individual filter condition with Snowflake parameter binding."""
        column = filter_item.column
        operator = filter_item.operator.value
        value = filter_item.value
        
        if operator.upper() == "IN":
            if isinstance(value, (list, tuple)):
                placeholders = []
                for v in value:
                    param_name = f"param_{self.parameter_counter}"
                    self.parameters[param_name] = v
                    placeholders.append(f"%({param_name})s")
                    self.parameter_counter += 1
                return f"{column} IN ({', '.join(placeholders)})"
        
        elif operator.upper() == "BETWEEN":
            if isinstance(value, (list, tuple)) and len(value) == 2:
                param1 = f"param_{self.parameter_counter}"
                param2 = f"param_{self.parameter_counter + 1}"
                self.parameters[param1] = value[0]
                self.parameters[param2] = value[1]
                self.parameter_counter += 2
                return f"{column} BETWEEN %({param1})s AND %({param2})s"
        
        elif operator.upper() in ("LIKE", "ILIKE"):
            param_name = f"param_{self.parameter_counter}"
            self.parameters[param_name] = value
            self.parameter_counter += 1
            # Snowflake supports ILIKE for case-insensitive matching
            op = "ILIKE" if operator.upper() == "ILIKE" else "LIKE"
            return f"{column} {op} %({param_name})s"
        
        elif operator.upper() == "IS NULL":
            return f"{column} IS NULL"
        
        elif operator.upper() == "IS NOT NULL":
            return f"{column} IS NOT NULL"
        
        else:
            param_name = f"param_{self.parameter_counter}"
            self.parameters[param_name] = value
            self.parameter_counter += 1
            return f"{column} {operator} %({param_name})s"
    
    def _build_group_by_clause(self, logical_plan: LogicalPlan) -> str:
        """Build GROUP BY clause."""
        group_columns = []
        
        for operation in logical_plan.operations:
            if operation.type.value == "group_by":
                columns = operation.parameters.get("columns", [])
                group_columns.extend(columns)
        
        if logical_plan.aggregations and not group_columns:
            for operation in logical_plan.operations:
                if operation.type.value == "select":
                    columns = operation.parameters.get("columns", [])
                    for column in columns:
                        if isinstance(column, dict):
                            col_name = column.get("name", column.get("expression"))
                        else:
                            col_name = str(column)
                        
                        if col_name != "*" and not any(
                            agg_func in col_name.upper() 
                            for agg_func in ["COUNT", "SUM", "AVG", "MIN", "MAX"]
                        ):
                            group_columns.append(col_name)
        
        if group_columns:
            return f"GROUP BY {', '.join(set(group_columns))}"
        
        return ""
    
    def _build_having_clause(self, logical_plan: LogicalPlan) -> str:
        """Build HAVING clause."""
        having_filters = []
        for operation in logical_plan.operations:
            if operation.type.value == "having":
                filters = operation.parameters.get("filters", [])
                for filter_item in filters:
                    condition = self._build_filter_condition(filter_item)
                    having_filters.append(condition)
        
        if having_filters:
            return f"HAVING {' AND '.join(having_filters)}"
        
        return ""
    
    def _build_order_by_clause(self, logical_plan: LogicalPlan) -> str:
        """Build ORDER BY clause."""
        order_items = []
        for operation in logical_plan.operations:
            if operation.type.value == "order_by":
                columns = operation.parameters.get("columns", [])
                for column in columns:
                    if isinstance(column, dict):
                        col_name = column.get("column")
                        direction = column.get("direction", "ASC")
                        order_items.append(f"{col_name} {direction}")
                    else:
                        order_items.append(str(column))
        
        if order_items:
            return f"ORDER BY {', '.join(order_items)}"
        
        return ""
    
    def _build_limit_clause(self, logical_plan: LogicalPlan) -> str:
        """Build LIMIT clause."""
        for operation in logical_plan.operations:
            if operation.type.value == "limit":
                limit = operation.parameters.get("limit")
                offset = operation.parameters.get("offset", 0)
                
                if limit is not None:
                    if offset > 0:
                        return f"LIMIT {limit} OFFSET {offset}"
                    else:
                        return f"LIMIT {limit}"
        
        return ""


class SnowflakeConnectionManager(ConnectionManager):
    """Connection manager for Snowflake with authentication and security features."""
    
    def __init__(self, config: ConnectionConfig):
        super().__init__(config)
        self._connection_pool = {}
        self._session_parameters = {}
    
    def create_connection(self):
        """Create a new Snowflake connection with authentication."""
        if not SNOWFLAKE_AVAILABLE:
            raise ConnectionError(
                "Snowflake connector not available. Install snowflake-connector-python.",
                engine="snowflake"
            )
        
        try:
            # Build connection parameters
            conn_params = {
                'account': self.config.options.get('account'),
                'user': self.config.username,
                'password': self.config.password,
                'database': self.config.database,
                'schema': self.config.schema or 'PUBLIC',
                'warehouse': self.config.options.get('warehouse'),
                'role': self.config.options.get('role'),
                'timeout': self.config.timeout,
            }
            
            # Handle different authentication methods
            auth_method = self.config.options.get('authenticator', 'snowflake')
            
            if auth_method == 'oauth':
                conn_params['authenticator'] = 'oauth'
                conn_params['token'] = self.config.options.get('oauth_token')
            elif auth_method == 'externalbrowser':
                conn_params['authenticator'] = 'externalbrowser'
            elif auth_method == 'okta':
                conn_params['authenticator'] = self.config.options.get('okta_url')
            elif auth_method == 'keypair':
                conn_params['private_key'] = self.config.options.get('private_key')
                del conn_params['password']  # Not needed for key pair auth
            
            # Remove None values
            conn_params = {k: v for k, v in conn_params.items() if v is not None}
            
            connection = snowflake.connector.connect(**conn_params)
            
            # Set session parameters if configured
            if self._session_parameters:
                cursor = connection.cursor()
                for param, value in self._session_parameters.items():
                    cursor.execute(f"ALTER SESSION SET {param} = %s", (value,))
                cursor.close()
            
            return connection
            
        except Exception as e:
            if "authentication" in str(e).lower():
                raise AuthenticationError(f"Snowflake authentication failed: {e}", engine="snowflake")
            else:
                raise ConnectionError(f"Failed to connect to Snowflake: {e}", engine="snowflake")
    
    def test_connection(self) -> bool:
        """Test Snowflake connection."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT 1")
                cursor.fetchone()
                cursor.close()
                return True
        except Exception as e:
            logger.error(f"Snowflake connection test failed: {e}")
            return False
    
    def close_connection(self, connection):
        """Close Snowflake connection."""
        if connection:
            try:
                connection.close()
            except Exception as e:
                logger.warning(f"Error closing Snowflake connection: {e}")
    
    def set_session_parameter(self, parameter: str, value: Any):
        """Set a session parameter for all connections."""
        self._session_parameters[parameter] = value


class SnowflakeAdapter(EngineAdapter):
    """Snowflake database engine adapter.
    
    Provides Snowflake-specific implementation with advanced features:
    - Multiple authentication methods (password, OAuth, key pair, SSO)
    - Warehouse and role management
    - Query result caching
    - Advanced SQL dialect support
    """
    
    @property
    def engine_name(self) -> str:
        return "snowflake"
    
    @property
    def engine_version(self) -> str:
        if not SNOWFLAKE_AVAILABLE:
            return "unavailable"
        try:
            with self.connection_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT CURRENT_VERSION()")
                version = cursor.fetchone()[0]
                cursor.close()
                return version
        except Exception:
            return "unknown"
    
    def _create_connection_manager(self, config: ConnectionConfig) -> ConnectionManager:
        return SnowflakeConnectionManager(config)
    
    def _get_engine_capabilities(self) -> EngineCapabilities:
        return EngineCapabilities(
            supports_cte=True,
            supports_window_functions=True,
            supports_recursive_cte=True,
            supports_lateral_joins=True,
            supported_data_types=[
                'NUMBER', 'DECIMAL', 'NUMERIC', 'INT', 'INTEGER', 'BIGINT', 'SMALLINT', 'TINYINT',
                'BYTEINT', 'FLOAT', 'FLOAT4', 'FLOAT8', 'DOUBLE', 'DOUBLE PRECISION', 'REAL',
                'VARCHAR', 'CHAR', 'CHARACTER', 'STRING', 'TEXT',
                'BINARY', 'VARBINARY',
                'BOOLEAN',
                'DATE', 'DATETIME', 'TIME', 'TIMESTAMP', 'TIMESTAMP_LTZ', 'TIMESTAMP_NTZ', 'TIMESTAMP_TZ',
                'VARIANT', 'OBJECT', 'ARRAY'
            ],
            supported_functions=[
                # Aggregate functions
                'avg', 'count', 'max', 'min', 'sum', 'stddev', 'variance',
                'listagg', 'array_agg', 'object_agg',
                # String functions
                'concat', 'length', 'lower', 'upper', 'substr', 'substring', 'trim', 'ltrim', 'rtrim',
                'replace', 'regexp_replace', 'split', 'split_part',
                # Date/time functions
                'current_date', 'current_time', 'current_timestamp', 'dateadd', 'datediff',
                'date_trunc', 'extract', 'to_date', 'to_timestamp',
                # Math functions
                'abs', 'ceil', 'floor', 'round', 'power', 'sqrt', 'log', 'exp',
                # Window functions
                'row_number', 'rank', 'dense_rank', 'lag', 'lead', 'first_value', 'last_value',
                # JSON functions
                'parse_json', 'try_parse_json', 'object_construct', 'array_construct'
            ],
            max_query_size=1000000,  # 1MB
            max_result_rows=1000000,  # 1M rows
            max_concurrent_queries=100,
            supports_query_hints=True,
            supports_parallel_execution=True,
            supports_result_caching=True,
            supports_row_level_security=True,
            supports_column_masking=True
        )
    
    def connect(self) -> bool:
        """Connect to Snowflake."""
        try:
            return self.connection_manager.health_check()
        except Exception as e:
            logger.error(f"Snowflake connection failed: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from Snowflake."""
        # Snowflake connections are managed per-query
        pass
    
    def compile_sql(self, logical_plan: LogicalPlan) -> SQLQuery:
        """Compile logical plan to Snowflake SQL."""
        try:
            compiler = SnowflakeQueryCompiler(self.capabilities)
            return compiler.compile(logical_plan)
        except Exception as e:
            raise QueryExecutionError(
                f"Failed to compile SQL for Snowflake: {str(e)}",
                engine=self.engine_name,
                original_error=e
            )  
  
    def execute_query(self, sql_query: SQLQuery) -> QueryResult:
        """Execute SQL query on Snowflake with comprehensive error handling."""
        if not SNOWFLAKE_AVAILABLE:
            raise QueryExecutionError(
                "Snowflake connector not available. Install snowflake-connector-python.",
                engine=self.engine_name
            )
        
        start_time = datetime.now()
        compilation_start = datetime.now()
        
        try:
            # Validate SQL before execution
            self._validate_sql_query(sql_query)
            
            with self.connection_manager.get_connection() as conn:
                cursor = conn.cursor(DictCursor)
                
                compilation_time = (datetime.now() - compilation_start).total_seconds() * 1000
                execution_start = datetime.now()
                
                # Execute query with parameters
                if sql_query.parameters:
                    cursor.execute(sql_query.sql, sql_query.parameters)
                else:
                    cursor.execute(sql_query.sql)
                
                # Fetch results
                rows = cursor.fetchall()
                
                # Get column metadata
                columns = self._get_column_metadata(cursor)
                
                # Convert rows to proper format
                data = self._convert_rows_to_dicts(rows, columns)
                
                end_time = datetime.now()
                execution_time = (end_time - start_time).total_seconds() * 1000
                query_execution_time = (end_time - execution_start).total_seconds() * 1000
                
                # Get query statistics from Snowflake
                query_stats = self._get_query_statistics(cursor)
                
                cursor.close()
                
                return QueryResult(
                    data=data,
                    columns=columns,
                    row_count=len(data),
                    execution_time_ms=execution_time,
                    bytes_processed=query_stats.get('bytes_scanned', 0),
                    engine=self.engine_name,
                    query_id=query_stats.get('query_id'),
                    compilation_time_ms=compilation_time,
                    planning_time_ms=query_stats.get('compilation_time', 0.0),
                    metadata={
                        "snowflake_version": self.engine_version,
                        "warehouse": self.config.options.get('warehouse'),
                        "database": self.config.database,
                        "schema": self.config.schema,
                        "query_execution_time_ms": query_execution_time,
                        "credits_used": query_stats.get('credits_used', 0),
                        "partitions_scanned": query_stats.get('partitions_scanned', 0),
                        "cache_hit": query_stats.get('result_cache_hit', False)
                    }
                )
                
        except ProgrammingError as e:
            error_code = getattr(e, 'errno', None)
            error_msg = str(e).lower()
            
            if error_code == 2003 or "does not exist" in error_msg:
                raise QueryExecutionError(
                    f"OBJECT_NOT_FOUND: {str(e)}",
                    engine=self.engine_name,
                    sql=sql_query.sql,
                    original_error=e
                )
            elif "syntax error" in error_msg or "sql compilation error" in error_msg:
                raise QueryExecutionError(
                    f"SYNTAX_ERROR: {str(e)}",
                    engine=self.engine_name,
                    sql=sql_query.sql,
                    original_error=e
                )
            else:
                raise QueryExecutionError(
                    f"PROGRAMMING_ERROR: {str(e)}",
                    engine=self.engine_name,
                    sql=sql_query.sql,
                    original_error=e
                )
        
        except OperationalError as e:
            error_msg = str(e).lower()
            if "timeout" in error_msg:
                raise QueryTimeoutError(
                    f"Query execution timed out: {str(e)}",
                    engine=self.engine_name,
                    details={"sql": sql_query.sql}
                )
            else:
                raise QueryExecutionError(
                    f"OPERATIONAL_ERROR: {str(e)}",
                    engine=self.engine_name,
                    sql=sql_query.sql,
                    original_error=e
                )
        
        except DataError as e:
            raise QueryExecutionError(
                f"DATA_ERROR: Data type or value error: {str(e)}",
                engine=self.engine_name,
                sql=sql_query.sql,
                original_error=e
            )
        
        except InterfaceError as e:
            raise ConnectionError(
                f"Snowflake interface error: {str(e)}",
                engine=self.engine_name
            )
        
        except DatabaseError as e:
            raise QueryExecutionError(
                f"DATABASE_ERROR: Snowflake database error: {str(e)}",
                engine=self.engine_name,
                sql=sql_query.sql,
                original_error=e
            )
        
        except Exception as e:
            raise QueryExecutionError(
                f"UNKNOWN_ERROR: Unexpected error during Snowflake query execution: {str(e)}",
                engine=self.engine_name,
                sql=sql_query.sql,
                original_error=e
            )
    
    def execute_query_async(self, sql_query: SQLQuery) -> str:
        """Execute SQL query asynchronously on Snowflake."""
        if not SNOWFLAKE_AVAILABLE:
            raise QueryExecutionError(
                "Snowflake connector not available. Install snowflake-connector-python.",
                engine=self.engine_name
            )
        
        try:
            with self.connection_manager.get_connection() as conn:
                cursor = conn.cursor()
                
                # Execute query asynchronously
                cursor.execute_async(sql_query.sql, sql_query.parameters or {})
                query_id = cursor.sfqid
                cursor.close()
                
                return query_id
                
        except Exception as e:
            raise QueryExecutionError(
                f"Failed to execute async query on Snowflake: {str(e)}",
                engine=self.engine_name,
                sql=sql_query.sql,
                original_error=e
            )
    
    def get_query_status(self, query_id: str) -> Dict[str, Any]:
        """Get the status of an asynchronous query."""
        if not SNOWFLAKE_AVAILABLE:
            return {"status": "error", "message": "Snowflake connector not available"}
        
        try:
            with self.connection_manager.get_connection() as conn:
                cursor = conn.cursor()
                
                # Check query status using Snowflake system functions
                cursor.execute("""
                    SELECT 
                        QUERY_ID,
                        QUERY_TEXT,
                        EXECUTION_STATUS,
                        ERROR_CODE,
                        ERROR_MESSAGE,
                        START_TIME,
                        END_TIME,
                        TOTAL_ELAPSED_TIME,
                        BYTES_SCANNED,
                        ROWS_PRODUCED
                    FROM TABLE(INFORMATION_SCHEMA.QUERY_HISTORY())
                    WHERE QUERY_ID = %s
                """, (query_id,))
                
                result = cursor.fetchone()
                cursor.close()
                
                if not result:
                    return {"status": "not_found", "query_id": query_id}
                
                status_map = {
                    "SUCCESS": "completed",
                    "RUNNING": "running",
                    "QUEUED": "queued",
                    "FAILED": "failed",
                    "CANCELLED": "cancelled"
                }
                
                return {
                    "status": status_map.get(result[2], "unknown"),
                    "query_id": result[0],
                    "execution_status": result[2],
                    "error_code": result[3],
                    "error_message": result[4],
                    "start_time": result[5],
                    "end_time": result[6],
                    "elapsed_time_ms": result[7],
                    "bytes_scanned": result[8],
                    "rows_produced": result[9]
                }
                
        except Exception as e:
            logger.error(f"Failed to get query status: {e}")
            return {"status": "error", "message": str(e)}
    
    def get_query_results(self, query_id: str) -> QueryResult:
        """Get results from an asynchronous query."""
        if not SNOWFLAKE_AVAILABLE:
            raise QueryExecutionError(
                "Snowflake connector not available. Install snowflake-connector-python.",
                engine=self.engine_name
            )
        
        try:
            with self.connection_manager.get_connection() as conn:
                cursor = conn.cursor(DictCursor)
                
                # Get results using query ID
                cursor.get_results_from_sfqid(query_id)
                rows = cursor.fetchall()
                
                # Get column metadata
                columns = self._get_column_metadata(cursor)
                
                # Convert rows to proper format
                data = self._convert_rows_to_dicts(rows, columns)
                
                # Get query statistics
                query_stats = self._get_query_statistics_by_id(query_id)
                
                cursor.close()
                
                return QueryResult(
                    data=data,
                    columns=columns,
                    row_count=len(data),
                    execution_time_ms=query_stats.get('execution_time', 0.0),
                    bytes_processed=query_stats.get('bytes_scanned', 0),
                    engine=self.engine_name,
                    query_id=query_id,
                    compilation_time_ms=query_stats.get('compilation_time', 0.0),
                    planning_time_ms=0.0,
                    metadata={
                        "snowflake_version": self.engine_version,
                        "warehouse": self.config.options.get('warehouse'),
                        "credits_used": query_stats.get('credits_used', 0),
                        "async_execution": True
                    }
                )
                
        except Exception as e:
            raise QueryExecutionError(
                f"Failed to get async query results: {str(e)}",
                engine=self.engine_name,
                original_error=e
            )
    
    def cancel_query(self, query_id: str) -> bool:
        """Cancel a running query."""
        if not SNOWFLAKE_AVAILABLE:
            return False
        
        try:
            with self.connection_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(f"SELECT SYSTEM$CANCEL_QUERY('{query_id}')")
                result = cursor.fetchone()
                cursor.close()
                return result[0] if result else False
                
        except Exception as e:
            logger.error(f"Failed to cancel query {query_id}: {e}")
            return False
    
    def get_schema_info(self, schema_name: Optional[str] = None) -> SchemaInfo:
        """Get schema information from Snowflake."""
        if not SNOWFLAKE_AVAILABLE:
            raise QueryExecutionError(
                "Snowflake connector not available. Install snowflake-connector-python.",
                engine=self.engine_name
            )
        
        try:
            with self.connection_manager.get_connection() as conn:
                cursor = conn.cursor(DictCursor)
                
                # Get tables
                schema_filter = f"AND TABLE_SCHEMA = '{schema_name}'" if schema_name else ""
                cursor.execute(f"""
                    SELECT 
                        TABLE_CATALOG as database_name,
                        TABLE_SCHEMA as schema_name,
                        TABLE_NAME as table_name,
                        TABLE_TYPE as table_type,
                        ROW_COUNT,
                        BYTES,
                        CREATED,
                        LAST_ALTERED
                    FROM INFORMATION_SCHEMA.TABLES
                    WHERE TABLE_CATALOG = '{self.config.database}'
                    {schema_filter}
                    ORDER BY TABLE_SCHEMA, TABLE_NAME
                """)
                
                tables = cursor.fetchall()
                
                # Get views
                cursor.execute(f"""
                    SELECT 
                        TABLE_CATALOG as database_name,
                        TABLE_SCHEMA as schema_name,
                        TABLE_NAME as view_name,
                        VIEW_DEFINITION,
                        CREATED,
                        LAST_ALTERED
                    FROM INFORMATION_SCHEMA.VIEWS
                    WHERE TABLE_CATALOG = '{self.config.database}'
                    {schema_filter}
                    ORDER BY TABLE_SCHEMA, TABLE_NAME
                """)
                
                views = cursor.fetchall()
                
                # Get columns for all tables
                cursor.execute(f"""
                    SELECT 
                        TABLE_SCHEMA as schema_name,
                        TABLE_NAME as table_name,
                        COLUMN_NAME as column_name,
                        DATA_TYPE,
                        IS_NULLABLE,
                        COLUMN_DEFAULT,
                        ORDINAL_POSITION,
                        NUMERIC_PRECISION,
                        NUMERIC_SCALE,
                        CHARACTER_MAXIMUM_LENGTH
                    FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_CATALOG = '{self.config.database}'
                    {schema_filter}
                    ORDER BY TABLE_SCHEMA, TABLE_NAME, ORDINAL_POSITION
                """)
                
                column_rows = cursor.fetchall()
                
                # Organize columns by table
                columns = {}
                for row in column_rows:
                    table_key = f"{row['schema_name']}.{row['table_name']}"
                    if table_key not in columns:
                        columns[table_key] = []
                    
                    columns[table_key].append({
                        "name": row['column_name'],
                        "type": row['DATA_TYPE'],
                        "nullable": row['IS_NULLABLE'] == 'YES',
                        "default": row['COLUMN_DEFAULT'],
                        "position": row['ORDINAL_POSITION'],
                        "precision": row['NUMERIC_PRECISION'],
                        "scale": row['NUMERIC_SCALE'],
                        "max_length": row['CHARACTER_MAXIMUM_LENGTH']
                    })
                
                cursor.close()
                
                return SchemaInfo(
                    tables=tables,
                    views=views,
                    columns=columns
                )
                
        except Exception as e:
            raise QueryExecutionError(
                f"Failed to get schema info from Snowflake: {str(e)}",
                engine=self.engine_name,
                original_error=e
            )
    
    def estimate_query_cost(self, logical_plan: LogicalPlan) -> CostEstimate:
        """Estimate query cost using Snowflake's EXPLAIN functionality."""
        try:
            # Compile the logical plan to SQL
            sql_query = self.compile_sql(logical_plan)
            
            # Use EXPLAIN to get cost estimates
            explain_sql = f"EXPLAIN {sql_query.sql}"
            
            with self.connection_manager.get_connection() as conn:
                cursor = conn.cursor(DictCursor)
                cursor.execute(explain_sql, sql_query.parameters or {})
                explain_result = cursor.fetchall()
                cursor.close()
                
                # Parse explain output for cost estimates
                estimated_rows = 1000  # Default estimate
                estimated_bytes = 10000  # Default estimate
                complexity_score = 0.1  # Default complexity
                
                # Analyze explain plan for better estimates
                for row in explain_result:
                    operation = row.get('operation', '').upper()
                    if 'SCAN' in operation:
                        complexity_score += 0.1
                    elif 'JOIN' in operation:
                        complexity_score += 0.2
                        estimated_rows *= 2
                    elif 'AGGREGATE' in operation:
                        complexity_score += 0.15
                        estimated_rows = max(1, estimated_rows // 10)
                
                # Estimate time based on complexity and data size
                estimated_time_ms = max(100, complexity_score * 1000 + (estimated_bytes / 1000))
                
                return CostEstimate(
                    estimated_rows=int(estimated_rows),
                    estimated_bytes=int(estimated_bytes),
                    estimated_time_ms=estimated_time_ms,
                    complexity_score=min(1.0, complexity_score)
                )
                
        except Exception as e:
            logger.warning(f"Failed to estimate query cost: {e}")
            # Return default estimates if explain fails
            return CostEstimate(
                estimated_rows=1000,
                estimated_bytes=10000,
                estimated_time_ms=500.0,
                complexity_score=0.5
            )
    
    def _validate_sql_query(self, sql_query: SQLQuery):
        """Validate SQL query before execution."""
        if not sql_query.sql or not sql_query.sql.strip():
            raise QueryExecutionError(
                "EMPTY_QUERY: Empty SQL query provided",
                engine=self.engine_name
            )
        
        # Check query size limits
        if len(sql_query.sql) > self.capabilities.max_query_size:
            raise QueryExecutionError(
                f"Query size ({len(sql_query.sql)} chars) exceeds maximum allowed ({self.capabilities.max_query_size})",
                engine=self.engine_name
            )
    
    def _get_column_metadata(self, cursor) -> List[Dict[str, Any]]:
        """Get column metadata from cursor description."""
        columns = []
        if cursor.description:
            for i, desc in enumerate(cursor.description):
                column_info = {
                    "name": desc.name,
                    "type": self._map_snowflake_type(desc.type_code),
                    "nullable": True,  # Snowflake allows NULL by default
                    "position": i,
                    "precision": getattr(desc, 'precision', None),
                    "scale": getattr(desc, 'scale', None)
                }
                columns.append(column_info)
        
        return columns
    
    def _map_snowflake_type(self, type_code: int) -> str:
        """Map Snowflake type codes to string representations."""
        # Snowflake type code mappings
        type_mapping = {
            0: "NUMBER",
            1: "REAL", 
            2: "TEXT",
            3: "DATE",
            4: "TIMESTAMP",
            5: "VARIANT",
            6: "TIMESTAMP_LTZ",
            7: "TIMESTAMP_TZ",
            8: "TIMESTAMP_NTZ",
            9: "OBJECT",
            10: "ARRAY",
            11: "BINARY",
            12: "TIME",
            13: "BOOLEAN"
        }
        return type_mapping.get(type_code, "UNKNOWN")
    
    def _convert_rows_to_dicts(self, rows: List, columns: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Convert rows to dictionaries with proper type handling."""
        if not rows:
            return []
        
        # If rows are already dictionaries (DictCursor), return as-is
        if isinstance(rows[0], dict):
            return rows
        
        # Convert tuple rows to dictionaries
        data = []
        for row in rows:
            row_dict = {}
            for i, column in enumerate(columns):
                value = row[i] if i < len(row) else None
                row_dict[column["name"]] = self._convert_snowflake_value(value)
            data.append(row_dict)
        return data
    
    def _convert_snowflake_value(self, value: Any) -> Any:
        """Convert Snowflake values to appropriate Python types."""
        if value is None:
            return None
        
        # Handle Snowflake-specific types
        if hasattr(value, 'isoformat'):  # datetime objects
            return value.isoformat()
        elif isinstance(value, (dict, list)):  # VARIANT, OBJECT, ARRAY types
            return value
        else:
            return value
    
    def _get_query_statistics(self, cursor) -> Dict[str, Any]:
        """Get query statistics from the current cursor."""
        stats = {
            'query_id': getattr(cursor, 'sfqid', None),
            'bytes_scanned': 0,
            'credits_used': 0,
            'compilation_time': 0.0,
            'partitions_scanned': 0,
            'result_cache_hit': False
        }
        
        # Try to get additional statistics if available
        try:
            if hasattr(cursor, 'get_query_id'):
                query_id = cursor.get_query_id()
                if query_id:
                    stats.update(self._get_query_statistics_by_id(query_id))
        except Exception:
            pass  # Statistics are optional
        
        return stats
    
    def _get_query_statistics_by_id(self, query_id: str) -> Dict[str, Any]:
        """Get detailed query statistics by query ID."""
        try:
            with self.connection_manager.get_connection() as conn:
                cursor = conn.cursor(DictCursor)
                
                cursor.execute("""
                    SELECT 
                        BYTES_SCANNED,
                        CREDITS_USED_CLOUD_SERVICES,
                        COMPILATION_TIME,
                        PARTITIONS_SCANNED,
                        PARTITIONS_TOTAL,
                        RESULT_CACHE_HIT
                    FROM TABLE(INFORMATION_SCHEMA.QUERY_HISTORY())
                    WHERE QUERY_ID = %s
                """, (query_id,))
                
                result = cursor.fetchone()
                cursor.close()
                
                if result:
                    return {
                        'bytes_scanned': result.get('BYTES_SCANNED', 0) or 0,
                        'credits_used': result.get('CREDITS_USED_CLOUD_SERVICES', 0) or 0,
                        'compilation_time': result.get('COMPILATION_TIME', 0) or 0,
                        'partitions_scanned': result.get('PARTITIONS_SCANNED', 0) or 0,
                        'partitions_total': result.get('PARTITIONS_TOTAL', 0) or 0,
                        'result_cache_hit': result.get('RESULT_CACHE_HIT', False) or False
                    }
        except Exception:
            pass  # Statistics are optional
        
        return {}
    
    def validate_sql(self, sql: str) -> Dict[str, Any]:
        """Validate SQL syntax using Snowflake's EXPLAIN functionality."""
        if not sql or not sql.strip():
            return {"valid": False, "errors": ["Empty SQL query"]}
        
        try:
            with self.connection_manager.get_connection() as conn:
                cursor = conn.cursor()
                
                # Use EXPLAIN to validate syntax without execution
                explain_sql = f"EXPLAIN {sql}"
                cursor.execute(explain_sql)
                cursor.fetchall()  # Consume results
                cursor.close()
                
                return {"valid": True, "errors": []}
                
        except ProgrammingError as e:
            error_msg = str(e)
            if "does not exist" in error_msg.lower():
                return {"valid": False, "errors": ["Table or object not found"]}
            elif "syntax error" in error_msg.lower():
                return {"valid": False, "errors": [f"Syntax error: {error_msg}"]}
            else:
                return {"valid": False, "errors": [error_msg]}
        except Exception as e:
            return {"valid": False, "errors": [f"Validation error: {str(e)}"]}
    
    def get_table_stats(self, table_name: str, schema_name: Optional[str] = None) -> Dict[str, Any]:
        """Get statistics for a Snowflake table."""
        try:
            schema = schema_name or self.config.schema or 'PUBLIC'
            
            with self.connection_manager.get_connection() as conn:
                cursor = conn.cursor(DictCursor)
                
                cursor.execute("""
                    SELECT 
                        ROW_COUNT,
                        BYTES,
                        CREATED,
                        LAST_ALTERED
                    FROM INFORMATION_SCHEMA.TABLES
                    WHERE TABLE_CATALOG = %s
                    AND TABLE_SCHEMA = %s
                    AND TABLE_NAME = %s
                """, (self.config.database, schema, table_name))
                
                result = cursor.fetchone()
                cursor.close()
                
                if result:
                    return {
                        "row_count": result.get('ROW_COUNT'),
                        "size_bytes": result.get('BYTES'),
                        "created": result.get('CREATED'),
                        "last_updated": result.get('LAST_ALTERED')
                    }
                else:
                    return {
                        "row_count": None,
                        "size_bytes": None,
                        "created": None,
                        "last_updated": None
                    }
                    
        except Exception as e:
            logger.error(f"Failed to get table stats: {e}")
            return {
                "row_count": None,
                "size_bytes": None,
                "created": None,
                "last_updated": None
            }
    
    def set_warehouse(self, warehouse: str):
        """Set the Snowflake warehouse for queries."""
        if isinstance(self.connection_manager, SnowflakeConnectionManager):
            self.connection_manager.set_session_parameter('WAREHOUSE', warehouse)
    
    def set_role(self, role: str):
        """Set the Snowflake role for queries."""
        if isinstance(self.connection_manager, SnowflakeConnectionManager):
            self.connection_manager.set_session_parameter('ROLE', role)