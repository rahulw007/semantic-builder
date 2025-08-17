export interface User {
  id: string;
  username: string;
  email: string;
  firstName: string;
  lastName: string;
  roles: Role[];
  permissions: Permission[];
  isActive: boolean;
  lastLogin?: Date;
  createdAt: Date;
}

export interface Role {
  id: string;
  name: string;
  description: string;
  permissions: Permission[];
}

export interface Permission {
  id: string;
  name: string;
  resource: string;
  action: string;
  conditions?: AccessCondition[];
}

export interface AccessCondition {
  field: string;
  operator: string;
  value: any;
}

export interface AccessPolicy {
  resourceType: ResourceType;
  resourceId: string;
  permissions: Permission[];
  conditions: AccessCondition[];
}

export interface AuditLog {
  id: string;
  timestamp: Date;
  userId: string;
  action: ActionType;
  resource: string;
  details: { [key: string]: any };
  ipAddress: string;
  userAgent?: string;
}

export interface SecurityFilter {
  type: SecurityFilterType;
  column: string;
  condition: string;
  value: any;
}

export enum ResourceType {
  METRIC = 'metric',
  DIMENSION = 'dimension',
  SOURCE_TABLE = 'source_table',
  QUERY = 'query',
  DASHBOARD = 'dashboard'
}

export enum ActionType {
  CREATE = 'create',
  READ = 'read',
  UPDATE = 'update',
  DELETE = 'delete',
  EXECUTE = 'execute',
  EXPORT = 'export'
}

export enum SecurityFilterType {
  ROW_LEVEL = 'row_level',
  COLUMN_LEVEL = 'column_level',
  VALUE_MASKING = 'value_masking'
}