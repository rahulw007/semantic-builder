"""
Admin configuration for authentication models.
"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth import get_user_model
from .models import Role, UserRole, DataAccessPolicy, SecurityContext, OAuthProvider
from .audit_models import AuditLog, ApprovalWorkflow, DataLineage, ComplianceReport, GovernancePolicy

User = get_user_model()


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Admin configuration for extended User model."""
    
    list_display = ('username', 'email', 'first_name', 'last_name', 'department', 'is_active', 'date_joined')
    list_filter = ('is_active', 'is_staff', 'is_superuser', 'department', 'provider')
    search_fields = ('username', 'email', 'first_name', 'last_name', 'department')
    
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Extended Information', {
            'fields': ('department', 'job_title', 'manager', 'external_id', 'provider')
        }),
    )
    
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('Extended Information', {
            'fields': ('department', 'job_title', 'manager')
        }),
    )


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    """Admin configuration for Role model."""
    
    list_display = ('name', 'role_type', 'created_at', 'updated_at')
    list_filter = ('role_type', 'created_at')
    search_fields = ('name', 'description')
    filter_horizontal = ('permissions',)
    
    fieldsets = (
        (None, {
            'fields': ('name', 'description', 'role_type')
        }),
        ('Permissions', {
            'fields': ('permissions',)
        }),
    )


class UserRoleInline(admin.TabularInline):
    """Inline admin for UserRole."""
    model = UserRole
    extra = 0
    readonly_fields = ('granted_at',)


@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    """Admin configuration for UserRole model."""
    
    list_display = ('user', 'role', 'scope_type', 'scope_id', 'granted_by', 'granted_at', 'expires_at')
    list_filter = ('role', 'scope_type', 'granted_at', 'expires_at')
    search_fields = ('user__username', 'role__name')
    readonly_fields = ('granted_at',)
    
    fieldsets = (
        (None, {
            'fields': ('user', 'role', 'granted_by')
        }),
        ('Scope', {
            'fields': ('scope_type', 'scope_id')
        }),
        ('Timing', {
            'fields': ('granted_at', 'expires_at')
        }),
    )


@admin.register(DataAccessPolicy)
class DataAccessPolicyAdmin(admin.ModelAdmin):
    """Admin configuration for DataAccessPolicy model."""
    
    list_display = ('name', 'policy_type', 'filter_type', 'resource_type', 'is_active', 'created_by', 'created_at')
    list_filter = ('policy_type', 'filter_type', 'resource_type', 'is_active', 'created_at')
    search_fields = ('name', 'description', 'resource_identifier')
    filter_horizontal = ('roles',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {
            'fields': ('name', 'description', 'is_active')
        }),
        ('Policy Configuration', {
            'fields': ('policy_type', 'filter_type', 'resource_type', 'resource_identifier')
        }),
        ('Filter Settings', {
            'fields': ('filter_expression', 'user_attribute_mapping')
        }),
        ('Role Assignment', {
            'fields': ('roles',)
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_at', 'updated_at')
        }),
    )


@admin.register(SecurityContext)
class SecurityContextAdmin(admin.ModelAdmin):
    """Admin configuration for SecurityContext model."""
    
    list_display = ('user', 'session_id', 'ip_address', 'created_at', 'expires_at')
    list_filter = ('created_at', 'expires_at')
    search_fields = ('user__username', 'session_id', 'ip_address')
    readonly_fields = ('created_at',)
    
    fieldsets = (
        (None, {
            'fields': ('user', 'session_id')
        }),
        ('Security Data', {
            'fields': ('effective_roles', 'row_filters', 'column_restrictions', 'table_permissions')
        }),
        ('Request Context', {
            'fields': ('ip_address', 'user_agent')
        }),
        ('Timing', {
            'fields': ('created_at', 'expires_at')
        }),
    )


