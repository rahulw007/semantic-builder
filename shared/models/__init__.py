"""
Shared data models for the AI Semantic Data Platform.

This package contains the core data models used across the frontend and backend
components of the platform. These models define the structure for:

- Catalog management (metrics, dimensions, source tables)
- Query processing (logical plans, requests, results)
- AI service integration (natural language processing, suggestions)
- Security and governance (users, permissions, audit logs)

All models are defined as dataclasses for easy serialization and type safety.
"""

from .catalog_models import (
    MetricDefinition,
    DimensionDefinition,
    SourceTable,
    ColumnDefinition,
    ColumnReference,
    Relationship,
    JoinKey,
    CatalogSpec,
    DataType,
    RelationshipType,
)

from .query_models import (
    QueryRequest,
    QueryResult,
    LogicalPlan,
    Operation,
    DataSource,
    Filter,
    Aggregation,
    Join,
    JoinCondition,
    ResultMetadata,
    ExecutionStats,
    CacheInfo,
    SQLQuery,
    CostEstimate,
    QueryType,
    OperationType,
    FilterOperator,
    LogicalOperator,
    AggregationFunction,
    JoinType,
)

from .ai_models import (
    AIQueryRequest,
    AIQueryResponse,
    QueryInterpretation,
    QueryIntent,
    RecognizedEntity,
    InterpretedFilter,
    CatalogContext,
    ConversationMessage,
    UserPreferences,
    JoinSuggestion,
    MetricSuggestion,
    CodeGenerationRequest,
    CodeGenerationResponse,
    IntentType,
    EntityType,
    MessageRole,
    MatchType,
)

from .security_models import (
    User,
    Role,
    Permission,
    AccessCondition,
    AccessPolicy,
    AuditLog,
    SecurityFilter,
    SecurityContext,
    ApprovalWorkflow,
    DataLineage,
    ResourceType,
    ActionType,
    SecurityFilterType,
)

__all__ = [
    # Catalog models
    "MetricDefinition",
    "DimensionDefinition", 
    "SourceTable",
    "ColumnDefinition",
    "ColumnReference",
    "Relationship",
    "JoinKey",
    "CatalogSpec",
    "DataType",
    "RelationshipType",
    
    # Query models
    "QueryRequest",
    "QueryResult",
    "LogicalPlan",
    "Operation",
    "DataSource",
    "Filter",
    "Aggregation",
    "Join",
    "JoinCondition",
    "ResultMetadata",
    "ExecutionStats",
    "CacheInfo",
    "SQLQuery",
    "CostEstimate",
    "QueryType",
    "OperationType",
    "FilterOperator",
    "LogicalOperator",
    "AggregationFunction",
    "JoinType",
    
    # AI models
    "AIQueryRequest",
    "AIQueryResponse",
    "QueryInterpretation",
    "QueryIntent",
    "RecognizedEntity",
    "InterpretedFilter",
    "CatalogContext",
    "ConversationMessage",
    "UserPreferences",
    "JoinSuggestion",
    "MetricSuggestion",
    "CodeGenerationRequest",
    "CodeGenerationResponse",
    "IntentType",
    "EntityType",
    "MessageRole",
    "MatchType",
    
    # Security models
    "User",
    "Role",
    "Permission",
    "AccessCondition",
    "AccessPolicy",
    "AuditLog",
    "SecurityFilter",
    "SecurityContext",
    "ApprovalWorkflow",
    "DataLineage",
    "ResourceType",
    "ActionType",
    "SecurityFilterType",
]