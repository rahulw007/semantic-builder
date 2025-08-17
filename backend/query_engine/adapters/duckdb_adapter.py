"""
DuckDB adapter implementation.
Provides DuckDB-specific connection management, SQL compilation,
and optimizations for analytical workloads and columnar processing.
"""

import logging
import re
from typing import Dict, Any, Optional, List, Union
from contextlib import contextmanager
from datetime import datetime
import json
import os

try:
    import duckdb
    DUCKDB_AVAILABLE = True
except ImportError:
    DUCKDB_AVAILABLE = False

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


class DuckDBQueryCompiler:
    """DuckDB-specific SQL query compiler with analytical optimizations."""
    
    def __init__(self, capabilities: EngineCapabilities):
        self.capabilities = capabilities
        self.parameter_counter = 0
        self.parameters = {}
    
    def compile(self, logical_plan: LogicalPlan) -> SQLQuery:
        """Compile logical plan to DuckDB SQL."""
        if not DUCKDB_AVAILABLE:
            raise UnsupportedOperationError(
                "DuckDB not available. Install duckdb package.",
                engine="duckdb"
            )
        
        self.parameter_counter = 0
        self.parameters = {}
        
        # Validate plan against DuckDB capabilities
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
            engine="duckdb"
        )
    
    def _validate_plan(self, logical_plan: LogicalPlan):
        """Validate logical plan against DuckDB capabilities."""
        # DuckDB supports most SQL features, minimal validation needed
        pass
    
    def _build_select_clause(self, logical_plan: LogicalPlan) -> str:
        """Build SELECT clause with DuckDB-specific optimizations."""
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
        """Build aggregation expression with DuckDB functions."""
        func_name = agg.function.value.upper()
        column = agg.column
        
        # DuckDB-specific aggregation functions
        if func_name == "DISTINCT_COUNT":
            expr = f"COUNT(DISTINCT {column})"
        elif func_name == "STRING_AGG":
            separator = agg.parameters.get("separator", ",")
            expr = f"STRING_AGG({column}, '{separator}')"
        elif func_name == "ARRAY_AGG":
            expr = f"ARRAY_AGG({column})"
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
        """Build FROM clause with DuckDB file source support."""
        if not logical_plan.data_sources:
            return ""
        
        from_items = []
        for source in logical_plan.data_sources:
            # Handle file-based sources (Parquet, CSV, JSON)
            if self._is_file_source(source.name):
                table_name = self._build_file_source_expression(source.name)
            else:
                # Regular table
                table_parts = []
                if source.schema:
                    table_parts.append(source.schema)
                table_parts.append(source.name)
                table_name = ".".join(table_parts)
            
            if source.alias:
                table_name += f" AS {source.alias}"
            from_items.append(table_name)
        
        return f"FROM {', '.join(from_items)}"
    
    def _is_file_source(self, source_name: str) -> bool:
        """Check if source is a file-based source."""
        file_extensions = ['.parquet', '.csv', '.json', '.jsonl', '.tsv']
        return any(source_name.lower().endswith(ext) for ext in file_extensions)
    
    def _build_file_source_expression(self, file_path: str) -> str:
        """Build DuckDB file source expression."""
        if file_path.lower().endswith('.parquet'):
            return f"read_parquet('{file_path}')"
        elif file_path.lower().endswith('.csv'):
            return f"read_csv_auto('{file_path}')"
        elif file_path.lower().endswith(('.json', '.jsonl')):
            return f"read_json_auto('{file_path}')"
        elif file_path.lower().endswith('.tsv'):
            return f"read_csv_auto('{file_path}', delim='\\t')"
        else:
            # Default to CSV auto-detection
            return f"read_csv_auto('{file_path}')"
    
    def _build_join_clauses(self, logical_plan: LogicalPlan) -> List[str]:
        """Build JOIN clauses."""
        join_clauses = []
        
        for join in logical_plan.joins:
            join_type = join.type.value.upper()
            right_table = join.right_table
            
            # Handle file sources in joins
            if self._is_file_source(right_table):
                right_table = self._build_file_source_expression(right_table)
            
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
        """Build individual filter condition with DuckDB parameter binding."""
        column = filter_item.column
        operator = filter_item.operator.value
        value = filter_item.value
        
        if operator.upper() == "IN":
            if isinstance(value, (list, tuple)):
                placeholders = []
                for v in value:
                    param_name = f"param_{self.parameter_counter}"
                    self.parameters[param_name] = v
                    placeholders.append(f"${self.parameter_counter + 1}")
                    self.parameter_counter += 1
                return f"{column} IN ({', '.join(placeholders)})"
        
        elif operator.upper() == "BETWEEN":
            if isinstance(value, (list, tuple)) and len(value) == 2:
                param1 = f"param_{self.parameter_counter}"
                param2 = f"param_{self.parameter_counter + 1}"
                self.parameters[param1] = value[0]
                self.parameters[param2] = value[1]
                placeholder1 = f"${self.parameter_counter + 1}"
                placeholder2 = f"${self.parameter_counter + 2}"
                self.parameter_counter += 2
                return f"{column} BETWEEN {placeholder1} AND {placeholder2}"
        
        elif operator.upper() in ("LIKE", "ILIKE"):
            param_name = f"param_{self.parameter_counter}"
            self.parameters[param_name] = value
            placeholder = f"${self.parameter_counter + 1}"
            self.parameter_counter += 1
            # DuckDB supports ILIKE for case-insensitive matching
            op = "ILIKE" if operator.upper() == "ILIKE" else "LIKE"
            return f"{column} {op} {placeholder}"
        
        elif operator.upper() == "IS NULL":
            return f"{column} IS NULL"
        
        elif operator.upper() == "IS NOT NULL":
            return f"{column} IS NOT NULL"
        
        else:
            param_name = f"param_{self.parameter_counter}"
            self.parameters[param_name] = value
            placeholder = f"${self.parameter_counter + 1}"
            self.parameter_counter += 1
            return f"{column} {operator} {placeholder}"
    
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
                            for agg_func in ["COUNT", "SUM", "AVG", "MIN", "MAX", "STRING_AGG", "ARRAY_AGG"]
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


