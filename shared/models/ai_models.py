"""
Core data models for AI service integration.
These models define the structure for natural language processing and AI assistance.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum


class IntentType(Enum):
    METRIC_QUERY = "metric_query"
    COMPARISON = "comparison"
    TREND_ANALYSIS = "trend_analysis"
    DRILL_DOWN = "drill_down"
    FILTER_DATA = "filter_data"
    AGGREGATE_DATA = "aggregate_data"


class EntityType(Enum):
    METRIC = "metric"
    DIMENSION = "dimension"
    DATE_RANGE = "date_range"
    FILTER_VALUE = "filter_value"
    AGGREGATION = "aggregation"


class MessageRole(Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class MatchType(Enum):
    EXACT = "exact"
    FUZZY = "fuzzy"
    SEMANTIC = "semantic"


@dataclass
class QueryIntent:
    type: IntentType
    confidence: float
    description: str


@dataclass
class RecognizedEntity:
    text: str
    type: EntityType
    catalog_reference: Optional[str]
    confidence: float


@dataclass
class InterpretedFilter:
    dimension: str
    operator: str
    value: Any
    confidence: float


@dataclass
class QueryInterpretation:
    intent: QueryIntent
    entities: List[RecognizedEntity]
    metrics: List[str]
    dimensions: List[str]
    filters: List[InterpretedFilter]


@dataclass
class UserPreferences:
    preferred_engine: Optional[str] = None
    default_date_range: Optional[str] = None
    favorite_metrics: List[str] = field(default_factory=list)


@dataclass
class ConversationMessage:
    role: MessageRole
    content: str
    timestamp: datetime
    query_result: Optional[Dict[str, Any]] = None


@dataclass
class CatalogContext:
    available_metrics: List[str]
    available_dimensions: List[str]
    recent_queries: List[str] = field(default_factory=list)
    user_preferences: Optional[UserPreferences] = None


@dataclass
class AIQueryRequest:
    query: str
    context: CatalogContext
    conversation_history: List[ConversationMessage] = field(default_factory=list)


@dataclass
class AIQueryResponse:
    interpretation: QueryInterpretation
    generated_sql: str
    confidence: float
    suggestions: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


@dataclass
class JoinCondition:
    source_column: str
    target_column: str
    match_type: MatchType


@dataclass
class SuggestedJoin:
    type: str
    conditions: List[JoinCondition]


@dataclass
class JoinSuggestion:
    source_table: str
    target_table: str
    suggested_join: SuggestedJoin
    confidence: float
    reasoning: str


@dataclass
class MetricSuggestion:
    name: str
    description: str
    formula: str
    data_type: str
    confidence: float
    reasoning: str


@dataclass
class CodeGenerationRequest:
    """Request for AI-powered code generation."""
    description: str
    context_type: str  # 'sql', 'dbt', 'yaml_spec'
    existing_code: Optional[str] = None
    constraints: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CodeGenerationResponse:
    """Response from AI code generation."""
    generated_code: str
    explanation: str
    confidence: float
    warnings: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)