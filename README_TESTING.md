# AI Semantic Data Platform - Testing Guide

This document provides comprehensive information about the testing infrastructure and practices for the AI Semantic Data Platform.

## Overview

The testing suite includes:
- **Unit Tests**: Component-level tests for both frontend (Angular/Jasmine) and backend (Django/pytest)
- **Integration Tests**: API integration tests with real database connections
- **End-to-End Tests**: Complete user workflow tests using Cypress
- **Cross-Engine Tests**: Query consistency validation across different database engines

## Test Structure

```
├── backend/
│   ├── conftest.py                     # Pytest configuration and fixtures
│   ├── pytest.ini                     # Pytest settings
│   ├── run_tests.py                    # Backend test runner script
│   ├── catalog/
│   │   ├── test_models.py              # Catalog model unit tests
│   │   └── test_views.py               # Catalog API unit tests
│   ├── query_engine/
│   │   ├── test_logical_planner.py     # Query planner unit tests
│   │   └── adapters/
│   │       └── test_base_adapter.py    # Database adapter unit tests
│   ├── ai_service/
│   │   └── test_ai_service.py          # AI service unit tests
│   └── tests/
│       └── integration/
│           ├── test_api_integration.py      # API integration tests
│           └── test_database_adapters.py    # Database integration tests
├── frontend/
│   ├── karma.conf.js                   # Karma test configuration
│   ├── cypress.config.ts               # Cypress E2E configuration
│   ├── run-tests.js                    # Frontend test runner script
│   ├── src/
│   │   ├── test-setup.ts               # Test setup and utilities
│   │   └── app/
│   │       ├── **/*.spec.ts            # Angular unit tests
│   │       └── **/*.component.cy.ts    # Component tests
│   └── cypress/
│       ├── support/
│       │   ├── e2e.ts                  # Cypress support file
│       │   └── commands.ts             # Custom Cypress commands
│       └── e2e/
│           ├── complete-user-workflows.cy.ts    # End-to-end workflows
│           └── model-management.cy.ts           # Model management E2E tests
└── README_TESTING.md                   # This file
```

## Running Tests

### Backend Tests

#### Prerequisites
```bash
cd backend
pip install -r requirements.txt
```

#### Run All Tests
```bash
python run_tests.py
```

#### Run Specific Test Types
```bash
# Unit tests only
python run_tests.py --unit

# Integration tests only
python run_tests.py --integration

# With coverage report
python run_tests.py --coverage

# With specific markers
python run_tests.py --markers "not slow"

# Verbose output
python run_tests.py --verbose

# Parallel execution
python run_tests.py --parallel
```

#### Direct pytest Commands
```bash
# Run all tests
pytest

# Run specific test file
pytest catalog/test_models.py

# Run with coverage
pytest --cov=. --cov-report=html

# Run integration tests only
pytest -m integration

# Run tests matching pattern
pytest -k "test_metric"
```

### Frontend Tests

#### Prerequisites
```bash
cd frontend
npm install
```

#### Run All Tests
```bash
node run-tests.js
```

#### Run Specific Test Types
```bash
# Unit tests only
node run-tests.js --unit

# E2E tests only
node run-tests.js --e2e

# Linting only
node run-tests.js --lint

# Build test only
node run-tests.js --build

# With coverage
node run-tests.js --unit --coverage

# Verbose output
node run-tests.js --verbose
```

#### Direct Angular/Cypress Commands
```bash
# Unit tests
ng test

# Unit tests with coverage
ng test --code-coverage

# E2E tests (headless)
npx cypress run

# E2E tests (interactive)
npx cypress open

# Linting
ng lint

# Build test
ng build --configuration=production
```

## Test Categories and Markers

### Backend Test Markers
- `@pytest.mark.unit`: Unit tests
- `@pytest.mark.integration`: Integration tests
- `@pytest.mark.slow`: Slow-running tests
- `@pytest.mark.ai`: Tests requiring AI service
- `@pytest.mark.database`: Tests requiring database access

### Frontend Test Categories
- Unit tests: `*.spec.ts` files
- Component tests: `*.component.cy.ts` files
- E2E tests: `cypress/e2e/*.cy.ts` files

## Test Data Management

### Backend Test Data
- Uses pytest fixtures for consistent test data
- Factory Boy for generating test objects
- In-memory SQLite for fast test execution
- Separate test database configuration

### Frontend Test Data
- Mock services and data factories in `test-setup.ts`
- Cypress fixtures for E2E test data
- LocalStorage and SessionStorage mocking

### Database Seeding
```bash
# Backend
python manage.py loaddata test_fixtures.json

# Frontend (Cypress)
cy.seedTestData()  # Custom command
```

## Coverage Reports

### Backend Coverage
```bash
# Generate HTML coverage report
python run_tests.py --coverage

# View report
open htmlcov/index.html
```

### Frontend Coverage
```bash
# Generate coverage report
node run-tests.js --unit --coverage

# View report
open coverage/index.html
```

## Continuous Integration

### GitHub Actions Example
```yaml
name: Test Suite
on: [push, pull_request]

jobs:
  backend-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Set up Python
        uses: actions/setup-python@v2
        with:
          python-version: 3.9
      - name: Install dependencies
        run: |
          cd backend
          pip install -r requirements.txt
      - name: Run tests
        run: |
          cd backend
          python run_tests.py --coverage
      - name: Upload coverage
        uses: codecov/codecov-action@v1

  frontend-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Set up Node.js
        uses: actions/setup-node@v2
        with:
          node-version: 18
      - name: Install dependencies
        run: |
          cd frontend
          npm install
      - name: Run tests
        run: |
          cd frontend
          node run-tests.js --coverage
      - name: Upload coverage
        uses: codecov/codecov-action@v1
```

