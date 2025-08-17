"""
Authentication and authorization services.
"""
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db.models import Q
from django.utils import timezone
from datetime import timedelta
import logging
import json
from typing import Dict, List, Optional, Any

from .models import Role, UserRole, DataAccessPolicy, SecurityContext

User = get_user_model()
logger = logging.getLogger(__name__)


class AuthorizationService:
    """Service for handling authorization logic."""
    
    @staticmethod
    def get_user_roles(user: User, scope_type: str = None, scope_id: str = None) -> List[Role]:
        """Get active roles for a user, optionally filtered by scope."""
        query = Q(user=user, expires_at__isnull=True) | Q(user=user, expires_at__gt=timezone.now())
        
        if scope_type and scope_id:
            content_type = ContentType.objects.get(model=scope_type)
            query &= Q(scope_type=content_type, scope_id=scope_id)
        
        user_roles = UserRole.objects.filter(query).select_related('role')
        return [ur.role for ur in user_roles]
    
    @staticmethod
    def has_permission(user: User, permission: str, resource_type: str = None, resource_id: str = None) -> bool:
        """Check if user has a specific permission."""
        if user.is_superuser:
            return True
        
        # Check direct user permissions
        if user.has_perm(permission):
            return True
        
        # Check role-based permissions
        roles = AuthorizationService.get_user_roles(user, resource_type, resource_id)
        for role in roles:
            if role.permissions.filter(codename=permission.split('.')[-1]).exists():
                return True
        
        return False
    
    @staticmethod
    def assign_role(user: User, role: Role, granted_by: User, scope_type: str = None, 
                   scope_id: str = None, expires_at: timezone.datetime = None) -> UserRole:
        """Assign a role to a user."""
        content_type = None
        if scope_type:
            content_type = ContentType.objects.get(model=scope_type)
        
        user_role, created = UserRole.objects.get_or_create(
            user=user,
            role=role,
            scope_type=content_type,
            scope_id=scope_id,
            defaults={
                'granted_by': granted_by,
                'expires_at': expires_at
            }
        )
        
        if created:
            logger.info(f"Role {role.name} assigned to user {user.username} by {granted_by.username}")
        
        return user_role
    
    @staticmethod
    def revoke_role(user: User, role: Role, scope_type: str = None, scope_id: str = None) -> bool:
        """Revoke a role from a user."""
        content_type = None
        if scope_type:
            content_type = ContentType.objects.get(model=scope_type)
        
        deleted_count, _ = UserRole.objects.filter(
            user=user,
            role=role,
            scope_type=content_type,
            scope_id=scope_id
        ).delete()
        
        if deleted_count > 0:
            logger.info(f"Role {role.name} revoked from user {user.username}")
            return True
        
        return False


class SecurityPolicyService:
    """Service for managing data access policies."""
    
    @staticmethod
    def get_applicable_policies(user: User, resource_type: str, resource_identifier: str) -> List[DataAccessPolicy]:
        """Get all policies applicable to a user for a specific resource."""
        user_roles = AuthorizationService.get_user_roles(user)
        role_ids = [role.id for role in user_roles]
        
        policies = DataAccessPolicy.objects.filter(
            is_active=True,
            resource_type=resource_type,
            resource_identifier__icontains=resource_identifier
        ).filter(
            Q(roles__id__in=role_ids) | Q(roles__isnull=True)
        ).distinct()
        
        return list(policies)
    
    @staticmethod
    def apply_row_level_security(user: User, base_sql: str, table_name: str) -> str:
        """Apply row-level security filters to a SQL query."""
        policies = SecurityPolicyService.get_applicable_policies(
            user, 'table', table_name
        )
        
        row_filters = []
        for policy in policies:
            if policy.policy_type == 'row_level':
                filter_sql = SecurityPolicyService._build_filter_sql(user, policy)
                if filter_sql:
                    row_filters.append(filter_sql)
        
        if row_filters:
            # Add WHERE clause or extend existing one
            if 'WHERE' in base_sql.upper():
                return f"{base_sql} AND ({' AND '.join(row_filters)})"
            else:
                return f"{base_sql} WHERE {' AND '.join(row_filters)}"
        
        return base_sql
    
    @staticmethod
    def get_column_restrictions(user: User, table_name: str) -> Dict[str, str]:
        """Get column-level restrictions for a user and table."""
        policies = SecurityPolicyService.get_applicable_policies(
            user, 'column', table_name
        )
        
        restrictions = {}
        for policy in policies:
            if policy.policy_type == 'column_level':
                # Parse column restrictions from filter_expression
                try:
                    column_config = json.loads(policy.filter_expression)
                    restrictions.update(column_config)
                except json.JSONDecodeError:
                    logger.warning(f"Invalid column policy configuration: {policy.id}")
        
        return restrictions
    
    @staticmethod
    def _build_filter_sql(user: User, policy: DataAccessPolicy) -> Optional[str]:
        """Build SQL filter expression from policy configuration."""
        if policy.filter_type == 'user_attribute':
            return SecurityPolicyService._build_user_attribute_filter(user, policy)
        elif policy.filter_type == 'role_based':
            return SecurityPolicyService._build_role_based_filter(user, policy)
        elif policy.filter_type == 'department':
            return SecurityPolicyService._build_department_filter(user, policy)
        elif policy.filter_type == 'custom_sql':
            return policy.filter_expression
        
        return None
    
    @staticmethod
    def _build_user_attribute_filter(user: User, policy: DataAccessPolicy) -> Optional[str]:
        """Build filter based on user attributes."""
        mapping = policy.user_attribute_mapping
        filter_parts = []
        
        for column, user_attr in mapping.items():
            if hasattr(user, user_attr):
                value = getattr(user, user_attr)
                if value:
                    filter_parts.append(f"{column} = '{value}'")
        
        return ' AND '.join(filter_parts) if filter_parts else None
    
    @staticmethod
    def _build_role_based_filter(user: User, policy: DataAccessPolicy) -> Optional[str]:
        """Build filter based on user roles."""
        user_roles = AuthorizationService.get_user_roles(user)
        role_names = [role.name for role in user_roles]
        
        # Parse role-based filter configuration
        try:
            config = json.loads(policy.filter_expression)
            allowed_roles = config.get('allowed_roles', [])
            column = config.get('role_column', 'user_role')
            
            if any(role in allowed_roles for role in role_names):
                quoted_roles = [f"'{role}'" for role in role_names]
                return f"{column} IN ({','.join(quoted_roles)})"
        except json.JSONDecodeError:
            logger.warning(f"Invalid role-based policy configuration: {policy.id}")
        
        return None
    
    @staticmethod
    def _build_department_filter(user: User, policy: DataAccessPolicy) -> Optional[str]:
        """Build filter based on user department."""
        if user.department:
            try:
                config = json.loads(policy.filter_expression)
                column = config.get('department_column', 'department')
                return f"{column} = '{user.department}'"
            except json.JSONDecodeError:
                logger.warning(f"Invalid department policy configuration: {policy.id}")
        
        return None


