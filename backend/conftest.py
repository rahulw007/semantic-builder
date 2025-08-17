"""
Pytest configuration and fixtures for the AI Semantic Data Platform backend tests.
"""
import pytest
import os
import django
from django.conf import settings
from django.test.utils import get_runner
from django.core.management import execute_from_command_line

# Configure Django settings for testing
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'semantic_platform.settings')
django.setup()

@pytest.fixture(scope='session')
def django_db_setup():
    """Set up the test database."""
    settings.DATABASES['default'] = {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }

@pytest.fixture
def api_client():
    """Provide a Django REST framework API client."""
    from rest_framework.test import APIClient
    return APIClient()

@pytest.fixture
def authenticated_client(api_client, test_user):
    """Provide an authenticated API client."""
    from rest_framework.authtoken.models import Token
    token, created = Token.objects.get_or_create(user=test_user)
    api_client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
    return api_client

@pytest.fixture
def test_user():
    """Create a test user."""
    from django.contrib.auth.models import User
    return User.objects.create_user(
        username='testuser',
        email='test@example.com',
        password='testpass123'
    )

@pytest.fixture
def admin_user():
    """Create an admin user."""
    from django.contrib.auth.models import User
    return User.objects.create_superuser(
        username='admin',
        email='admin@example.com',
        password='adminpass123'
    )

@pytest.fixture
def sample_metric_definition():
    """Provide a sample metric definition."""
    return {
        'name': 'total_revenue',
        'description': 'Total revenue across all sales',
        'formula': 'SUM(sales.amount)',
        'data_type': 'number',
        'dimensions': ['date', 'region'],
        'owner': 'data-team',
        'tags': ['finance', 'sales']
    }

@pytest.fixture
def sample_dimension_definition():
    """Provide a sample dimension definition."""
    return {
        'name': 'sales_region',
        'description': 'Geographic sales region',
        'data_type': 'string',
        'source_column': 'sales.region',
        'hierarchy_level': 1
    }

@pytest.fixture
def sample_source_table():
    """Provide a sample source table definition."""
    return {
        'name': 'sales',
        'schema': 'public',
        'database': 'analytics',
        'columns': [
            {
                'name': 'id',
                'data_type': 'integer',
                'nullable': False,
                'primary_key': True
            },
            {
                'name': 'amount',
                'data_type': 'decimal',
                'nullable': False,
                'primary_key': False
            },
            {
                'name': 'region',
                'data_type': 'string',
                'nullable': True,
                'primary_key': False
            },
            {
                'name': 'date',
                'data_type': 'date',
                'nullable': False,
                'primary_key': False
            }
        ]
    }

@pytest.fixture
def mock_query_result():
    """Provide a mock query result."""
    return {
        'data': [
            {'region': 'North', 'revenue': 100000},
            {'region': 'South', 'revenue': 150000}
        ],
        'metadata': {
            'columns': ['region', 'revenue'],
            'row_count': 2,
            'execution_time': 1.5
        },
        'sql': 'SELECT region, SUM(amount) as revenue FROM sales GROUP BY region'
    }

@pytest.fixture
def mock_ai_response():
    """Provide a mock AI service response."""
    return {
        'intent': 'aggregate',
        'entities': ['revenue', 'region'],
        'metrics': ['revenue'],
        'dimensions': ['region'],
        'filters': [],
        'confidence': 0.95,
        'sql': 'SELECT region, SUM(amount) as revenue FROM sales GROUP BY region'
    }