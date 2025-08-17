export interface QueryRequest {
  type: QueryType;
  content: string;
  context?: { [key: string]: any };
  userId?: string;
}

export interface QueryResult {
  data: any[];
  metadata: ResultMetadata;
  executionStats: ExecutionStats;
  cacheInfo: CacheInfo;
}

export interface LogicalPlan {
  operations: Operation[];
  dataSources: DataSource[];
  filters: Filter[];
  aggregations: Aggregation[];
  joins: Join[];
}

export interface Operation {
  type: OperationType;
  parameters: { [key: string]: any };
}

export interface DataSource {
  name: string;
  type: string;
  connection: string;
  schema?: string;
}

export interface Filter {
  column: string;
  operator: FilterOperator;
  value: any;
  logicalOperator?: LogicalOperator;
}

export interface Aggregation {
  function: AggregationFunction;
  column: string;
  alias?: string;
}

export interface Join {
  type: JoinType;
  leftTable: string;
  rightTable: string;
  conditions: JoinCondition[];
}

export interface JoinCondition {
  leftColumn: string;
  rightColumn: string;
  operator: string;
}

export interface ResultMetadata {
  columns: ColumnMetadata[];
  rowCount: number;
  executionTime: number;
  engine: string;
}

export interface ColumnMetadata {
  name: string;
  dataType: string;
  nullable: boolean;
}

export interface ExecutionStats {
  queryTime: number;
  planningTime: number;
  executionTime: number;
  rowsProcessed: number;
  bytesProcessed: number;
}

export interface CacheInfo {
  cached: boolean;
  cacheKey?: string;
  cacheHit?: boolean;
  ttl?: number;
}

export enum QueryType {
  NATURAL_LANGUAGE = 'natural_language',
  STRUCTURED = 'structured',
  API = 'api'
}

export enum OperationType {
  SELECT = 'select',
  FILTER = 'filter',
  AGGREGATE = 'aggregate',
  JOIN = 'join',
  SORT = 'sort'
}

export enum FilterOperator {
  EQUALS = '=',
  NOT_EQUALS = '!=',
  GREATER_THAN = '>',
  LESS_THAN = '<',
  GREATER_EQUAL = '>=',
  LESS_EQUAL = '<=',
  IN = 'in',
  NOT_IN = 'not_in',
  LIKE = 'like',
  IS_NULL = 'is_null',
  IS_NOT_NULL = 'is_not_null'
}

export enum LogicalOperator {
  AND = 'and',
  OR = 'or'
}

export enum AggregationFunction {
  COUNT = 'count',
  SUM = 'sum',
  AVG = 'avg',
  MIN = 'min',
  MAX = 'max',
  DISTINCT_COUNT = 'distinct_count'
}

export enum JoinType {
  INNER = 'inner',
  LEFT = 'left',
  RIGHT = 'right',
  FULL = 'full'
}