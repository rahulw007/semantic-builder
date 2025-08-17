"""
Tests for authentication and authorization functionality.
"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from rest_framework.test import APITestCase
from rest_framework import status
from rest_framework.authtoken.models import Token
import json

from .models import Role, UserRole, DataAccessPolicy, SecurityContext
from .services import AuthorizationService, SecurityPolicyService, SecurityContextService

User = get_user_model()


class AuthenticationModelTests(TestCase):
    """Test authentication models."""
    
    def setUp(self):
        """Set up test data."""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            department='Engineering'
        )
        
        self.role = Role.objects.create(
            name='Test Role',
            role_type='analyst',
            description='Test role for testing'
        )
    
    def test_user_creation(self):
        """Test user model creation."""
        self.assertEqual(self.user.username, 'testuser')
        self.assertEqual(self.user.email, 'test@example.com')
        self.assertEqual(self.user.department, 'Engineering')
        self.assertTrue(self.user.check_password('testpass123'))
    
    def test_role_creation(self):
        """Test role model creation."""
        self.assertEqual(self.role.name, 'Test Role')
        self.assertEqual(self.role.role_type, 'analyst')
        self.assertEqual(str(self.role), 'Test Role')
    
    def test_user_role_assignment(self):
        """Test user role assignment."""
        user_role = UserRole.objects.create(
            user=self.user,
            role=self.role,
            granted_by=self.user
        )
        
        self.assertEqual(user_role.user, self.user)
        self.assertEqual(user_role.role, self.role)
        self.assertEqual(user_role.granted_by, self.user)
    
    def test_data_access_policy_creation(self):
        """Test data access policy creation."""
        policy = DataAccessPolicy.objects.create(
            name='Test Policy',
            policy_type='row_level',
            filter_type='department',
            resource_type='table',
            resource_identifier='sales_data',
            filter_expression='{"department_column": "dept"}',
            created_by=self.user
        )
        
        self.assertEqual(policy.name, 'Test Policy')
        self.assertEqual(policy.policy_type, 'row_level')
        self.assertEqual(policy.created_by, self.user)


class AuthorizationServiceTests(TestCase):
    """Test authorization service functionality."""
    
    def setUp(self):
        """Set up test data."""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        
        self.admin_user = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='adminpass123'
        )
        
        self.role = Role.objects.create(
            name='Test Role',
            role_type='analyst'
        )
        
        # Add a permission to the role
        content_type = ContentType.objects.get_for_model(User)
        permission = Permission.objects.create(
            codename='test_permission',
            name='Test Permission',
            content_type=content_type
        )
        self.role.permissions.add(permission)
    
    def test_assign_role(self):
        """Test role assignment."""
        user_role = AuthorizationService.assign_role(
            self.user, self.role, self.admin_user
        )
        
        self.assertEqual(user_role.user, self.user)
        self.assertEqual(user_role.role, self.role)
        self.assertEqual(user_role.granted_by, self.admin_user)
    
    def test_get_user_roles(self):
        """Test getting user roles."""
        AuthorizationService.assign_role(self.user, self.role, self.admin_user)
        
        roles = AuthorizationService.get_user_roles(self.user)
        self.assertIn(self.role, roles)
    
    def test_has_permission_superuser(self):
        """Test permission check for superuser."""
        result = AuthorizationService.has_permission(
            self.admin_user, 'auth.test_permission'
        )
        self.assertTrue(result)
    
    def test_has_permission_role_based(self):
        """Test permission check through role."""
        AuthorizationService.assign_role(self.user, self.role, self.admin_user)
        
        result = AuthorizationService.has_permission(
            self.user, 'auth.test_permission'
        )
        self.assertTrue(result)
    
    def test_revoke_role(self):
        """Test role revocation."""
        AuthorizationService.assign_role(self.user, self.role, self.admin_user)
        
        success = AuthorizationService.revoke_role(self.user, self.role)
        self.assertTrue(success)
        
        roles = AuthorizationService.get_user_roles(self.user)
        self.assertNotIn(self.role, roles)


class SecurityPolicyServiceTests(TestCase):
    """Test security policy service functionality."""
    
    def setUp(self):
        """Set up test data."""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            department='Engineering'
        )
        
        self.role = Role.objects.create(
            name='Test Role',
            role_type='analyst'
        )
        
        AuthorizationService.assign_role(self.user, self.role, self.user)
        
        self.policy = DataAccessPolicy.objects.create(
            name='Department Filter',
            policy_type='row_level',
            filter_type='department',
            resource_type='table',
            resource_identifier='employee_data',
            filter_expression='{"department_column": "department"}',
            created_by=self.user
        )
        self.policy.roles.add(self.role)
    
    def test_get_applicable_policies(self):
        """Test getting applicable policies for a user."""
        policies = SecurityPolicyService.get_applicable_policies(
            self.user, 'table', 'employee_data'
        )
        
        self.assertIn(self.policy, policies)
    
    def test_apply_row_level_security(self):
        """Test applying row-level security to SQL."""
        base_sql = "SELECT * FROM employee_data"
        
        filtered_sql = SecurityPolicyService.apply_row_level_security(
            self.user, base_sql, 'employee_data'
        )
        
        self.assertIn("WHERE", filtered_sql)
        self.assertIn("department = 'Engineering'", filtered_sql)
    
    def test_build_department_filter(self):
        """Test building department-based filter."""
        filter_sql = SecurityPolicyService._build_department_filter(
            self.user, self.policy
        )
        
        self.assertEqual(filter_sql, "department = 'Engineering'")


class SecurityContextServiceTests(TestCase):
    """Test security context service functionality."""
    
    def setUp(self):
        """Set up test data."""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        
        self.role = Role.objects.create(
            name='Test Role',
            role_type='analyst'
        )
        
        AuthorizationService.assign_role(self.user, self.role, self.user)
    
    def test_create_security_context(self):
        """Test creating security context."""
        request_meta = {
            'REMOTE_ADDR': '127.0.0.1',
            'HTTP_USER_AGENT': 'Test Agent'
        }
        
        context = SecurityContextService.create_security_context(
            self.user, 'test_session', request_meta
        )
        
        self.assertEqual(context.user, self.user)
        self.assertEqual(context.session_id, 'test_session')
        self.assertEqual(context.ip_address, '127.0.0.1')
        self.assertEqual(len(context.effective_roles), 1)
    
    def test_get_active_context(self):
        """Test getting active security context."""
        request_meta = {'REMOTE_ADDR': '127.0.0.1'}
        
        created_context = SecurityContextService.create_security_context(
            self.user, 'test_session', request_meta
        )
        
        retrieved_context = SecurityContextService.get_active_context(
            self.user, 'test_session'
        )
        
        self.assertEqual(created_context, retrieved_context)


class AuthenticationAPITests(APITestCase):
    """Test authentication API endpoints."""
    
    def setUp(self):
        """Set up test data."""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        
        self.admin_user = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='adminpass123'
        )
    
    def test_login_success(self):
        """Test successful login."""
        response = self.client.post('/api/v1/auth/login/', {
            'username': 'testuser',
            'password': 'testpass123'
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)
        self.assertIn('user', response.data)
        self.assertIn('security_context', response.data)
    
    def test_login_failure(self):
        """Test failed login."""
        response = self.client.post('/api/v1/auth/login/', {
            'username': 'testuser',
            'password': 'wrongpassword'
        })
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
    
    def test_logout(self):
        """Test logout."""
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        
        response = self.client.post('/api/v1/auth/logout/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Token should be deleted
        self.assertFalse(Token.objects.filter(key=token.key).exists())
    
    def test_profile_get(self):
        """Test getting user profile."""
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        
        response = self.client.get('/api/v1/auth/profile/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['username'], 'testuser')
    
    def test_profile_update(self):
        """Test updating user profile."""
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        
        response = self.client.put('/api/v1/auth/profile/', {
            'first_name': 'Test',
            'last_name': 'User',
            'department': 'Engineering'
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['first_name'], 'Test')
        
        # Verify in database
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Test')
    
    def test_password_change(self):
        """Test password change."""
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        
        response = self.client.post('/api/v1/auth/change-password/', {
            'old_password': 'testpass123',
            'new_password': 'newpass123',
            'confirm_password': 'newpass123'
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify password changed
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('newpass123'))
        
        # Token should be invalidated
        self.assertFalse(Token.objects.filter(key=token.key).exists())


class RoleManagementAPITests(APITestCase):
    """Test role management API endpoints."""
    
    def setUp(self):
        """Set up test data."""
        self.admin_user = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='adminpass123'
        )
        
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        
        self.token = Token.objects.create(user=self.admin_user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
    
    def test_create_role(self):
        """Test creating a new role."""
        response = self.client.post('/api/v1/auth/roles/', {
            'name': 'Test Role',
            'role_type': 'analyst',
            'description': 'Test role for testing'
        })
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['name'], 'Test Role')
        
        # Verify in database
        self.assertTrue(Role.objects.filter(name='Test Role').exists())
    
    def test_list_roles(self):
        """Test listing roles."""
        Role.objects.create(name='Test Role', role_type='analyst')
        
        response = self.client.get('/api/v1/auth/roles/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
    
    def test_assign_role_to_user(self):
        """Test assigning role to user."""
        role = Role.objects.create(name='Test Role', role_type='analyst')
        
        response = self.client.post(f'/api/v1/auth/users/{self.user.id}/assign_role/', {
            'role_id': str(role.id)
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify assignment
        self.assertTrue(
            UserRole.objects.filter(user=self.user, role=role).exists()
        )