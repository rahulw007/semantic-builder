"""
Serializers for authentication and authorization.
"""
from rest_framework import serializers
from django.contrib.auth import authenticate
from django.contrib.auth.models import Permission
from .models import User, Role, UserRole, DataAccessPolicy, SecurityContext, OAuthProvider


class UserSerializer(serializers.ModelSerializer):
    """Serializer for user information."""
    
    roles = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name',
            'department', 'job_title', 'is_active', 'date_joined',
            'roles', 'permissions'
        ]
        read_only_fields = ['id', 'date_joined', 'roles', 'permissions']
    
    def get_roles(self, obj):
        """Get user's active roles."""
        user_roles = UserRole.objects.filter(
            user=obj,
            expires_at__isnull=True
        ).select_related('role')
        return [
            {
                'id': ur.role.id,
                'name': ur.role.name,
                'role_type': ur.role.role_type,
                'scope': {
                    'type': ur.scope_type.model if ur.scope_type else None,
                    'id': ur.scope_id
                } if ur.scope_type else None
            }
            for ur in user_roles
        ]
    
    def get_permissions(self, obj):
        """Get user's effective permissions."""
        permissions = set()
        
        # Get permissions from roles
        user_roles = UserRole.objects.filter(
            user=obj,
            expires_at__isnull=True
        ).select_related('role').prefetch_related('role__permissions')
        
        for user_role in user_roles:
            for perm in user_role.role.permissions.all():
                permissions.add(f"{perm.content_type.app_label}.{perm.codename}")
        
        # Get direct user permissions
        for perm in obj.user_permissions.all():
            permissions.add(f"{perm.content_type.app_label}.{perm.codename}")
        
        return list(permissions)


class RoleSerializer(serializers.ModelSerializer):
    """Serializer for role management."""
    
    permissions = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Permission.objects.all(),
        required=False
    )
    permission_names = serializers.SerializerMethodField()
    
    class Meta:
        model = Role
        fields = [
            'id', 'name', 'description', 'role_type',
            'permissions', 'permission_names', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'permission_names']
    
    def get_permission_names(self, obj):
        """Get human-readable permission names."""
        return [
            f"{perm.content_type.app_label}.{perm.codename}"
            for perm in obj.permissions.all()
        ]


class UserRoleSerializer(serializers.ModelSerializer):
    """Serializer for user-role assignments."""
    
    user_details = UserSerializer(source='user', read_only=True)
    role_details = RoleSerializer(source='role', read_only=True)
    granted_by_name = serializers.CharField(source='granted_by.username', read_only=True)
    
    class Meta:
        model = UserRole
        fields = [
            'id', 'user', 'role', 'scope_type', 'scope_id',
            'granted_by', 'granted_at', 'expires_at',
            'user_details', 'role_details', 'granted_by_name'
        ]
        read_only_fields = ['id', 'granted_at']


class DataAccessPolicySerializer(serializers.ModelSerializer):
    """Serializer for data access policies."""
    
    roles_details = RoleSerializer(source='roles', many=True, read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    
    class Meta:
        model = DataAccessPolicy
        fields = [
            'id', 'name', 'description', 'policy_type', 'filter_type',
            'resource_type', 'resource_identifier', 'filter_expression',
            'user_attribute_mapping', 'roles', 'is_active',
            'created_by', 'created_at', 'updated_at',
            'roles_details', 'created_by_name'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'created_by']


class SecurityContextSerializer(serializers.ModelSerializer):
    """Serializer for security context."""
    
    user_details = UserSerializer(source='user', read_only=True)
    
    class Meta:
        model = SecurityContext
        fields = [
            'id', 'user', 'session_id', 'effective_roles',
            'row_filters', 'column_restrictions', 'table_permissions',
            'ip_address', 'user_agent', 'created_at', 'expires_at',
            'user_details'
        ]
        read_only_fields = ['id', 'created_at']


class LoginSerializer(serializers.Serializer):
    """Serializer for user login."""
    
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)
    
    def validate(self, attrs):
        username = attrs.get('username')
        password = attrs.get('password')
        
        if username and password:
            user = authenticate(
                request=self.context.get('request'),
                username=username,
                password=password
            )
            
            if not user:
                raise serializers.ValidationError('Invalid credentials')
            
            if not user.is_active:
                raise serializers.ValidationError('User account is disabled')
            
            attrs['user'] = user
            return attrs
        
        raise serializers.ValidationError('Must include username and password')


class PasswordChangeSerializer(serializers.Serializer):
    """Serializer for password change."""
    
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)
    
    def validate(self, attrs):
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError("New passwords don't match")
        return attrs
    
    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError('Current password is incorrect')
        return value


class OAuthProviderSerializer(serializers.ModelSerializer):
    """Serializer for OAuth provider configuration."""
    
    default_roles_details = RoleSerializer(source='default_roles', many=True, read_only=True)
    
    class Meta:
        model = OAuthProvider
        fields = [
            'id', 'name', 'provider_type', 'client_id',
            'authorization_url', 'token_url', 'userinfo_url', 'jwks_url',
            'user_attribute_mapping', 'role_attribute_mapping',
            'default_roles', 'is_active', 'created_at', 'updated_at',
            'default_roles_details'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
        extra_kwargs = {
            'client_secret': {'write_only': True}
        }