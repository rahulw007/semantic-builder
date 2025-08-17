#!/usr/bin/env python
"""
Test runner script for the AI Semantic Data Platform backend.
Provides comprehensive test execution with reporting and coverage.
"""
import os
import sys
import subprocess
import argparse
from pathlib import Path


def run_command(command, description):
    """Run a command and handle errors."""
    print(f"\n{'='*60}")
    print(f"Running: {description}")
    print(f"Command: {command}")
    print(f"{'='*60}")
    
    result = subprocess.run(command, shell=True, capture_output=True, text=True)
    
    if result.stdout:
        print("STDOUT:")
        print(result.stdout)
    
    if result.stderr:
        print("STDERR:")
        print(result.stderr)
    
    if result.returncode != 0:
        print(f"❌ Failed: {description}")
        return False
    else:
        print(f"✅ Passed: {description}")
        return True


def main():
    parser = argparse.ArgumentParser(description='Run AI Semantic Data Platform tests')
    parser.add_argument('--unit', action='store_true', help='Run unit tests only')
    parser.add_argument('--integration', action='store_true', help='Run integration tests only')
    parser.add_argument('--coverage', action='store_true', help='Generate coverage report')
    parser.add_argument('--verbose', '-v', action='store_true', help='Verbose output')
    parser.add_argument('--parallel', '-p', action='store_true', help='Run tests in parallel')
    parser.add_argument('--markers', '-m', help='Run tests with specific markers')
    parser.add_argument('--pattern', help='Run tests matching pattern')
    
    args = parser.parse_args()
    
    # Set up environment
    os.environ['DJANGO_SETTINGS_MODULE'] = 'semantic_platform.settings'
    
    # Base pytest command
    pytest_cmd = ['pytest']
    
    if args.verbose:
        pytest_cmd.append('-v')
    
    if args.parallel:
        pytest_cmd.extend(['-n', 'auto'])
    
    if args.coverage:
        pytest_cmd.extend(['--cov=.', '--cov-report=html', '--cov-report=term-missing'])
    
    if args.markers:
        pytest_cmd.extend(['-m', args.markers])
    
    if args.pattern:
        pytest_cmd.extend(['-k', args.pattern])
    
    # Determine test scope
    test_paths = []
    
    if args.unit:
        test_paths.extend([
            'catalog/test_*.py',
            'query_engine/test_*.py',
            'ai_service/test_*.py',
            'authentication/test_*.py',
            'monitoring/test_*.py'
        ])
    elif args.integration:
        test_paths.append('tests/integration/')
    else:
        # Run all tests
        test_paths = ['.']
    
    pytest_cmd.extend(test_paths)
    
    # Run tests
    success = True
    
    print("🚀 Starting AI Semantic Data Platform Test Suite")
    print(f"Python version: {sys.version}")
    print(f"Working directory: {os.getcwd()}")
    
    # Check dependencies
    print("\n📋 Checking test dependencies...")
    deps_check = run_command('pip list | grep -E "(pytest|django|factory-boy)"', 
                            "Checking test dependencies")
    
    if not deps_check:
        print("⚠️  Some test dependencies may be missing")
    
    # Run Django checks
    print("\n🔍 Running Django system checks...")
    django_check = run_command('python manage.py check', "Django system check")
    
    if not django_check:
        print("❌ Django system check failed")
        success = False
    
    # Run migrations check
    print("\n📊 Checking database migrations...")
    migration_check = run_command('python manage.py makemigrations --check --dry-run', 
                                 "Migration check")
    
    # Run the actual tests
    print("\n🧪 Running test suite...")
    test_command = ' '.join(pytest_cmd)
    test_result = run_command(test_command, "Test execution")
    
    if not test_result:
        success = False
    
    # Generate additional reports if requested
    if args.coverage and success:
        print("\n📈 Generating coverage report...")
        coverage_report = run_command('coverage html', "Coverage HTML report")
        if coverage_report:
            print("📊 Coverage report generated in htmlcov/index.html")
    
    # Run linting checks
    print("\n🔍 Running code quality checks...")
    
    # Flake8 linting
    flake8_result = run_command('flake8 --max-line-length=100 --exclude=migrations,venv', 
                               "Flake8 linting")
    
    # Black formatting check
    black_result = run_command('black --check --diff .', 
                              "Black formatting check")
    
    # Security check with bandit
    security_result = run_command('bandit -r . -x tests,venv', 
                                 "Security check with bandit")
    
    # Summary
    print(f"\n{'='*60}")
    print("📋 TEST SUMMARY")
    print(f"{'='*60}")
    
    if success:
        print("✅ All tests passed!")
    else:
        print("❌ Some tests failed!")
    
    print(f"Django checks: {'✅' if django_check else '❌'}")
    print(f"Test execution: {'✅' if test_result else '❌'}")
    print(f"Code linting: {'✅' if flake8_result else '❌'}")
    print(f"Code formatting: {'✅' if black_result else '❌'}")
    print(f"Security check: {'✅' if security_result else '❌'}")
    
    if args.coverage:
        print(f"Coverage report: {'✅ Generated' if coverage_report else '❌ Failed'}")
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()