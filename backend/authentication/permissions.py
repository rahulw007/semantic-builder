"""
Custom permissions for authentication and authorization.
"""
from rest_framework import permissions
from .services import AuthorizationService


class IsAdminOrReadOnly(permissions.BasePermission):
    """
    Custom permission to only allow admins to edit objects.
    Read permissions are allowed to any authenticated user.
    """
    
    def has_permission(self, request, view):
        # Read permissions for authenticated users
        if request.method in permissions.SAFE_METHODS:
            return request.user and request.user.is_authenticated
        
        # Write permissions only for admins
        return request.user and request.user.is_staff


class CanManageRoles(permissions.BasePermission):
    """Permission to manage user roles."""
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Superusers can always manage roles
        if request.user.is_superuser:
            return True
        
        # Check for specific role management permission
        return AuthorizationService.has_permission(
            request.user, 'authentication.manage_roles'
        )


class CanManagePolicies(permissions.BasePermission):
    """Permission to manage data access policies."""
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Superusers can always manage policies
        if request.user.is_superuser:
            return True
        
        # Check for specific policy management permission
        return AuthorizationService.has_permission(
            request.user, 'authentication.manage_policies'
        )


class CanViewAuditLogs(permissions.BasePermission):
    """Permission to view audit logs."""
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Superusers can always view audit logs
        if request.user.is_superuser:
            return True
        
        # Check for specific audit log permission
        return AuthorizationService.has_permission(
            request.user, 'authentication.view_audit_logs'
        )


class ResourcePermission(permissions.BasePermission):
    """
    Permission class for resource-specific access control.
    Checks permissions based on resource type and identifier.
    """
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Get resource information from view
        resource_type = getattr(view, 'resource_type', None)
        resource_id = getattr(view, 'resource_id', None)
        
        if not resource_type:
            return True  # No resource-specific check needed
        
        # Check resource-specific permission
        permission_name = f"{view.get_app_label()}.{request.method.lower()}_{resource_type}"
        
        return AuthorizationService.has_permission(
            request.user, permission_name, resource_type, resource_id
        )
    
    def has_object_permission(self, request, view, obj):
        """Check object-level permissions."""
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Superusers have all permissions
        if request.user.is_superuser:
            return True
        
        # Get object-specific permission
        app_label = obj._meta.app_label
        model_name = obj._meta.model_name
        permission_name = f"{app_label}.{request.method.lower()}_{model_name}"
        
        return AuthorizationService.has_permission(
            request.user, permission_name, model_name, str(obj.pk)
        )


class DataAccessPermission(permissions.BasePermission):
    """
    Permission class for data access control.
    Applies row-level and column-level security.
    """
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Get table/dataset information from view
        table_name = getattr(view, 'table_name', None)
        dataset_name = getattr(view, 'dataset_name', None)
        
        if not (table_name or dataset_name):
            return True  # No data-specific check needed
        
        # Check data access permission
        resource = table_name or dataset_name
        return AuthorizationService.has_permission(
            request.user, 'query_engine.access_data', 'table', resource
        )


class QueryExecutionPermission(permissions.BasePermission):
    """Permission for query execution based on user roles and data policies."""
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Check basic query execution permission
        return AuthorizationService.has_permission(
            request.user, 'query_engine.execute_query'
        )
    
    def can_access_table(self, user, table_name):
        """Check if user can access a specific table."""
        return AuthorizationService.has_permission(
            user, 'query_engine.access_data', 'table', table_name
        )
    
    def can_access_column(self, user, table_name, column_name):
        """Check if user can access a specific column."""
        return AuthorizationService.has_permission(
            user, 'query_engine.access_data', 'column', f"{table_name}.{column_name}"
        )