@admin.register(OAuthProvider)
class OAuthProviderAdmin(admin.ModelAdmin):
    """Admin configuration for OAuthProvider model."""
    
    list_display = ('name', 'provider_type', 'is_active', 'created_at')
    list_filter = ('provider_type', 'is_active', 'created_at')
    search_fields = ('name',)
    filter_horizontal = ('default_roles',)
    
    fieldsets = (
        (None, {
            'fields': ('name', 'provider_type', 'is_active')
        }),
        ('OAuth Configuration', {
            'fields': ('client_id', 'client_secret', 'authorization_url', 'token_url', 'userinfo_url', 'jwks_url')
        }),
        ('Attribute Mapping', {
            'fields': ('user_attribute_mapping', 'role_attribute_mapping')
        }),
        ('Default Settings', {
            'fields': ('default_roles',)
        }),
    )
    
    def get_form(self, request, obj=None, **kwargs):
        """Customize form to hide client_secret in change view."""
        form = super().get_form(request, obj, **kwargs)
        if obj:  # Editing existing object
            form.base_fields['client_secret'].widget.attrs['placeholder'] = '••••••••'
        return form


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Admin configuration for AuditLog model."""
    
    list_display = ('action_type', 'user', 'severity', 'timestamp', 'ip_address', 'target_object_type')
    list_filter = ('action_type', 'severity', 'timestamp', 'target_content_type')
    search_fields = ('message', 'user__username', 'ip_address')
    readonly_fields = ('timestamp',)
    
    def target_object_type(self, obj):
        return obj.target_content_type.model if obj.target_content_type else None
    target_object_type.short_description = 'Target Type'
    
    fieldsets = (
        (None, {
            'fields': ('action_type', 'severity', 'message')
        }),
        ('User Information', {
            'fields': ('user', 'session_id', 'ip_address', 'user_agent')
        }),
        ('Target Object', {
            'fields': ('target_content_type', 'target_object_id')
        }),
        ('Request Details', {
            'fields': ('request_method', 'request_path', 'request_params', 'response_status', 'response_time_ms')
        }),
        ('Context', {
            'fields': ('context_data', 'timestamp')
        }),
    )


@admin.register(ApprovalWorkflow)
class ApprovalWorkflowAdmin(admin.ModelAdmin):
    """Admin configuration for ApprovalWorkflow model."""
    
    list_display = ('title', 'workflow_type', 'status', 'requested_by', 'requested_at', 'expires_at')
    list_filter = ('workflow_type', 'status', 'requested_at')
    search_fields = ('title', 'description', 'requested_by__username')
    filter_horizontal = ('assigned_reviewers',)
    readonly_fields = ('requested_at', 'reviewed_at', 'implemented_at')
    
    fieldsets = (
        (None, {
            'fields': ('workflow_type', 'title', 'description', 'status')
        }),
        ('Request Information', {
            'fields': ('requested_by', 'requested_at', 'target_content_type', 'target_object_id')
        }),
        ('Changes', {
            'fields': ('current_data', 'proposed_data', 'change_summary')
        }),
        ('Review Process', {
            'fields': ('assigned_reviewers', 'reviewed_by', 'reviewed_at', 'review_comments', 'expires_at')
        }),
        ('Implementation', {
            'fields': ('implemented_by', 'implemented_at')
        }),
    )


@admin.register(DataLineage)
class DataLineageAdmin(admin.ModelAdmin):
    """Admin configuration for DataLineage model."""
    
    list_display = ('lineage_type', 'source_object_type', 'target_object_type', 'relationship_type', 'is_active', 'created_at')
    list_filter = ('lineage_type', 'relationship_type', 'is_active', 'created_at')
    search_fields = ('transformation_logic',)
    readonly_fields = ('created_at',)
    
    def source_object_type(self, obj):
        return obj.source_content_type.model if obj.source_content_type else None
    source_object_type.short_description = 'Source Type'
    
    def target_object_type(self, obj):
        return obj.target_content_type.model if obj.target_content_type else None
    target_object_type.short_description = 'Target Type'
    
    fieldsets = (
        (None, {
            'fields': ('lineage_type', 'relationship_type', 'is_active')
        }),
        ('Source Object', {
            'fields': ('source_content_type', 'source_object_id')
        }),
        ('Target Object', {
            'fields': ('target_content_type', 'target_object_id')
        }),
        ('Details', {
            'fields': ('transformation_logic', 'created_by', 'created_at')
        }),
    )


@admin.register(ComplianceReport)
class ComplianceReportAdmin(admin.ModelAdmin):
    """Admin configuration for ComplianceReport model."""
    
    list_display = ('title', 'report_type', 'status', 'generated_by', 'generated_at', 'start_date', 'end_date')
    list_filter = ('report_type', 'status', 'generated_at')
    search_fields = ('title', 'description')
    readonly_fields = ('generated_at', 'execution_time_seconds')
    
    fieldsets = (
        (None, {
            'fields': ('report_type', 'title', 'description', 'status')
        }),
        ('Time Period', {
            'fields': ('start_date', 'end_date')
        }),
        ('Generation Details', {
            'fields': ('generated_by', 'generated_at', 'execution_time_seconds')
        }),
        ('Report Data', {
            'fields': ('report_data', 'summary_statistics', 'parameters')
        }),
        ('File Information', {
            'fields': ('report_file_path', 'file_format')
        }),
    )


@admin.register(GovernancePolicy)
class GovernancePolicyAdmin(admin.ModelAdmin):
    """Admin configuration for GovernancePolicy model."""
    
    list_display = ('name', 'category', 'enforcement_level', 'is_active', 'effective_date', 'expiry_date')
    list_filter = ('category', 'enforcement_level', 'is_active', 'effective_date')
    search_fields = ('name', 'description')
    filter_horizontal = ('applies_to_roles',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {
            'fields': ('name', 'description', 'category', 'enforcement_level', 'is_active')
        }),
        ('Policy Rules', {
            'fields': ('rules',)
        }),
        ('Scope', {
            'fields': ('applies_to_roles', 'applies_to_resources')
        }),
        ('Timing', {
            'fields': ('effective_date', 'expiry_date')
        }),
        ('Review', {
            'fields': ('last_reviewed_at', 'review_frequency_days')
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_at', 'updated_by', 'updated_at')
        }),
    )