## Test Environment Configuration

### Backend Test Settings
```python
# backend/semantic_platform/test_settings.py
from .settings import *

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

# Disable migrations for faster tests
class DisableMigrations:
    def __contains__(self, item):
        return True
    def __getitem__(self, item):
        return None

MIGRATION_MODULES = DisableMigrations()

# Test-specific settings
CELERY_TASK_ALWAYS_EAGER = True
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
    }
}
```

### Frontend Test Configuration
```typescript
// frontend/src/environments/environment.test.ts
export const environment = {
  production: false,
  apiUrl: 'http://localhost:8000/api/v1',
  testing: true,
  mockData: true
};
```

## Writing Tests

### Backend Unit Test Example
```python
import pytest
from django.test import TestCase
from catalog.models import MetricDefinition

@pytest.mark.django_db
class TestMetricDefinition:
    def test_create_metric(self, test_user, sample_metric_definition):
        metric = MetricDefinition.objects.create(
            created_by=test_user,
            **sample_metric_definition
        )
        assert metric.name == sample_metric_definition['name']
        assert metric.created_by == test_user
```

### Frontend Unit Test Example
```typescript
describe('CatalogService', () => {
  let service: CatalogService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [HttpClientTestingModule],
      providers: [CatalogService]
    });
    service = TestBed.inject(CatalogService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  it('should fetch metrics', () => {
    const mockMetrics = [TestDataFactory.createMockMetric()];
    
    service.getMetrics().subscribe(metrics => {
      expect(metrics).toEqual(mockMetrics);
    });

    const req = httpMock.expectOne('/api/v1/catalog/metrics/');
    expect(req.request.method).toBe('GET');
    req.flush(mockMetrics);
  });
});
```

### E2E Test Example
```typescript
describe('Natural Language Query', () => {
  it('should execute query and display results', () => {
    cy.loginAsUser('analyst');
    cy.navigateToNLQuery();
    
    cy.executeNaturalLanguageQuery('Show me total revenue by region');
    
    cy.verifySQLGeneration(['SELECT', 'SUM', 'revenue', 'region']);
    cy.verifyQueryResults(['region', 'total_revenue'], 1);
  });
});
```

## Performance Testing

### Load Testing with Locust
```python
# backend/locustfile.py
from locust import HttpUser, task, between

class APIUser(HttpUser):
    wait_time = between(1, 3)
    
    def on_start(self):
        # Login
        response = self.client.post("/api/v1/auth/login/", {
            "username": "testuser",
            "password": "testpass"
        })
        self.token = response.json()["token"]
        self.client.headers.update({"Authorization": f"Token {self.token}"})
    
    @task(3)
    def query_metrics(self):
        self.client.get("/api/v1/catalog/metrics/")
    
    @task(1)
    def execute_query(self):
        self.client.post("/api/v1/query/natural-language/", {
            "query": "Show me revenue by region"
        })
```

### Frontend Performance Testing
```bash
# Lighthouse CI
npm install -g @lhci/cli
lhci autorun

# Bundle analysis
npm install -g webpack-bundle-analyzer
ng build --stats-json
webpack-bundle-analyzer dist/stats.json
```

## Debugging Tests

### Backend Debugging
```bash
# Run specific test with pdb
pytest -s catalog/test_models.py::TestMetricDefinition::test_create_metric

# Run with verbose output
pytest -vv

# Run with warnings
pytest -W ignore::DeprecationWarning
```

### Frontend Debugging
```bash
# Run tests in debug mode
ng test --source-map

# Cypress debugging
npx cypress open --config video=false
```

## Best Practices

### General
1. **Test Isolation**: Each test should be independent
2. **Clear Naming**: Test names should describe what they test
3. **Arrange-Act-Assert**: Structure tests clearly
4. **Mock External Dependencies**: Don't rely on external services
5. **Test Edge Cases**: Include boundary conditions and error scenarios

### Backend Specific
1. Use fixtures for consistent test data
2. Test both success and failure scenarios
3. Mock external API calls
4. Use transactions for database tests
5. Test permissions and security

### Frontend Specific
1. Test component behavior, not implementation
2. Mock HTTP requests
3. Test user interactions
4. Use page objects for E2E tests
5. Test accessibility

### Performance
1. Keep tests fast
2. Use in-memory databases for unit tests
3. Parallelize test execution
4. Cache dependencies
5. Profile slow tests

## Troubleshooting

### Common Issues

#### Backend
- **Database connection errors**: Check test database configuration
- **Import errors**: Ensure PYTHONPATH includes project root
- **Fixture conflicts**: Use unique fixture names
- **Migration issues**: Use `--no-migrations` for faster tests

#### Frontend
- **Timeout errors**: Increase timeout values in test configuration
- **Module not found**: Check import paths and test setup
- **Browser issues**: Use headless mode for CI/CD
- **Memory leaks**: Clean up subscriptions and event listeners

### Debug Commands
```bash
# Backend
python -m pytest --pdb  # Drop into debugger on failure
python -m pytest --lf   # Run last failed tests only

# Frontend
ng test --source-map     # Enable source maps for debugging
npx cypress run --headed # Run Cypress with browser visible
```

## Resources

- [pytest Documentation](https://docs.pytest.org/)
- [Django Testing](https://docs.djangoproject.com/en/stable/topics/testing/)
- [Angular Testing](https://angular.io/guide/testing)
- [Cypress Documentation](https://docs.cypress.io/)
- [Factory Boy](https://factoryboy.readthedocs.io/)
- [Jasmine Documentation](https://jasmine.github.io/)