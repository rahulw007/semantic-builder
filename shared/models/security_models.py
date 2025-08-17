"""
Core data models for security and governance.
These models define the structure for authentication, authorization, and audit logging.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum


class ResourceType(Enum):
    METRIC = "metric"
    DIMENSION = "dimension"
    SOURCE_TABLE = "source_table"
    QUERY = "query"
    DASHBOARD = "dashboard"


class ActionType(Enum):
    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    EXECUTE = "execute"
    EXPORT = "export"


class SecurityFilterType(Enum):
    ROW_LEVEL = "row_level"
    COLUMN_LEVEL = "column_level"
    VALUE_MASKING = "value_masking"


@dataclass
class AccessCondition:
    field: str
    operator: str
    value: Any


@dataclass
class Permission:
    id: str
    name: str
    resource: str
    action: str
    conditions: List[AccessCondition] = field(default_factory=list)


@dataclass
class Role:
    id: str
    name: str
    description: str
    permissions: List[Permission] = field(default_factory=list)


@dataclass
class User:
    id: str
    username: str
    email: str
    first_name: str
    last_name: str
    roles: List[Role]
    permissions: List[Permission]
    is_active: bool
    last_login: Optional[datetime] = None
    created_at: Optional[datetime] = None


@dataclass
class AccessPolicy:
    resource_type: ResourceType
    resource_id: str
    permissions: List[Permission]
    conditions: List[AccessCondition]


@dataclass
class AuditLog:
    id: str
    timestamp: datetime
    user_id: str
    action: ActionType
    resource: str
    details: Dict[str, Any]
    ip_address: str
    user_agent: Optional[str] = None


@dataclass
class SecurityFilter:
    type: SecurityFilterType
    column: str
    condition: str
    value: Any


@dataclass
class SecurityContext:
    """Security context for query execution."""
    user: User
    row_filters: List[SecurityFilter] = field(default_factory=list)
    column_filters: List[str] = field(default_factory=list)
    value_masks: Dict[str, str] = field(default_factory=dict)


@dataclass
class ApprovalWorkflow:
    """Workflow for approving model changes."""
    id: str
    resource_type: ResourceType
    resource_id: str
    change_description: str
    requested_by: str
    approvers: List[str]
    status: str  # 'pending', 'approved', 'rejected'
    created_at: datetime
    approved_at: Optional[datetime] = None
    approved_by: Optional[str] = None


@dataclass
class DataLineage:
    """Data lineage tracking for governance."""
    metric_id: str
    source_tables: List[str]
    transformations: List[str]
    dependencies: List[str]
    last_updated: datetime