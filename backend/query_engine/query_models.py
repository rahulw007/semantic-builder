"""
Local copy of query models for the adapter framework.
This ensures the adapter framework works independently.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum


class QueryType(Enum):
    NATURAL_LANGUAGE = "natural_language"
    STRUCTURED = "structured"
    API = "api"


class OperationType(Enum):
    SELECT = "select"
    FILTER = "filter"
    AGGREGATE = "aggregate"
    JOIN = "join"
    SORT = "sort"
    WINDOW = "window"
    GROUP_BY = "group_by"
    HAVING = "having"
    ORDER_BY = "order_by"
    LIMIT = "limit"
    DISTINCT = "distinct"


class FilterOperator(Enum):
    EQUALS = "="
    NOT_EQUALS = "!="
    GREATER_THAN = ">"
    LESS_THAN = "<"
    GREATER_EQUAL = ">="
    LESS_EQUAL = "<="
    IN = "in"
    NOT_IN = "not_in"
    LIKE = "like"
    IS_NULL = "is_null"
    IS_NOT_NULL = "is_not_null"


class LogicalOperator(Enum):
    AND = "and"
    OR = "or"


class AggregationFunction(Enum):
    COUNT = "count"
    SUM = "sum"
    AVG = "avg"
    MIN = "min"
    MAX = "max"
    DISTINCT_COUNT = "distinct_count"


class JoinType(Enum):
    INNER = "inner"
    LEFT = "left"
    RIGHT = "right"
    FULL = "full"


@dataclass
class DataSource:
    name: str
    type: str
    connection: str
    schema: Optional[str] = None
    alias: Optional[str] = None


@dataclass
class Operation:
    type: OperationType
    parameters: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Filter:
    column: str
    operator: FilterOperator
    value: Any
    logical_operator: Optional[LogicalOperator] = None


@dataclass
class Aggregation:
    function: AggregationFunction
    column: str
    alias: Optional[str] = None


@dataclass
class JoinCondition:
    left_column: str
    right_column: str
    operator: str = "="


@dataclass
class Join:
    type: JoinType
    right_table: str
    conditions: List[JoinCondition]
    left_table: Optional[str] = None
    right_alias: Optional[str] = None


@dataclass
class LogicalPlan:
    operations: List[Operation] = field(default_factory=list)
    data_sources: List[DataSource] = field(default_factory=list)
    filters: List[Filter] = field(default_factory=list)
    aggregations: List[Aggregation] = field(default_factory=list)
    joins: List[Join] = field(default_factory=list)


@dataclass
class QueryRequest:
    type: QueryType
    content: str
    context: Dict[str, Any] = field(default_factory=dict)
    user_id: Optional[str] = None


@dataclass
class ColumnMetadata:
    name: str
    data_type: str
    nullable: bool


@dataclass
class ResultMetadata:
    columns: List[ColumnMetadata]
    row_count: int
    execution_time: float
    engine: str


@dataclass
class ExecutionStats:
    query_time: float
    planning_time: float
    execution_time: float
    rows_processed: int
    bytes_processed: int


@dataclass
class CacheInfo:
    cached: bool
    cache_key: Optional[str] = None
    cache_hit: Optional[bool] = None
    ttl: Optional[int] = None


@dataclass
class QueryResult:
    data: List[Dict[str, Any]]
    metadata: ResultMetadata
    execution_stats: ExecutionStats
    cache_info: CacheInfo


@dataclass
class SQLQuery:
    """Represents a compiled SQL query ready for execution."""
    sql: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    engine: str = ""
    estimated_cost: Optional[float] = None


@dataclass
class CostEstimate:
    """Query execution cost estimation."""
    estimated_rows: int
    estimated_bytes: int
    estimated_time_ms: float
    complexity_score: float