class SecurityContextService:
    """Service for managing security contexts."""
    
    @staticmethod
    def create_security_context(user: User, session_id: str, request_meta: Dict) -> SecurityContext:
        """Create a security context for a user session."""
        # Compute effective roles
        roles = AuthorizationService.get_user_roles(user)
        effective_roles = [
            {
                'id': str(role.id),
                'name': role.name,
                'type': role.role_type
            }
            for role in roles
        ]
        
        # Compute security filters
        row_filters = {}
        column_restrictions = {}
        table_permissions = {}
        
        # This would be expanded based on actual catalog metadata
        # For now, we'll create a basic structure
        
        context = SecurityContext.objects.create(
            user=user,
            session_id=session_id,
            effective_roles=effective_roles,
            row_filters=row_filters,
            column_restrictions=column_restrictions,
            table_permissions=table_permissions,
            ip_address=request_meta.get('REMOTE_ADDR'),
            user_agent=request_meta.get('HTTP_USER_AGENT', ''),
            expires_at=timezone.now() + timedelta(hours=8)  # 8-hour session
        )
        
        logger.info(f"Security context created for user {user.username}")
        return context
    
    @staticmethod
    def get_active_context(user: User, session_id: str) -> Optional[SecurityContext]:
        """Get active security context for a user session."""
        try:
            return SecurityContext.objects.get(
                user=user,
                session_id=session_id,
                expires_at__gt=timezone.now()
            )
        except SecurityContext.DoesNotExist:
            return None
    
    @staticmethod
    def refresh_context(context: SecurityContext) -> SecurityContext:
        """Refresh security context with updated permissions."""
        # Recompute effective roles and permissions
        roles = AuthorizationService.get_user_roles(context.user)
        context.effective_roles = [
            {
                'id': str(role.id),
                'name': role.name,
                'type': role.role_type
            }
            for role in roles
        ]
        
        # Extend expiration
        context.expires_at = timezone.now() + timedelta(hours=8)
        context.save()
        
        return context


class OAuthService:
    """Service for OAuth/OIDC integration."""
    
    @staticmethod
    def create_or_update_user_from_oauth(provider_name: str, user_info: Dict) -> User:
        """Create or update user from OAuth provider information."""
        from .models import OAuthProvider
        
        try:
            provider = OAuthProvider.objects.get(name=provider_name, is_active=True)
        except OAuthProvider.DoesNotExist:
            raise ValueError(f"OAuth provider {provider_name} not found or inactive")
        
        # Map user attributes
        mapping = provider.user_attribute_mapping
        external_id = user_info.get(mapping.get('id', 'sub'))
        email = user_info.get(mapping.get('email', 'email'))
        username = user_info.get(mapping.get('username', 'preferred_username'), email)
        
        # Create or update user
        user, created = User.objects.get_or_create(
            external_id=external_id,
            defaults={
                'username': username,
                'email': email,
                'first_name': user_info.get(mapping.get('first_name', 'given_name'), ''),
                'last_name': user_info.get(mapping.get('last_name', 'family_name'), ''),
                'provider': provider_name,
                'is_active': True
            }
        )
        
        if not created:
            # Update existing user
            user.email = email
            user.first_name = user_info.get(mapping.get('first_name', 'given_name'), '')
            user.last_name = user_info.get(mapping.get('last_name', 'family_name'), '')
            user.save()
        
        # Assign default roles
        if created:
            for role in provider.default_roles.all():
                AuthorizationService.assign_role(user, role, user)
        
        logger.info(f"User {username} {'created' if created else 'updated'} from OAuth provider {provider_name}")
        return user