"""
Authentication and authorization models for the semantic platform.
"""
from django.contrib.auth.models import AbstractUser, Group, Permission
from django.db import models
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
import uuid


class User(AbstractUser):
    """Extended user model with additional fields for the semantic platform."""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    department = models.CharField(max_length=100, blank=True)
    job_title = models.CharField(max_length=100, blank=True)
    manager = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # OAuth/OIDC fields
    external_id = models.CharField(max_length=255, blank=True, unique=True, null=True)
    provider = models.CharField(max_length=50, blank=True)
    
    class Meta:
        db_table = 'auth_user_extended'


class Role(models.Model):
    """Custom roles for fine-grained access control."""
    
    ROLE_TYPES = [
        ('admin', 'Administrator'),
        ('data_engineer', 'Data Engineer'),
        ('analyst', 'Business Analyst'),
        ('viewer', 'Data Viewer'),
        ('developer', 'Developer'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    role_type = models.CharField(max_length=20, choices=ROLE_TYPES)
    permissions = models.ManyToManyField(Permission, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return self.name
    
    class Meta:
        db_table = 'auth_role'


class UserRole(models.Model):
    """Association between users and roles with optional scope."""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='user_roles')
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    
    # Optional scope for role (e.g., specific catalog, dataset, etc.)
    scope_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    scope_id = models.CharField(max_length=255, null=True, blank=True)
    scope_object = GenericForeignKey('scope_type', 'scope_id')
    
    granted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='granted_roles')
    granted_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'auth_user_role'
        unique_together = ['user', 'role', 'scope_type', 'scope_id']


class DataAccessPolicy(models.Model):
    """Defines row-level and column-level security policies."""
    
    POLICY_TYPES = [
        ('row_level', 'Row Level Security'),
        ('column_level', 'Column Level Security'),
        ('table_level', 'Table Level Security'),
    ]
    
    FILTER_TYPES = [
        ('user_attribute', 'User Attribute Filter'),
        ('role_based', 'Role Based Filter'),
        ('custom_sql', 'Custom SQL Filter'),
        ('department', 'Department Filter'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    policy_type = models.CharField(max_length=20, choices=POLICY_TYPES)
    filter_type = models.CharField(max_length=20, choices=FILTER_TYPES)
    
    # Target resource (table, column, etc.)
    resource_type = models.CharField(max_length=100)  # e.g., 'table', 'column', 'metric'
    resource_identifier = models.CharField(max_length=500)  # e.g., 'schema.table', 'table.column'
    
    # Filter configuration
    filter_expression = models.TextField()  # SQL expression or JSON config
    user_attribute_mapping = models.JSONField(default=dict, blank=True)
    
    # Roles this policy applies to
    roles = models.ManyToManyField(Role, blank=True)
    
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.name} ({self.policy_type})"
    
    class Meta:
        db_table = 'auth_data_access_policy'
        verbose_name_plural = 'Data Access Policies'


class SecurityContext(models.Model):
    """Runtime security context for query execution."""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    session_id = models.CharField(max_length=255)
    
    # Computed security attributes
    effective_roles = models.JSONField(default=list)
    row_filters = models.JSONField(default=dict)
    column_restrictions = models.JSONField(default=dict)
    table_permissions = models.JSONField(default=dict)
    
    # Context metadata
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    
    class Meta:
        db_table = 'auth_security_context'


class OAuthProvider(models.Model):
    """OAuth/OIDC provider configuration."""
    
    PROVIDER_TYPES = [
        ('oauth2', 'OAuth 2.0'),
        ('oidc', 'OpenID Connect'),
        ('saml', 'SAML 2.0'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    provider_type = models.CharField(max_length=10, choices=PROVIDER_TYPES)
    
    # OAuth/OIDC Configuration
    client_id = models.CharField(max_length=255)
    client_secret = models.CharField(max_length=500)
    authorization_url = models.URLField()
    token_url = models.URLField()
    userinfo_url = models.URLField(blank=True)
    jwks_url = models.URLField(blank=True)
    
    # Attribute mapping
    user_attribute_mapping = models.JSONField(default=dict)
    role_attribute_mapping = models.JSONField(default=dict)
    
    # Default role assignment
    default_roles = models.ManyToManyField(Role, blank=True)
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return self.name
    
    class Meta:
        db_table = 'auth_oauth_provider'