"""
Management command to set up default authentication and authorization configuration.
"""
from django.core.management.base import BaseCommand
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.contrib.auth import get_user_model
from authentication.models import Role, DataAccessPolicy

User = get_user_model()


class Command(BaseCommand):
    """Set up default roles, permissions, and policies."""
    
    help = 'Set up default authentication and authorization configuration'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--create-superuser',
            action='store_true',
            help='Create a default superuser account'
        )
        
        parser.add_argument(
            '--superuser-username',
            type=str,
            default='admin',
            help='Username for the superuser account'
        )
        
        parser.add_argument(
            '--superuser-email',
            type=str,
            default='admin@example.com',
            help='Email for the superuser account'
        )
        
        parser.add_argument(
            '--superuser-password',
            type=str,
            default='admin123',
            help='Password for the superuser account'
        )
    
    def handle(self, *args, **options):
        """Execute the command."""
        self.stdout.write('Setting up authentication and authorization...')
        
        # Create default roles
        self.create_default_roles()
        
        # Create default policies
        self.create_default_policies()
        
        # Create superuser if requested
        if options['create_superuser']:
            self.create_superuser(
                options['superuser_username'],
                options['superuser_email'],
                options['superuser_password']
            )
        
        self.stdout.write(
            self.style.SUCCESS('Authentication setup completed successfully!')
        )
    
    def create_default_roles(self):
        """Create default roles with appropriate permissions."""
        self.stdout.write('Creating default roles...')
        
        # Define default roles
        default_roles = [
            {
                'name': 'Administrator',
                'role_type': 'admin',
                'description': 'Full system administrator with all permissions',
                'permissions': [
                    'auth.add_user', 'auth.change_user', 'auth.delete_user', 'auth.view_user',
                    'authentication.add_role', 'authentication.change_role', 'authentication.delete_role', 'authentication.view_role',
                    'authentication.add_userrole', 'authentication.change_userrole', 'authentication.delete_userrole', 'authentication.view_userrole',
                    'authentication.add_dataaccesspolicy', 'authentication.change_dataaccesspolicy', 'authentication.delete_dataaccesspolicy', 'authentication.view_dataaccesspolicy',
                    'catalog.add_metricdefinition', 'catalog.change_metricdefinition', 'catalog.delete_metricdefinition', 'catalog.view_metricdefinition',
                    'query_engine.execute_query', 'query_engine.access_data',
                    'ai_service.use_ai_features'
                ]
            },
            {
                'name': 'Data Engineer',
                'role_type': 'data_engineer',
                'description': 'Data engineers who can create and modify data models',
                'permissions': [
                    'catalog.add_metricdefinition', 'catalog.change_metricdefinition', 'catalog.view_metricdefinition',
                    'catalog.add_dimensiondefinition', 'catalog.change_dimensiondefinition', 'catalog.view_dimensiondefinition',
                    'catalog.add_sourcetable', 'catalog.change_sourcetable', 'catalog.view_sourcetable',
                    'query_engine.execute_query', 'query_engine.access_data',
                    'ai_service.use_ai_features'
                ]
            },
            {
                'name': 'Business Analyst',
                'role_type': 'analyst',
                'description': 'Business analysts who can explore data and create basic metrics',
                'permissions': [
                    'catalog.view_metricdefinition', 'catalog.view_dimensiondefinition', 'catalog.view_sourcetable',
                    'catalog.add_metricdefinition', 'catalog.change_metricdefinition',
                    'query_engine.execute_query', 'query_engine.access_data',
                    'ai_service.use_ai_features'
                ]
            },
            {
                'name': 'Data Viewer',
                'role_type': 'viewer',
                'description': 'Read-only access to data and existing models',
                'permissions': [
                    'catalog.view_metricdefinition', 'catalog.view_dimensiondefinition', 'catalog.view_sourcetable',
                    'query_engine.execute_query', 'query_engine.access_data'
                ]
            },
            {
                'name': 'Developer',
                'role_type': 'developer',
                'description': 'Developers who can use AI features and access APIs',
                'permissions': [
                    'catalog.view_metricdefinition', 'catalog.view_dimensiondefinition', 'catalog.view_sourcetable',
                    'query_engine.execute_query', 'query_engine.access_data',
                    'ai_service.use_ai_features', 'ai_service.access_api'
                ]
            }
        ]
        
        for role_data in default_roles:
            role, created = Role.objects.get_or_create(
                name=role_data['name'],
                defaults={
                    'role_type': role_data['role_type'],
                    'description': role_data['description']
                }
            )
            
            if created:
                self.stdout.write(f'  Created role: {role.name}')
                
                # Add permissions
                for perm_name in role_data['permissions']:
                    try:
                        app_label, codename = perm_name.split('.')
                        permission = Permission.objects.get(
                            content_type__app_label=app_label,
                            codename=codename
                        )
                        role.permissions.add(permission)
                    except (Permission.DoesNotExist, ValueError):
                        self.stdout.write(
                            self.style.WARNING(f'    Permission not found: {perm_name}')
                        )
            else:
                self.stdout.write(f'  Role already exists: {role.name}')
    
    def create_default_policies(self):
        """Create default data access policies."""
        self.stdout.write('Creating default data access policies...')
        
        # Get roles
        try:
            viewer_role = Role.objects.get(name='Data Viewer')
            analyst_role = Role.objects.get(name='Business Analyst')
        except Role.DoesNotExist:
            self.stdout.write(
                self.style.WARNING('  Roles not found, skipping policy creation')
            )
            return
        
        # Default policies
        default_policies = [
            {
                'name': 'Department-based Row Access',
                'description': 'Users can only see data from their own department',
                'policy_type': 'row_level',
                'filter_type': 'department',
                'resource_type': 'table',
                'resource_identifier': '*',
                'filter_expression': '{"department_column": "department"}',
                'roles': [viewer_role, analyst_role]
            },
            {
                'name': 'Sensitive Column Restriction',
                'description': 'Hide sensitive columns from non-admin users',
                'policy_type': 'column_level',
                'filter_type': 'role_based',
                'resource_type': 'column',
                'resource_identifier': '*.salary,*.ssn,*.personal_info',
                'filter_expression': '{"restricted_columns": ["salary", "ssn", "personal_info"]}',
                'roles': [viewer_role]
            }
        ]
        
        for policy_data in default_policies:
            roles = policy_data.pop('roles')
            policy, created = DataAccessPolicy.objects.get_or_create(
                name=policy_data['name'],
                defaults=policy_data
            )
            
            if created:
                self.stdout.write(f'  Created policy: {policy.name}')
                policy.roles.set(roles)
            else:
                self.stdout.write(f'  Policy already exists: {policy.name}')
    
    def create_superuser(self, username, email, password):
        """Create a superuser account."""
        self.stdout.write('Creating superuser account...')
        
        if User.objects.filter(username=username).exists():
            self.stdout.write(f'  Superuser {username} already exists')
            return
        
        user = User.objects.create_superuser(
            username=username,
            email=email,
            password=password
        )
        
        self.stdout.write(f'  Created superuser: {username}')
        self.stdout.write(f'  Email: {email}')
        self.stdout.write(f'  Password: {password}')
        self.stdout.write(
            self.style.WARNING('  Please change the default password after first login!')
        )