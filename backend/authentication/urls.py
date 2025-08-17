"""
URL configuration for authentication app.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from . import audit_views

# Create router for ViewSets
router = DefaultRouter()
router.register(r'users', views.UserViewSet)
router.register(r'roles', views.RoleViewSet)
router.register(r'user-roles', views.UserRoleViewSet)
router.register(r'policies', views.DataAccessPolicyViewSet)
router.register(r'security-contexts', views.SecurityContextViewSet)
router.register(r'oauth-providers', views.OAuthProviderViewSet)

# Audit and governance endpoints
router.register(r'audit-logs', audit_views.AuditLogViewSet)
router.register(r'approval-workflows', audit_views.ApprovalWorkflowViewSet)
router.register(r'data-lineage', audit_views.DataLineageViewSet)
router.register(r'compliance-reports', audit_views.ComplianceReportViewSet)
router.register(r'governance-policies', audit_views.GovernancePolicyViewSet)

urlpatterns = [
    # Authentication endpoints
    path('login/', views.AuthenticationView.as_view(), name='login'),
    path('logout/', views.LogoutView.as_view(), name='logout'),
    path('profile/', views.UserProfileView.as_view(), name='profile'),
    path('change-password/', views.PasswordChangeView.as_view(), name='change_password'),
    
    # Include router URLs
    path('', include(router.urls)),
]