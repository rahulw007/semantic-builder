export interface MetricDefinition {
  id?: string;
  name: string;
  description: string;
  formula: string;
  dimensions: string[];
  dataType: DataType;
  owner: string;
  tags: string[];
  createdAt?: Date;
  updatedAt?: Date;
}

export interface DimensionDefinition {
  id?: string;
  name: string;
  description: string;
  dataType: DataType;
  sourceColumn: ColumnReference;
  hierarchyLevel: number;
  createdAt?: Date;
  updatedAt?: Date;
}

export interface SourceTable {
  id?: string;
  name: string;
  schema: string;
  database: string;
  columns: ColumnDefinition[];
  relationships: Relationship[];
  createdAt?: Date;
  updatedAt?: Date;
}

export interface ColumnDefinition {
  name: string;
  dataType: DataType;
  nullable: boolean;
  description?: string;
  isPrimaryKey?: boolean;
  isForeignKey?: boolean;
}

export interface ColumnReference {
  table: string;
  column: string;
  schema?: string;
  database?: string;
}

export interface Relationship {
  id?: string;
  type: RelationshipType;
  sourceTable: string;
  targetTable: string;
  joinKeys: JoinKey[];
}

export interface JoinKey {
  sourceColumn: string;
  targetColumn: string;
}

export enum DataType {
  STRING = 'string',
  INTEGER = 'integer',
  FLOAT = 'float',
  BOOLEAN = 'boolean',
  DATE = 'date',
  DATETIME = 'datetime',
  TIMESTAMP = 'timestamp'
}

export enum RelationshipType {
  ONE_TO_ONE = 'one_to_one',
  ONE_TO_MANY = 'one_to_many',
  MANY_TO_MANY = 'many_to_many'
}