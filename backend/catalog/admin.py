"""
Django admin configuration for catalog models.
"""

from django.contrib import admin
from .models import (
    SourceTable, DimensionDefinition, MetricDefinition, 
    Relationship, CatalogVersion, AuditLog
)


@admin.register(SourceTable)
class SourceTableAdmin(admin.ModelAdmin):
    list_display = ['name', 'schema', 'database', 'created_at', 'created_by']
    list_filter = ['database', 'schema', 'created_at']
    search_fields = ['name', 'description', 'database', 'schema']
    readonly_fields = ['id', 'created_at', 'updated_at', 'created_by', 'updated_by']
    ordering = ['database', 'schema', 'name']

    def save_model(self, request, obj, form, change):
        if not change:  # Creating new object
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(DimensionDefinition)
class DimensionDefinitionAdmin(admin.ModelAdmin):
    list_display = ['name', 'data_type', 'source_table', 'hierarchy_level', 'created_at']
    list_filter = ['data_type', 'hierarchy_level', 'created_at']
    search_fields = ['name', 'description', 'tags']
    readonly_fields = ['id', 'created_at', 'updated_at', 'created_by', 'updated_by']
    ordering = ['name']

    def save_model(self, request, obj, form, change):
        if not change:  # Creating new object
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(MetricDefinition)
class MetricDefinitionAdmin(admin.ModelAdmin):
    list_display = ['name', 'data_type', 'owner', 'created_at']
    list_filter = ['data_type', 'owner', 'created_at']
    search_fields = ['name', 'description', 'owner', 'tags', 'business_context']
    readonly_fields = ['id', 'created_at', 'updated_at', 'created_by', 'updated_by']
    ordering = ['name']

    def save_model(self, request, obj, form, change):
        if not change:  # Creating new object
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(Relationship)
class RelationshipAdmin(admin.ModelAdmin):
    list_display = ['source_table', 'target_table', 'type', 'created_at']
    list_filter = ['type', 'created_at']
    search_fields = ['description']
    readonly_fields = ['id', 'created_at', 'updated_at', 'created_by', 'updated_by']
    ordering = ['-created_at']

    def save_model(self, request, obj, form, change):
        if not change:  # Creating new object
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(CatalogVersion)
class CatalogVersionAdmin(admin.ModelAdmin):
    list_display = ['version', 'is_active', 'created_at', 'created_by']
    list_filter = ['is_active', 'created_at']
    search_fields = ['version', 'description']
    readonly_fields = ['id', 'created_at', 'updated_at', 'created_by', 'updated_by']
    ordering = ['-created_at']

    def save_model(self, request, obj, form, change):
        if not change:  # Creating new object
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ['timestamp', 'user', 'action', 'resource_type', 'resource_name']
    list_filter = ['action', 'resource_type', 'timestamp']
    search_fields = ['resource_name', 'user__username']
    readonly_fields = ['id', 'timestamp', 'user', 'action', 'resource_type', 'resource_id', 'resource_name', 'changes', 'ip_address']
    ordering = ['-timestamp']

    def has_add_permission(self, request):
        return False  # Audit logs should not be manually created

    def has_change_permission(self, request, obj=None):
        return False  # Audit logs should not be modified

    def has_delete_permission(self, request, obj=None):
        return False  # Audit logs should not be deleted