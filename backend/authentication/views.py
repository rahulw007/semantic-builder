"""
Authentication and authorization views.
"""
from django.contrib.auth import login, logout, get_user_model
from django.contrib.auth.models import Permission
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.authtoken.models import Token
from django_filters.rest_framework import DjangoFilterBackend
import logging

from .models import Role, UserRole, DataAccessPolicy, SecurityContext, OAuthProvider
from .serializers import (
    UserSerializer, RoleSerializer, UserRoleSerializer, DataAccessPolicySerializer,
    SecurityContextSerializer, LoginSerializer, PasswordChangeSerializer,
    OAuthProviderSerializer
)
from .services import AuthorizationService, SecurityPolicyService, SecurityContextService
from .permissions import IsAdminOrReadOnly, CanManageRoles, CanManagePolicies

User = get_user_model()
logger = logging.getLogger(__name__)


class AuthenticationView(APIView):
    """Handle user authentication."""
    
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        """Authenticate user and return token."""
        serializer = LoginSerializer(data=request.data, context={'request': request})
        
        if serializer.is_valid():
            user = serializer.validated_data['user']
            
            # Create or get token
            token, created = Token.objects.get_or_create(user=user)
            
            # Create security context
            session_id = request.session.session_key or token.key
            context = SecurityContextService.create_security_context(
                user, session_id, request.META
            )
            
            # Log successful login
            logger.info(f"User {user.username} logged in from {request.META.get('REMOTE_ADDR')}")
            
            return Response({
                'token': token.key,
                'user': UserSerializer(user).data,
                'security_context': SecurityContextSerializer(context).data
            })
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LogoutView(APIView):
    """Handle user logout."""
    
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        """Logout user and invalidate token."""
        try:
            # Delete token
            request.user.auth_token.delete()
            
            # Invalidate security contexts
            SecurityContext.objects.filter(user=request.user).delete()
            
            logger.info(f"User {request.user.username} logged out")
            
            return Response({'message': 'Successfully logged out'})
        except Exception as e:
            logger.error(f"Logout error for user {request.user.username}: {str(e)}")
            return Response(
                {'error': 'Logout failed'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class UserProfileView(APIView):
    """Handle user profile operations."""
    
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        """Get current user profile."""
        serializer = UserSerializer(request.user)
        return Response(serializer.data)
    
    def put(self, request):
        """Update user profile."""
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PasswordChangeView(APIView):
    """Handle password changes."""
    
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        """Change user password."""
        serializer = PasswordChangeSerializer(data=request.data, context={'request': request})
        
        if serializer.is_valid():
            user = request.user
            user.set_password(serializer.validated_data['new_password'])
            user.save()
            
            # Invalidate all tokens for security
            Token.objects.filter(user=user).delete()
            
            logger.info(f"Password changed for user {user.username}")
            
            return Response({'message': 'Password changed successfully'})
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserViewSet(viewsets.ModelViewSet):
    """ViewSet for user management."""
    
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrReadOnly]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['is_active', 'department', 'job_title']
    search_fields = ['username', 'email', 'first_name', 'last_name']
    
    @action(detail=True, methods=['post'], permission_classes=[CanManageRoles])
    def assign_role(self, request, pk=None):
        """Assign a role to a user."""
        user = self.get_object()
        role_id = request.data.get('role_id')
        scope_type = request.data.get('scope_type')
        scope_id = request.data.get('scope_id')
        
        try:
            role = Role.objects.get(id=role_id)
            user_role = AuthorizationService.assign_role(
                user, role, request.user, scope_type, scope_id
            )
            
            return Response({
                'message': f'Role {role.name} assigned to {user.username}',
                'user_role': UserRoleSerializer(user_role).data
            })
        except Role.DoesNotExist:
            return Response(
                {'error': 'Role not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'], permission_classes=[CanManageRoles])
    def revoke_role(self, request, pk=None):
        """Revoke a role from a user."""
        user = self.get_object()
        role_id = request.data.get('role_id')
        scope_type = request.data.get('scope_type')
        scope_id = request.data.get('scope_id')
        
        try:
            role = Role.objects.get(id=role_id)
            success = AuthorizationService.revoke_role(user, role, scope_type, scope_id)
            
            if success:
                return Response({
                    'message': f'Role {role.name} revoked from {user.username}'
                })
            else:
                return Response(
                    {'error': 'Role assignment not found'},
                    status=status.HTTP_404_NOT_FOUND
                )
        except Role.DoesNotExist:
            return Response(
                {'error': 'Role not found'},
                status=status.HTTP_404_NOT_FOUND
            )


class RoleViewSet(viewsets.ModelViewSet):
    """ViewSet for role management."""
    
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [permissions.IsAuthenticated, CanManageRoles]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['role_type']
    search_fields = ['name', 'description']
    
    @action(detail=False, methods=['get'])
    def permissions(self, request):
        """Get available permissions."""
        permissions_list = Permission.objects.all().select_related('content_type')
        permissions_data = [
            {
                'id': perm.id,
                'name': f"{perm.content_type.app_label}.{perm.codename}",
                'description': perm.name,
                'app_label': perm.content_type.app_label,
                'model': perm.content_type.model
            }
            for perm in permissions_list
        ]
        
        return Response(permissions_data)


class UserRoleViewSet(viewsets.ModelViewSet):
    """ViewSet for user-role assignments."""
    
    queryset = UserRole.objects.all().select_related('user', 'role', 'granted_by')
    serializer_class = UserRoleSerializer
    permission_classes = [permissions.IsAuthenticated, CanManageRoles]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['user', 'role', 'scope_type']


class DataAccessPolicyViewSet(viewsets.ModelViewSet):
    """ViewSet for data access policy management."""
    
    queryset = DataAccessPolicy.objects.all().select_related('created_by')
    serializer_class = DataAccessPolicySerializer
    permission_classes = [permissions.IsAuthenticated, CanManagePolicies]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['policy_type', 'filter_type', 'resource_type', 'is_active']
    search_fields = ['name', 'description', 'resource_identifier']
    
    def perform_create(self, serializer):
        """Set created_by when creating a policy."""
        serializer.save(created_by=self.request.user)
    
    @action(detail=False, methods=['post'])
    def test_policy(self, request):
        """Test a policy against sample data."""
        policy_data = request.data
        user_id = request.data.get('test_user_id')
        
        try:
            test_user = User.objects.get(id=user_id) if user_id else request.user
            
            # Create temporary policy for testing
            temp_policy = DataAccessPolicy(**policy_data)
            
            # Test the policy logic
            if temp_policy.policy_type == 'row_level':
                filter_sql = SecurityPolicyService._build_filter_sql(test_user, temp_policy)
                return Response({
                    'filter_sql': filter_sql,
                    'test_user': test_user.username
                })
            elif temp_policy.policy_type == 'column_level':
                restrictions = SecurityPolicyService.get_column_restrictions(
                    test_user, temp_policy.resource_identifier
                )
                return Response({
                    'column_restrictions': restrictions,
                    'test_user': test_user.username
                })
            
            return Response({'message': 'Policy test completed'})
        
        except Exception as e:
            return Response(
                {'error': f'Policy test failed: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )


class SecurityContextViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for security context management."""
    
    queryset = SecurityContext.objects.all().select_related('user')
    serializer_class = SecurityContextSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        """Filter contexts by current user unless admin."""
        if self.request.user.is_superuser:
            return self.queryset
        return self.queryset.filter(user=self.request.user)
    
    @action(detail=False, methods=['get'])
    def current(self, request):
        """Get current user's active security context."""
        session_id = request.session.session_key
        context = SecurityContextService.get_active_context(request.user, session_id)
        
        if context:
            return Response(SecurityContextSerializer(context).data)
        else:
            return Response(
                {'error': 'No active security context found'},
                status=status.HTTP_404_NOT_FOUND
            )
    
    @action(detail=False, methods=['post'])
    def refresh(self, request):
        """Refresh current security context."""
        session_id = request.session.session_key
        context = SecurityContextService.get_active_context(request.user, session_id)
        
        if context:
            refreshed_context = SecurityContextService.refresh_context(context)
            return Response(SecurityContextSerializer(refreshed_context).data)
        else:
            # Create new context if none exists
            new_context = SecurityContextService.create_security_context(
                request.user, session_id, request.META
            )
            return Response(SecurityContextSerializer(new_context).data)


class OAuthProviderViewSet(viewsets.ModelViewSet):
    """ViewSet for OAuth provider management."""
    
    queryset = OAuthProvider.objects.all()
    serializer_class = OAuthProviderSerializer
    permission_classes = [permissions.IsAuthenticated, permissions.IsAdminUser]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['provider_type', 'is_active']
    search_fields = ['name']