"""
Core data models for the semantic catalog.
These models define the structure for metrics, dimensions, and source tables.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum


class DataType(Enum):
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"
    TIMESTAMP = "timestamp"


class RelationshipType(Enum):
    ONE_TO_ONE = "one_to_one"
    ONE_TO_MANY = "one_to_many"
    MANY_TO_MANY = "many_to_many"


@dataclass
class ColumnReference:
    table: str
    column: str
    schema: Optional[str] = None
    database: Optional[str] = None


@dataclass
class ColumnDefinition:
    name: str
    data_type: DataType
    nullable: bool
    description: Optional[str] = None
    is_primary_key: bool = False
    is_foreign_key: bool = False


@dataclass
class JoinKey:
    source_column: str
    target_column: str


@dataclass
class Relationship:
    type: RelationshipType
    source_table: str
    target_table: str
    join_keys: List[JoinKey]
    id: Optional[str] = None


@dataclass
class MetricDefinition:
    name: str
    description: str
    formula: str
    dimensions: List[str]
    data_type: DataType
    owner: str
    tags: List[str] = field(default_factory=list)
    id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class DimensionDefinition:
    name: str
    description: str
    data_type: DataType
    source_column: ColumnReference
    hierarchy_level: int
    id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class SourceTable:
    name: str
    schema: str
    database: str
    columns: List[ColumnDefinition]
    relationships: List[Relationship] = field(default_factory=list)
    id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class CatalogSpec:
    """
    Root specification object that contains all catalog definitions.
    This represents the complete semantic layer specification.
    """
    version: str
    metrics: List[MetricDefinition] = field(default_factory=list)
    dimensions: List[DimensionDefinition] = field(default_factory=list)
    sources: List[SourceTable] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)