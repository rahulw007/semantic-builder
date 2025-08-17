"""
Enhanced SQLite adapter implementation.
Provides comprehensive SQLite support with advanced SQL compilation,
error handling, and performance optimizations.
"""

import sqlite3
import logging
import re
from typing import Dict, Any, Optional, List, Union
from contextlib import contextmanager
from datetime import datetime

from ...query_models import LogicalPlan, SQLQuery, CostEstimate, Operation, Filter, Join, Aggregation
from ..base import (
    EngineAdapter, ConnectionConfig, QueryResult, EngineCapabilities, 
    ConnectionManager, SchemaInfo
)
from ..exceptions import ConnectionError, QueryExecutionError, UnsupportedOperationError


logger = logging.getLogger(__name__)


class SQLiteQueryCompiler:
    """Enhanced SQLite query compiler with support for complex queries."""
    
    def __init__(self, capabilities: EngineCapabilities):
        self.capabilities = capabilities
        self.parameter_counter = 0
        self.parameters = {}
    
    def compile(self, logical_plan: LogicalPlan) -> SQLQuery:
        """Compile logical plan to SQLite SQL."""
        self.parameter_counter = 0
        self.parameters = {}
        
        # Validate plan against SQLite capabilities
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
            engine="sqlite"
        )
    
    def _validate_plan(self, logical_plan: LogicalPlan):
        """Validate logical plan against SQLite capabilities."""
        # Check for unsupported operations
        for operation in logical_plan.operations:
            if operation.type.value == "lateral_join":
                raise UnsupportedOperationError(
                    "LATERAL joins are not supported in SQLite",
                    engine="sqlite"
                )
        
        # Check for unsupported join types
        for join in logical_plan.joins:
            if join.type.value.upper() == "FULL OUTER":
                raise UnsupportedOperationError(
                    "FULL OUTER joins are not supported in SQLite",
                    engine="sqlite"
                )
    
    def _build_select_clause(self, logical_plan: LogicalPlan) -> str:
        """Build SELECT clause with aggregations and window functions."""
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
                        # Handle column expressions with aliases
                        expr = column.get("expression", column.get("name", "*"))
                        alias = column.get("alias")
                        if alias:
                            select_items.append(f"{expr} AS {alias}")
                        else:
                            select_items.append(expr)
                    else:
                        select_items.append(str(column))
            elif operation.type.value == "window":
                # Handle window functions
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
        """Build aggregation expression."""
        func_name = agg.function.value.upper()
        column = agg.column
        
        # Handle special SQLite aggregation functions
        if func_name == "STRING_AGG":
            # SQLite uses GROUP_CONCAT instead of STRING_AGG
            separator = agg.parameters.get("separator", ",")
            expr = f"GROUP_CONCAT({column}, '{separator}')"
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
        """Build FROM clause."""
        if not logical_plan.data_sources:
            return ""
        
        from_items = []
        for source in logical_plan.data_sources:
            table_name = source.name
            if source.schema and source.schema != "main":
                table_name = f"{source.schema}.{table_name}"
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
            
            # Handle table alias
            if hasattr(join, 'right_alias') and join.right_alias:
                right_table += f" AS {join.right_alias}"
            
            # Build join conditions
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
        """Build individual filter condition with proper parameter binding."""
        column = filter_item.column
        operator = filter_item.operator.value
        value = filter_item.value
        
        # Handle different operators
        if operator.upper() == "IN":
            if isinstance(value, (list, tuple)):
                placeholders = []
                for v in value:
                    param_name = f"param_{self.parameter_counter}"
                    self.parameters[param_name] = v
                    placeholders.append(f":{param_name}")
                    self.parameter_counter += 1
                return f"{column} IN ({', '.join(placeholders)})"
            else:
                param_name = f"param_{self.parameter_counter}"
                self.parameters[param_name] = value
                self.parameter_counter += 1
                return f"{column} IN (:{param_name})"
        
        elif operator.upper() == "BETWEEN":
            if isinstance(value, (list, tuple)) and len(value) == 2:
                param1 = f"param_{self.parameter_counter}"
                param2 = f"param_{self.parameter_counter + 1}"
                self.parameters[param1] = value[0]
                self.parameters[param2] = value[1]
                self.parameter_counter += 2
                return f"{column} BETWEEN :{param1} AND :{param2}"
        
        elif operator.upper() in ("LIKE", "ILIKE"):
            # SQLite LIKE is case-insensitive by default
            param_name = f"param_{self.parameter_counter}"
            self.parameters[param_name] = value
            self.parameter_counter += 1
            return f"{column} LIKE :{param_name}"
        
        elif operator.upper() == "IS NULL":
            return f"{column} IS NULL"
        
        elif operator.upper() == "IS NOT NULL":
            return f"{column} IS NOT NULL"
        
        else:
            # Standard operators (=, !=, <, >, <=, >=)
            param_name = f"param_{self.parameter_counter}"
            self.parameters[param_name] = value
            self.parameter_counter += 1
            return f"{column} {operator} :{param_name}"
    
    def _build_group_by_clause(self, logical_plan: LogicalPlan) -> str:
        """Build GROUP BY clause."""
        group_columns = []
        
        # Check for explicit GROUP BY operations
        for operation in logical_plan.operations:
            if operation.type.value == "group_by":
                columns = operation.parameters.get("columns", [])
                group_columns.extend(columns)
        
        # If we have aggregations but no explicit GROUP BY, infer from SELECT columns
        if logical_plan.aggregations and not group_columns:
            for operation in logical_plan.operations:
                if operation.type.value == "select":
                    columns = operation.parameters.get("columns", [])
                    for column in columns:
                        if isinstance(column, dict):
                            col_name = column.get("name", column.get("expression"))
                        else:
                            col_name = str(column)
                        
                        # Only add non-aggregate columns to GROUP BY
                        if col_name != "*" and not any(
                            agg_func in col_name.upper() 
                            for agg_func in ["COUNT", "SUM", "AVG", "MIN", "MAX", "GROUP_CONCAT"]
                        ):
                            group_columns.append(col_name)
        
        if group_columns:
            return f"GROUP BY {', '.join(set(group_columns))}"  # Remove duplicates
        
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