class DuckDBConnectionManager(ConnectionManager):
    """Connection manager for DuckDB with file-based and in-memory support."""
    
    def __init__(self, config: ConnectionConfig):
        super().__init__(config)
        self._connection = None
        self._is_memory_db = config.database == ":memory:" or not config.database
    
    def create_connection(self):
        """Create a new DuckDB connection."""
        if not DUCKDB_AVAILABLE:
            raise ConnectionError(
                "DuckDB not available. Install duckdb package.",
                engine="duckdb"
            )
        
        try:
            # For in-memory databases, reuse the same connection
            if self._is_memory_db and self._connection is not None:
                return self._connection
                
            # DuckDB database path (can be file path or :memory:)
            db_path = self.config.database or ":memory:"
            
            # Create connection with configuration
            connection = duckdb.connect(db_path)
            
            # Configure DuckDB settings for analytical workloads
            self._configure_connection(connection)
            
            # Store connection for in-memory databases
            if self._is_memory_db:
                self._connection = connection
                
            return connection
            
        except Exception as e:
            raise ConnectionError(f"Failed to connect to DuckDB: {e}", engine="duckdb")
    
    def _configure_connection(self, connection):
        """Configure DuckDB connection for optimal analytical performance."""
        try:
            # Optimize memory usage (use a fixed amount instead of percentage)
            try:
                connection.execute("SET memory_limit = '2GB'")  # Use 2GB memory limit
            except:
                # Fallback for older DuckDB versions
                pass
            
            # Enable query progress for long-running queries (if supported)
            try:
                connection.execute("SET enable_progress_bar = true")
            except:
                pass  # Not all DuckDB versions support this
            
            # Configure file format settings
            try:
                connection.execute("SET preserve_insertion_order = false")  # Better performance
            except:
                pass  # Not all DuckDB versions support this
            
            # Enable experimental features for better analytics (if supported)
            try:
                connection.execute("SET experimental_parallel_csv = true")
            except:
                pass  # Not all DuckDB versions support this
            
        except Exception as e:
            logger.warning(f"Failed to configure DuckDB connection: {e}")
    
    def test_connection(self) -> bool:
        """Test DuckDB connection."""
        try:
            with self.get_connection() as conn:
                conn.execute("SELECT 1").fetchone()
                return True
        except Exception as e:
            logger.error(f"DuckDB connection test failed: {e}")
            return False
    
    def close_connection(self, connection):
        """Close DuckDB connection."""
        # Don't close in-memory database connections
        if self._is_memory_db and connection == self._connection:
            return
            
        if connection:
            try:
                connection.close()
            except Exception as e:
                logger.warning(f"Error closing DuckDB connection: {e}")