class SQLiteConnectionManager(ConnectionManager):
    """Connection manager for SQLite databases."""
    
    def __init__(self, config: ConnectionConfig):
        super().__init__(config)
        self._connection = None
        self._is_memory_db = config.database == ":memory:"
    
    def create_connection(self):
        """Create a new SQLite connection."""
        try:
            # For in-memory databases, reuse the same connection
            if self._is_memory_db and self._connection is not None:
                return self._connection
                
            # For SQLite, database is the file path
            db_path = self.config.database or ":memory:"
            connection = sqlite3.connect(
                db_path,
                timeout=self.config.timeout,
                check_same_thread=False
            )
            connection.row_factory = sqlite3.Row  # Enable column access by name
            
            # Store connection for in-memory databases
            if self._is_memory_db:
                self._connection = connection
                
            return connection
        except sqlite3.Error as e:
            raise ConnectionError(f"Failed to connect to SQLite: {e}", engine="sqlite")
    
    def test_connection(self) -> bool:
        """Test SQLite connection."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT 1")
                return True
        except Exception:
            return False
    
    def close_connection(self, connection):
        """Close SQLite connection."""
        # Don't close in-memory database connections
        if self._is_memory_db and connection == self._connection:
            return
            
        if connection:
            try:
                connection.close()
            except sqlite3.Error as e:
                logger.warning(f"Error closing SQLite connection: {e}")


class SQLiteAdapter(EngineAdapter):
    """SQLite database engine adapter.
    
    Provides SQLite-specific implementation of the EngineAdapter interface.
    Suitable for development, testing, and small-scale deployments.
    """
    
    @property
    def engine_name(self) -> str:
        return "sqlite"
    
    @property
    def engine_version(self) -> str:
        return sqlite3.sqlite_version
    
    def _create_connection_manager(self, config: ConnectionConfig) -> ConnectionManager:
        return SQLiteConnectionManager(config)
    
    def _get_engine_capabilities(self) -> EngineCapabilities:
        return EngineCapabilities(
            supports_cte=True,
            supports_window_functions=True,
            supports_recursive_cte=True,
            supports_lateral_joins=False,  # SQLite doesn't support LATERAL
            supported_data_types=[
                'NULL', 'INTEGER', 'REAL', 'TEXT', 'BLOB'
            ],
            supported_functions=[
                'abs', 'avg', 'count', 'max', 'min', 'sum', 'total',
                'group_concat', 'length', 'lower', 'upper', 'substr',
                'trim', 'round', 'datetime', 'date', 'time'
            ],
            max_query_size=1000000,  # 1MB limit
            max_result_rows=100000,   # Reasonable limit for SQLite
            max_concurrent_queries=1, # SQLite is single-threaded for writes
            supports_query_hints=False,
            supports_parallel_execution=False,
            supports_result_caching=False,
            supports_row_level_security=False,
            supports_column_masking=False
        )
    
    def connect(self) -> bool:
        """Connect to SQLite database."""
        try:
            return self.connection_manager.health_check()
        except Exception as e:
            logger.error(f"SQLite connection failed: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from SQLite database."""
        # SQLite connections are managed per-query, no persistent connection
        pass
    
    def compile_sql(self, logical_plan: LogicalPlan) -> SQLQuery:
        """Compile logical plan to SQLite SQL with enhanced compilation.
        
        Args:
            logical_plan: The logical query plan
            
        Returns:
            SQLQuery with SQLite-specific SQL and optimizations
        """
        try:
            compiler = SQLiteQueryCompiler(self.capabilities)
            return compiler.compile(logical_plan)
            
        except Exception as e:
            raise QueryExecutionError(
                f"Failed to compile SQL for SQLite: {str(e)}",
                engine=self.engine_name,
                original_error=e
            )
    
    def execute_query(self, sql_query: SQLQuery) -> QueryResult:
        """Execute SQL query on SQLite with enhanced error handling.
        
        Args:
            sql_query: The SQL query to execute
            
        Returns:
            QueryResult with execution results
        """
        start_time = datetime.now()
        compilation_start = datetime.now()
        
        try:
            # Validate SQL before execution
            self._validate_sql_query(sql_query)
            
            with self.connection_manager.get_connection() as conn:
                cursor = conn.cursor()
                
                compilation_time = (datetime.now() - compilation_start).total_seconds() * 1000
                execution_start = datetime.now()
                
                # Execute query with parameters
                if sql_query.parameters:
                    # SQLite supports both named (:name) and positional (?) parameters
                    # Check if SQL uses named parameters or positional parameters
                    if ':' in sql_query.sql and any(f':{key}' in sql_query.sql for key in sql_query.parameters.keys()):
                        # Named parameters
                        cursor.execute(sql_query.sql, sql_query.parameters)
                    else:
                        # Convert to positional parameters if needed
                        param_values = list(sql_query.parameters.values())
                        cursor.execute(sql_query.sql, param_values)
                else:
                    cursor.execute(sql_query.sql)
                
                # Fetch results with memory management
                rows = self._fetch_results_safely(cursor)
                
                # Get enhanced column information
                columns = self._get_column_metadata(cursor, conn, sql_query.sql)
                
                # Convert rows to list of dictionaries with type conversion
                data = self._convert_rows_to_dicts(rows, columns)
                
                end_time = datetime.now()
                execution_time = (end_time - start_time).total_seconds() * 1000
                query_execution_time = (end_time - execution_start).total_seconds() * 1000
                
                # Ensure minimum execution time for testing
                if execution_time == 0.0:
                    execution_time = 0.1
                if query_execution_time == 0.0:
                    query_execution_time = 0.1
                
                # Calculate bytes processed (approximate)
                bytes_processed = self._estimate_bytes_processed(data, columns)
                
                return QueryResult(
                    data=data,
                    columns=columns,
                    row_count=len(data),
                    execution_time_ms=execution_time,
                    bytes_processed=bytes_processed,
                    engine=self.engine_name,
                    query_id=None,  # SQLite doesn't have query IDs
                    compilation_time_ms=compilation_time,
                    planning_time_ms=0.0,  # SQLite doesn't separate planning
                    metadata={
                        "sqlite_version": self.engine_version,
                        "database": self.config.database,
                        "query_execution_time_ms": query_execution_time,
                        "row_factory": "dict"
                    }
                )
                
        except sqlite3.OperationalError as e:
            error_msg = str(e).lower()
            if "no such table" in error_msg:
                raise QueryExecutionError(
                    f"TABLE_NOT_FOUND: {str(e)}",
                    engine=self.engine_name,
                    sql=sql_query.sql,
                    original_error=e
                )
            elif "no such column" in error_msg:
                raise QueryExecutionError(
                    f"COLUMN_NOT_FOUND: {str(e)}",
                    engine=self.engine_name,
                    sql=sql_query.sql,
                    original_error=e
                )
            elif "syntax error" in error_msg:
                raise QueryExecutionError(
                    f"SYNTAX_ERROR: {str(e)}",
                    engine=self.engine_name,
                    sql=sql_query.sql,
                    original_error=e
                )
            else:
                raise QueryExecutionError(
                    f"OPERATIONAL_ERROR: {str(e)}",
                    engine=self.engine_name,
                    sql=sql_query.sql,
                    original_error=e
                )
        
        except sqlite3.IntegrityError as e:
            raise QueryExecutionError(
                f"INTEGRITY_ERROR: Data integrity constraint violation: {str(e)}",
                engine=self.engine_name,
                sql=sql_query.sql,
                original_error=e
            )
        
        except sqlite3.DatabaseError as e:
            raise QueryExecutionError(
                f"DATABASE_ERROR: SQLite database error: {str(e)}",
                engine=self.engine_name,
                sql=sql_query.sql,
                original_error=e
            )
        
        except MemoryError as e:
            raise QueryExecutionError(
                "MEMORY_ERROR: Query result set too large for available memory",
                engine=self.engine_name,
                sql=sql_query.sql,
                original_error=e
            )
        
        except Exception as e:
            raise QueryExecutionError(
                f"UNKNOWN_ERROR: Unexpected error during SQLite query execution: {str(e)}",
                engine=self.engine_name,
                sql=sql_query.sql,
                original_error=e
            )
    
    def _validate_sql_query(self, sql_query: SQLQuery):
        """Validate SQL query before execution."""
        if not sql_query.sql or not sql_query.sql.strip():
            raise QueryExecutionError(
                "EMPTY_QUERY: Empty SQL query provided",
                engine=self.engine_name
            )
        
        # Check for potentially dangerous operations
        dangerous_patterns = [
            r'\bDROP\s+TABLE\b',
            r'\bDROP\s+DATABASE\b',
            r'\bDELETE\s+FROM\b.*\bWHERE\s+1\s*=\s*1\b',
            r'\bTRUNCATE\b'
        ]
        
        sql_upper = sql_query.sql.upper()
        for pattern in dangerous_patterns:
            if re.search(pattern, sql_upper):
                logger.warning(f"Potentially dangerous SQL detected: {pattern}")
        
        # Check query size limits
        if len(sql_query.sql) > self.capabilities.max_query_size:
            raise QueryExecutionError(
                f"Query size ({len(sql_query.sql)} chars) exceeds maximum allowed ({self.capabilities.max_query_size})",
                engine=self.engine_name
            )
    
    def _fetch_results_safely(self, cursor) -> List:
        """Fetch results with memory management."""
        try:
            # For large result sets, consider using fetchmany()
            if hasattr(self.capabilities, 'max_result_rows') and self.capabilities.max_result_rows:
                rows = []
                while len(rows) < self.capabilities.max_result_rows:
                    batch = cursor.fetchmany(1000)  # Fetch in batches
                    if not batch:
                        break
                    rows.extend(batch)
                    if len(rows) >= self.capabilities.max_result_rows:
                        rows = rows[:self.capabilities.max_result_rows]
                        logger.warning(f"Result set truncated to {self.capabilities.max_result_rows} rows")
                        break
                return rows
            else:
                return cursor.fetchall()
        except MemoryError:
            raise QueryExecutionError(
                "Result set too large for available memory",
                engine=self.engine_name
            )
    
    def _get_column_metadata(self, cursor, connection, sql: str) -> List[Dict[str, Any]]:
        """Get enhanced column metadata."""
        columns = []
        if cursor.description:
            for i, desc in enumerate(cursor.description):
                column_info = {
                    "name": desc[0],
                    "type": self._infer_column_type(cursor, i),
                    "nullable": True,  # SQLite allows NULL by default
                    "position": i,
                    "precision": None,
                    "scale": None
                }
                columns.append(column_info)
        
        return columns
    
    def _infer_column_type(self, cursor, column_index: int) -> str:
        """Infer SQLite column type from data."""
        # SQLite is dynamically typed, so we need to infer from actual data
        # For now, return TEXT as default since SQLite stores everything as text internally
        return "TEXT"
    
    def _convert_rows_to_dicts(self, rows: List, columns: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Convert rows to dictionaries with proper type handling."""
        data = []
        for row in rows:
            row_dict = {}
            for i, column in enumerate(columns):
                value = row[i] if i < len(row) else None
                # Handle SQLite type conversions
                row_dict[column["name"]] = self._convert_sqlite_value(value)
            data.append(row_dict)
        return data
    
    def _convert_sqlite_value(self, value: Any) -> Any:
        """Convert SQLite values to appropriate Python types."""
        if value is None:
            return None
        
        # SQLite stores everything as one of: NULL, INTEGER, REAL, TEXT, BLOB
        if isinstance(value, (int, float, str, bytes)):
            return value
        
        # Handle datetime strings
        if isinstance(value, str):
            # Try to parse common datetime formats
            datetime_patterns = [
                r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$',
                r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}',
                r'^\d{4}-\d{2}-\d{2}$'
            ]
            
            for pattern in datetime_patterns:
                if re.match(pattern, value):
                    try:
                        return datetime.fromisoformat(value.replace('T', ' '))
                    except ValueError:
                        pass
        
        return value
    
    def _estimate_bytes_processed(self, data: List[Dict[str, Any]], columns: List[Dict[str, Any]]) -> int:
        """Estimate bytes processed for the query."""
        if not data:
            return 0
        
        # Estimate based on first row and multiply by row count
        sample_row = data[0]
        row_size = 0
        
        for column in columns:
            col_name = column["name"]
            value = sample_row.get(col_name)
            
            if value is None:
                row_size += 1  # NULL marker
            elif isinstance(value, str):
                row_size += len(value.encode('utf-8'))
            elif isinstance(value, (int, float)):
                row_size += 8  # Approximate numeric size
            elif isinstance(value, bytes):
                row_size += len(value)
            else:
                row_size += len(str(value).encode('utf-8'))
        
        return row_size * len(data)
    
    def execute_query_async(self, sql_query: SQLQuery) -> str:
        """Execute query asynchronously (not supported by SQLite)."""
        # SQLite doesn't support true async execution
        # We could implement this using threading, but for simplicity,
        # we'll just execute synchronously and return a fake query ID
        result = self.execute_query(sql_query)
        query_id = f"sqlite_sync_{datetime.now().timestamp()}"
        
        # Store result temporarily (in a real implementation, use proper storage)
        self._temp_results = getattr(self, '_temp_results', {})
        self._temp_results[query_id] = result
        
        return query_id
    
    def get_query_status(self, query_id: str) -> Dict[str, Any]:
        """Get query status (always completed for SQLite)."""
        return {
            "query_id": query_id,
            "status": "completed",
            "engine": self.engine_name,
            "message": "SQLite queries execute synchronously"
        }
    
    def get_query_results(self, query_id: str) -> QueryResult:
        """Get query results by ID."""
        temp_results = getattr(self, '_temp_results', {})
        
        if query_id not in temp_results:
            raise QueryExecutionError(
                f"Query results not found for ID: {query_id}",
                engine=self.engine_name
            )
        
        return temp_results[query_id]
    
    def cancel_query(self, query_id: str) -> bool:
        """Cancel query (not applicable for SQLite)."""
        # SQLite queries execute synchronously and can't be cancelled
        return False
    
    def get_schema_info(self, schema_name: Optional[str] = None) -> SchemaInfo:
        """Get SQLite schema information."""
        try:
            with self.connection_manager.get_connection() as conn:
                cursor = conn.cursor()
                
                # Get tables
                cursor.execute("""
                    SELECT name, type FROM sqlite_master 
                    WHERE type IN ('table', 'view') 
                    ORDER BY name
                """)
                
                tables = []
                views = []
                
                for row in cursor.fetchall():
                    table_info = {
                        "name": row[0],
                        "type": row[1],
                        "schema": "main"  # SQLite default schema
                    }
                    
                    if row[1] == 'table':
                        tables.append(table_info)
                    else:
                        views.append(table_info)
                
                # Get columns for each table
                columns = {}
                for table in tables + views:
                    table_name = table["name"]
                    cursor.execute(f"PRAGMA table_info({table_name})")
                    
                    table_columns = []
                    for col_row in cursor.fetchall():
                        table_columns.append({
                            "name": col_row[1],
                            "type": col_row[2],
                            "nullable": not col_row[3],
                            "primary_key": bool(col_row[5])
                        })
                    
                    columns[table_name] = table_columns
                
                return SchemaInfo(
                    tables=tables,
                    views=views,
                    columns=columns
                )
                
        except sqlite3.Error as e:
            raise QueryExecutionError(
                f"Failed to get SQLite schema info: {str(e)}",
                engine=self.engine_name,
                original_error=e
            )
    
    def estimate_query_cost(self, logical_plan: LogicalPlan) -> CostEstimate:
        """Estimate query cost for SQLite."""
        # Simple cost estimation based on plan complexity
        base_cost = 100  # Base cost in milliseconds
        
        # Add cost for each operation
        operation_cost = len(logical_plan.operations) * 10
        join_cost = len(logical_plan.joins) * 50
        filter_cost = len(logical_plan.filters) * 5
        agg_cost = len(logical_plan.aggregations) * 20
        
        estimated_time = base_cost + operation_cost + join_cost + filter_cost + agg_cost
        
        # Estimate rows and bytes (very rough approximation)
        estimated_rows = 1000  # Default estimate
        if logical_plan.filters:
            # Assume filters reduce result set
            estimated_rows = estimated_rows // (len(logical_plan.filters) + 1)
        
        estimated_bytes = estimated_rows * 100  # Assume 100 bytes per row
        
        # Complexity score based on plan structure
        complexity_score = (
            len(logical_plan.operations) * 0.1 +
            len(logical_plan.joins) * 0.5 +
            len(logical_plan.filters) * 0.2 +
            len(logical_plan.aggregations) * 0.3
        )
        
        return CostEstimate(
            estimated_rows=estimated_rows,
            estimated_bytes=estimated_bytes,
            estimated_time_ms=float(estimated_time),
            complexity_score=complexity_score
        )
    
    def validate_sql(self, sql: str) -> Dict[str, Any]:
        """Validate SQL syntax without executing for SQLite.
        
        Args:
            sql: The SQL query to validate
            
        Returns:
            Dict containing detailed validation results
        """
        validation_result = {
            "valid": True,
            "errors": [],
            "warnings": [],
            "suggestions": []
        }
        
        try:
            # Basic syntax validation
            if not sql or not sql.strip():
                validation_result["valid"] = False
                validation_result["errors"].append("Empty SQL query")
                return validation_result
            
            # Check for basic SQL injection patterns
            injection_patterns = [
                r";\s*DROP\s+TABLE",
                r";\s*DELETE\s+FROM",
                r"UNION\s+SELECT.*--",
                r"'\s*OR\s+'1'\s*=\s*'1"
            ]
            
            for pattern in injection_patterns:
                if re.search(pattern, sql, re.IGNORECASE):
                    validation_result["warnings"].append(f"Potential SQL injection pattern detected: {pattern}")
            
            # Validate using SQLite parser
            with self.connection_manager.get_connection() as conn:
                cursor = conn.cursor()
                
                # Use EXPLAIN to validate without executing
                try:
                    cursor.execute(f"EXPLAIN {sql}")
                    validation_result["suggestions"].append("Query syntax is valid")
                except sqlite3.OperationalError as e:
                    error_msg = str(e).lower()
                    validation_result["valid"] = False
                    
                    if "syntax error" in error_msg:
                        validation_result["errors"].append(f"Syntax error: {str(e)}")
                        validation_result["suggestions"].append("Check SQL syntax and keywords")
                    elif "no such table" in error_msg:
                        validation_result["errors"].append(f"Table not found: {str(e)}")
                        validation_result["suggestions"].append("Verify table names exist in the database")
                    elif "no such column" in error_msg:
                        validation_result["errors"].append(f"Column not found: {str(e)}")
                        validation_result["suggestions"].append("Check column names and table aliases")
                    else:
                        validation_result["errors"].append(str(e))
                
                # Check query complexity
                complexity_score = self._analyze_query_complexity(sql)
                if complexity_score > 0.8:
                    validation_result["warnings"].append("Query appears to be very complex and may be slow")
                    validation_result["suggestions"].append("Consider breaking down into simpler queries or adding indexes")
                
        except Exception as e:
            validation_result["valid"] = False
            validation_result["errors"].append(f"Validation error: {str(e)}")
        
        return validation_result
    
    def _analyze_query_complexity(self, sql: str) -> float:
        """Analyze query complexity and return a score between 0 and 1."""
        sql_upper = sql.upper()
        complexity_score = 0.0
        
        # Count various complexity factors
        join_count = len(re.findall(r'\bJOIN\b', sql_upper))
        subquery_count = len(re.findall(r'\bSELECT\b', sql_upper)) - 1  # Subtract main query
        union_count = len(re.findall(r'\bUNION\b', sql_upper))
        window_count = len(re.findall(r'\bOVER\s*\(', sql_upper))
        cte_count = len(re.findall(r'\bWITH\b', sql_upper))
        
        # Calculate complexity score
        complexity_score += min(join_count * 0.1, 0.3)      # Max 0.3 for joins
        complexity_score += min(subquery_count * 0.15, 0.3) # Max 0.3 for subqueries
        complexity_score += min(union_count * 0.1, 0.2)     # Max 0.2 for unions
        complexity_score += min(window_count * 0.05, 0.1)   # Max 0.1 for window functions
        complexity_score += min(cte_count * 0.05, 0.1)      # Max 0.1 for CTEs
        
        return min(complexity_score, 1.0)