class DuckDBAdapter(EngineAdapter):
    """DuckDB database engine adapter.
    
    Provides DuckDB-specific implementation with optimizations for:
    - Analytical workloads and columnar processing
    - File-based data sources (Parquet, CSV, JSON)
    - In-memory and persistent database modes
    - Parallel query execution
    """
    
    @property
    def engine_name(self) -> str:
        return "duckdb"
    
    @property
    def engine_version(self) -> str:
        if not DUCKDB_AVAILABLE:
            return "unavailable"
        try:
            return duckdb.__version__
        except Exception:
            return "unknown"
    
    def _create_connection_manager(self, config: ConnectionConfig) -> ConnectionManager:
        return DuckDBConnectionManager(config)
    
    def _get_engine_capabilities(self) -> EngineCapabilities:
        return EngineCapabilities(
            supports_cte=True,
            supports_window_functions=True,
            supports_recursive_cte=True,
            supports_lateral_joins=True,
            supported_data_types=[
                'BOOLEAN', 'TINYINT', 'SMALLINT', 'INTEGER', 'BIGINT', 'UTINYINT', 'USMALLINT', 
                'UINTEGER', 'UBIGINT', 'REAL', 'DOUBLE', 'DECIMAL', 'NUMERIC',
                'VARCHAR', 'CHAR', 'TEXT', 'STRING', 'BLOB',
                'DATE', 'TIME', 'TIMESTAMP', 'TIMESTAMPTZ', 'INTERVAL',
                'ARRAY', 'LIST', 'STRUCT', 'MAP', 'UNION', 'JSON'
            ],
            supported_functions=[
                # Aggregate functions
                'avg', 'count', 'max', 'min', 'sum', 'stddev', 'variance',
                'string_agg', 'array_agg', 'list', 'histogram',
                # String functions
                'concat', 'length', 'lower', 'upper', 'substr', 'substring', 'trim', 'ltrim', 'rtrim',
                'replace', 'regexp_replace', 'split', 'split_part', 'format',
                # Date/time functions
                'current_date', 'current_time', 'current_timestamp', 'date_add', 'date_diff',
                'date_trunc', 'extract', 'strftime', 'strptime',
                # Math functions
                'abs', 'ceil', 'floor', 'round', 'power', 'sqrt', 'log', 'exp', 'sin', 'cos', 'tan',
                # Window functions
                'row_number', 'rank', 'dense_rank', 'lag', 'lead', 'first_value', 'last_value',
                'ntile', 'percent_rank', 'cume_dist',
                # Array/List functions
                'array_length', 'array_slice', 'array_contains', 'unnest',
                # JSON functions
                'json_extract', 'json_extract_path', 'json_valid', 'json_array_length',
                # File functions
                'read_parquet', 'read_csv', 'read_json'
            ],
            max_query_size=10000000,  # 10MB
            max_result_rows=10000000,  # 10M rows
            max_concurrent_queries=50,  # DuckDB handles parallelism internally
            supports_query_hints=False,
            supports_parallel_execution=True,
            supports_result_caching=False,
            supports_row_level_security=False,
            supports_column_masking=False
        )
    
    def connect(self) -> bool:
        """Connect to DuckDB."""
        try:
            return self.connection_manager.health_check()
        except Exception as e:
            logger.error(f"DuckDB connection failed: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from DuckDB."""
        # DuckDB connections are managed per-query for file-based databases
        pass
    
    def compile_sql(self, logical_plan: LogicalPlan) -> SQLQuery:
        """Compile logical plan to DuckDB SQL."""
        try:
            compiler = DuckDBQueryCompiler(self.capabilities)
            return compiler.compile(logical_plan)
        except Exception as e:
            raise QueryExecutionError(
                f"Failed to compile SQL for DuckDB: {str(e)}",
                engine=self.engine_name,
                original_error=e
            )
    
    def execute_query(self, sql_query: SQLQuery) -> QueryResult:
        """Execute SQL query on DuckDB with comprehensive error handling."""
        if not DUCKDB_AVAILABLE:
            raise QueryExecutionError(
                "DuckDB not available. Install duckdb package.",
                engine=self.engine_name
            )
        
        start_time = datetime.now()
        compilation_start = datetime.now()
        
        try:
            # Validate SQL before execution
            self._validate_sql_query(sql_query)
            
            with self.connection_manager.get_connection() as conn:
                compilation_time = (datetime.now() - compilation_start).total_seconds() * 1000
                execution_start = datetime.now()
                
                # Execute query with parameters
                if sql_query.parameters:
                    # Convert parameters to list for DuckDB positional binding
                    param_values = list(sql_query.parameters.values())
                    result = conn.execute(sql_query.sql, param_values)
                else:
                    result = conn.execute(sql_query.sql)
                
                # Fetch results
                rows = result.fetchall()
                
                # Get column metadata
                columns = self._get_column_metadata(result)
                
                # Convert rows to proper format
                data = self._convert_rows_to_dicts(rows, columns)
                
                end_time = datetime.now()
                execution_time = (end_time - start_time).total_seconds() * 1000
                query_execution_time = (end_time - execution_start).total_seconds() * 1000
                
                # Calculate bytes processed (approximate)
                bytes_processed = self._estimate_bytes_processed(data, columns)
                
                return QueryResult(
                    data=data,
                    columns=columns,
                    row_count=len(data),
                    execution_time_ms=execution_time,
                    bytes_processed=bytes_processed,
                    engine=self.engine_name,
                    query_id=None,  # DuckDB doesn't have query IDs
                    compilation_time_ms=compilation_time,
                    planning_time_ms=0.0,  # DuckDB doesn't separate planning
                    metadata={
                        "duckdb_version": self.engine_version,
                        "database": self.config.database,
                        "query_execution_time_ms": query_execution_time,
                        "parallel_execution": True
                    }
                )
                
        except Exception as e:
            error_msg = str(e).lower()
            
            if "no such table" in error_msg or "table does not exist" in error_msg:
                raise QueryExecutionError(
                    f"TABLE_NOT_FOUND: {str(e)}",
                    engine=self.engine_name,
                    sql=sql_query.sql,
                    original_error=e
                )
            elif "no such column" in error_msg or "column does not exist" in error_msg:
                raise QueryExecutionError(
                    f"COLUMN_NOT_FOUND: {str(e)}",
                    engine=self.engine_name,
                    sql=sql_query.sql,
                    original_error=e
                )
            elif "syntax error" in error_msg or "parser error" in error_msg:
                raise QueryExecutionError(
                    f"SYNTAX_ERROR: {str(e)}",
                    engine=self.engine_name,
                    sql=sql_query.sql,
                    original_error=e
                )
            elif "out of memory" in error_msg:
                raise QueryExecutionError(
                    f"MEMORY_ERROR: Query exceeded available memory: {str(e)}",
                    engine=self.engine_name,
                    sql=sql_query.sql,
                    original_error=e
                )
            elif "file not found" in error_msg or "no such file" in error_msg:
                raise QueryExecutionError(
                    f"FILE_NOT_FOUND: {str(e)}",
                    engine=self.engine_name,
                    sql=sql_query.sql,
                    original_error=e
                )
            else:
                raise QueryExecutionError(
                    f"UNKNOWN_ERROR: Unexpected error during DuckDB query execution: {str(e)}",
                    engine=self.engine_name,
                    sql=sql_query.sql,
                    original_error=e
                )
    
    def execute_query_async(self, sql_query: SQLQuery) -> str:
        """Execute SQL query asynchronously (DuckDB doesn't support true async, returns immediately)."""
        # DuckDB doesn't have native async support, so we execute synchronously
        # and return a mock query ID
        import uuid
        query_id = str(uuid.uuid4())
        
        # Store result for later retrieval (in a real implementation, this would use a task queue)
        try:
            result = self.execute_query(sql_query)
            # In a real implementation, store this result with the query_id
            return query_id
        except Exception as e:
            raise QueryExecutionError(
                f"Failed to execute async query on DuckDB: {str(e)}",
                engine=self.engine_name,
                sql=sql_query.sql,
                original_error=e
            )
    
    def get_query_status(self, query_id: str) -> Dict[str, Any]:
        """Get the status of an asynchronous query."""
        # DuckDB doesn't support async queries, so always return completed
        return {
            "status": "completed",
            "query_id": query_id,
            "engine": self.engine_name,
            "message": "DuckDB executes queries synchronously"
        }
    
    def get_query_results(self, query_id: str) -> QueryResult:
        """Get results from an asynchronous query."""
        # In a real implementation, retrieve stored results by query_id
        raise QueryExecutionError(
            "Async query results not implemented for DuckDB",
            engine=self.engine_name
        )
    
    def cancel_query(self, query_id: str) -> bool:
        """Cancel a running query."""
        # DuckDB doesn't support query cancellation in the same way as other engines
        return False
    
    def get_schema_info(self, schema_name: Optional[str] = None) -> SchemaInfo:
        """Get schema information from DuckDB."""
        try:
            with self.connection_manager.get_connection() as conn:
                # Get tables
                tables_query = """
                    SELECT table_name, table_type, table_schema
                    FROM information_schema.tables
                    WHERE table_schema NOT IN ('information_schema', 'pg_catalog')
                """
                if schema_name:
                    tables_query += f" AND table_schema = '{schema_name}'"
                
                tables_result = conn.execute(tables_query).fetchall()
                tables = [
                    {
                        "name": row[0],
                        "type": row[1],
                        "schema": row[2]
                    }
                    for row in tables_result
                ]
                
                # Get views (included in tables query for DuckDB)
                views = [t for t in tables if t["type"] == "VIEW"]
                tables = [t for t in tables if t["type"] == "BASE TABLE"]
                
                # Get columns
                columns = {}
                for table in tables + views:
                    table_name = table["name"]
                    schema = table["schema"]
                    
                    columns_query = f"""
                        SELECT column_name, data_type, is_nullable, column_default
                        FROM information_schema.columns
                        WHERE table_name = '{table_name}' AND table_schema = '{schema}'
                        ORDER BY ordinal_position
                    """
                    
                    columns_result = conn.execute(columns_query).fetchall()
                    columns[table_name] = [
                        {
                            "name": row[0],
                            "type": row[1],
                            "nullable": row[2] == "YES",
                            "default": row[3]
                        }
                        for row in columns_result
                    ]
                
                return SchemaInfo(
                    tables=tables,
                    views=views,
                    columns=columns,
                    functions=[],  # DuckDB function introspection is limited
                    procedures=[]
                )
                
        except Exception as e:
            raise QueryExecutionError(
                f"Failed to get schema info from DuckDB: {str(e)}",
                engine=self.engine_name,
                original_error=e
            )
    
    def estimate_query_cost(self, logical_plan: LogicalPlan) -> CostEstimate:
        """Estimate query cost for DuckDB."""
        # DuckDB doesn't provide detailed cost estimation
        # Return a basic estimate based on plan complexity
        
        base_cost = 1.0
        
        # Add cost for each operation
        for operation in logical_plan.operations:
            if operation.type.value in ["join", "window"]:
                base_cost *= 2.0
            elif operation.type.value in ["group_by", "order_by"]:
                base_cost *= 1.5
        
        # Add cost for joins
        base_cost *= (1.0 + len(logical_plan.joins) * 0.5)
        
        # Add cost for aggregations
        base_cost *= (1.0 + len(logical_plan.aggregations) * 0.3)
        
        return CostEstimate(
            estimated_rows=1000,  # Default estimate
            estimated_bytes=int(base_cost * 1024),  # Rough estimate
            estimated_time_ms=base_cost * 100,  # Rough estimate
            complexity_score=base_cost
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
    
    def _get_column_metadata(self, result) -> List[Dict[str, Any]]:
        """Get column metadata from DuckDB result."""
        columns = []
        if hasattr(result, 'description') and result.description:
            for i, desc in enumerate(result.description):
                column_info = {
                    "name": desc[0],
                    "type": self._map_duckdb_type(desc[1]) if len(desc) > 1 else "VARCHAR",
                    "nullable": True,  # DuckDB allows NULL by default
                    "position": i,
                    "precision": None,
                    "scale": None
                }
                columns.append(column_info)
        
        return columns
    
    def _map_duckdb_type(self, duckdb_type) -> str:
        """Map DuckDB internal types to standard SQL types."""
        if hasattr(duckdb_type, '__name__'):
            type_name = duckdb_type.__name__.upper()
        else:
            type_name = str(duckdb_type).upper()
        
        # Map common DuckDB types
        type_mapping = {
            'INT32': 'INTEGER',
            'INT64': 'BIGINT',
            'FLOAT': 'REAL',
            'DOUBLE': 'DOUBLE',
            'STRING': 'VARCHAR',
            'BOOL': 'BOOLEAN',
            'DATE32': 'DATE',
            'TIMESTAMP': 'TIMESTAMP'
        }
        
        return type_mapping.get(type_name, type_name)
    
    def _convert_rows_to_dicts(self, rows: List, columns: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Convert rows to dictionaries with proper type handling."""
        data = []
        for row in rows:
            row_dict = {}
            for i, column in enumerate(columns):
                value = row[i] if i < len(row) else None
                row_dict[column["name"]] = self._convert_duckdb_value(value)
            data.append(row_dict)
        return data
    
    def _convert_duckdb_value(self, value: Any) -> Any:
        """Convert DuckDB values to JSON-serializable types."""
        if value is None:
            return None
        
        # Handle DuckDB-specific types
        if hasattr(value, 'isoformat'):  # datetime objects
            return value.isoformat()
        elif isinstance(value, (list, tuple)):  # Arrays/Lists
            return [self._convert_duckdb_value(v) for v in value]
        elif isinstance(value, dict):  # Structs/Maps
            return {k: self._convert_duckdb_value(v) for k, v in value.items()}
        else:
            return value
    
    def _estimate_bytes_processed(self, data: List[Dict[str, Any]], columns: List[Dict[str, Any]]) -> int:
        """Estimate bytes processed based on result size."""
        if not data:
            return 0
        
        # Rough estimate: average row size * number of rows
        sample_row = data[0] if data else {}
        estimated_row_size = sum(
            len(str(value).encode('utf-8')) if value is not None else 0
            for value in sample_row.values()
        )
        
        return estimated_row_size * len(data)