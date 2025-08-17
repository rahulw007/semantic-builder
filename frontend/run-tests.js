#!/usr/bin/env node
/**
 * Test runner script for the AI Semantic Data Platform frontend.
 * Provides comprehensive test execution with reporting and coverage.
 */

const { execSync, spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

class TestRunner {
  constructor() {
    this.args = this.parseArgs();
    this.results = {
      unit: null,
      e2e: null,
      lint: null,
      build: null
    };
  }

  parseArgs() {
    const args = process.argv.slice(2);
    return {
      unit: args.includes('--unit'),
      e2e: args.includes('--e2e'),
      lint: args.includes('--lint'),
      build: args.includes('--build'),
      coverage: args.includes('--coverage'),
      watch: args.includes('--watch'),
      headless: args.includes('--headless'),
      verbose: args.includes('--verbose'),
      all: !args.some(arg => ['--unit', '--e2e', '--lint', '--build'].includes(arg))
    };
  }

  log(message, type = 'info') {
    const timestamp = new Date().toISOString();
    const prefix = {
      info: '📋',
      success: '✅',
      error: '❌',
      warning: '⚠️',
      running: '🚀'
    }[type] || '📋';
    
    console.log(`${prefix} [${timestamp}] ${message}`);
  }

  async runCommand(command, description, options = {}) {
    this.log(`Running: ${description}`, 'running');
    
    if (this.args.verbose) {
      this.log(`Command: ${command}`, 'info');
    }

    try {
      const output = execSync(command, {
        stdio: this.args.verbose ? 'inherit' : 'pipe',
        encoding: 'utf8',
        ...options
      });
      
      this.log(`Completed: ${description}`, 'success');
      return { success: true, output };
    } catch (error) {
      this.log(`Failed: ${description}`, 'error');
      if (this.args.verbose) {
        console.error(error.stdout || error.message);
      }
      return { success: false, error };
    }
  }

  async checkDependencies() {
    this.log('Checking dependencies...', 'info');
    
    // Check if node_modules exists
    if (!fs.existsSync('node_modules')) {
      this.log('node_modules not found, installing dependencies...', 'warning');
      const install = await this.runCommand('npm install', 'Installing dependencies');
      if (!install.success) {
        throw new Error('Failed to install dependencies');
      }
    }

    // Check Angular CLI
    try {
      await this.runCommand('npx ng version', 'Checking Angular CLI');
    } catch (error) {
      this.log('Angular CLI not found or not working properly', 'error');
      throw error;
    }
  }

  async runUnitTests() {
    this.log('Running unit tests...', 'running');
    
    let command = 'npx ng test';
    
    if (!this.args.watch) {
      command += ' --watch=false --browsers=ChromeHeadless';
    }
    
    if (this.args.coverage) {
      command += ' --code-coverage';
    }

    const result = await this.runCommand(command, 'Unit tests');
    this.results.unit = result.success;
    
    if (result.success && this.args.coverage) {
      this.log('Unit test coverage report generated in coverage/', 'success');
    }
    
    return result.success;
  }

  async runE2ETests() {
    this.log('Running E2E tests...', 'running');
    
    // Start the development server
    this.log('Starting development server...', 'info');
    const serverProcess = spawn('npx', ['ng', 'serve'], {
      stdio: this.args.verbose ? 'inherit' : 'pipe'
    });

    // Wait for server to start
    await new Promise(resolve => setTimeout(resolve, 10000));

    try {
      let command = 'npx cypress run';
      
      if (!this.args.headless) {
        command = 'npx cypress open';
      }

      const result = await this.runCommand(command, 'E2E tests');
      this.results.e2e = result.success;
      
      return result.success;
    } finally {
      // Kill the server process
      serverProcess.kill();
      this.log('Development server stopped', 'info');
    }
  }

  async runLinting() {
    this.log('Running linting checks...', 'running');
    
    const checks = [
      {
        command: 'npx ng lint',
        description: 'ESLint checks'
      },
      {
        command: 'npx prettier --check "src/**/*.{ts,html,scss,json}"',
        description: 'Prettier formatting check'
      }
    ];

    let allPassed = true;
    
    for (const check of checks) {
      const result = await this.runCommand(check.command, check.description);
      if (!result.success) {
        allPassed = false;
      }
    }
    
    this.results.lint = allPassed;
    return allPassed;
  }

  async runBuildTest() {
    this.log('Running build test...', 'running');
    
    const result = await this.runCommand(
      'npx ng build --configuration=production',
      'Production build test'
    );
    
    this.results.build = result.success;
    
    if (result.success) {
      // Check bundle sizes
      const distPath = path.join(process.cwd(), 'dist');
      if (fs.existsSync(distPath)) {
        this.log('Build artifacts created successfully', 'success');
        
        // Analyze bundle sizes
        try {
          const bundleAnalysis = await this.runCommand(
            'npx webpack-bundle-analyzer dist/ai-semantic-data-platform/main*.js --mode=static --report=bundle-report.html --no-open',
            'Bundle analysis'
          );
          
          if (bundleAnalysis.success) {
            this.log('Bundle analysis report generated: bundle-report.html', 'success');
          }
        } catch (error) {
          this.log('Bundle analysis failed (optional)', 'warning');
        }
      }
    }
    
    return result.success;
  }

  async runAccessibilityTests() {
    this.log('Running accessibility tests...', 'running');
    
    try {
      const result = await this.runCommand(
        'npx axe-core --include="src/**/*.html"',
        'Accessibility checks'
      );
      
      return result.success;
    } catch (error) {
      this.log('Accessibility testing tool not available (optional)', 'warning');
      return true; // Don't fail the entire test suite
    }
  }

  async runPerformanceTests() {
    this.log('Running performance tests...', 'running');
    
    try {
      const result = await this.runCommand(
        'npx lighthouse-ci autorun',
        'Lighthouse performance audit'
      );
      
      return result.success;
    } catch (error) {
      this.log('Performance testing tool not available (optional)', 'warning');
      return true; // Don't fail the entire test suite
    }
  }

  printSummary() {
    console.log('\n' + '='.repeat(60));
    console.log('📋 TEST SUMMARY');
    console.log('='.repeat(60));
    
    const tests = [
      { name: 'Unit Tests', result: this.results.unit },
      { name: 'E2E Tests', result: this.results.e2e },
      { name: 'Linting', result: this.results.lint },
      { name: 'Build Test', result: this.results.build }
    ];
    
    tests.forEach(test => {
      if (test.result !== null) {
        const status = test.result ? '✅' : '❌';
        console.log(`${status} ${test.name}`);
      }
    });
    
    const allPassed = Object.values(this.results)
      .filter(result => result !== null)
      .every(result => result === true);
    
    console.log('\n' + (allPassed ? '✅ All tests passed!' : '❌ Some tests failed!'));
    
    if (this.args.coverage) {
      console.log('📊 Coverage reports available in coverage/ directory');
    }
    
    return allPassed;
  }

  async run() {
    try {
      this.log('Starting AI Semantic Data Platform Frontend Test Suite', 'running');
      this.log(`Node.js version: ${process.version}`, 'info');
      this.log(`Working directory: ${process.cwd()}`, 'info');
      
      await this.checkDependencies();
      
      let success = true;
      
      if (this.args.all || this.args.lint) {
        success = await this.runLinting() && success;
      }
      
      if (this.args.all || this.args.build) {
        success = await this.runBuildTest() && success;
      }
      
      if (this.args.all || this.args.unit) {
        success = await this.runUnitTests() && success;
      }
      
      if (this.args.all || this.args.e2e) {
        success = await this.runE2ETests() && success;
      }
      
      // Optional tests (don't affect overall success)
      if (this.args.all) {
        await this.runAccessibilityTests();
        await this.runPerformanceTests();
      }
      
      const allPassed = this.printSummary();
      process.exit(allPassed ? 0 : 1);
      
    } catch (error) {
      this.log(`Test suite failed: ${error.message}`, 'error');
      process.exit(1);
    }
  }
}

// Show usage if no arguments provided
if (process.argv.length === 2) {
  console.log(`
Usage: node run-tests.js [options]

Options:
  --unit        Run unit tests only
  --e2e         Run E2E tests only
  --lint        Run linting checks only
  --build       Run build test only
  --coverage    Generate coverage reports
  --watch       Run tests in watch mode
  --headless    Run E2E tests in headless mode
  --verbose     Show detailed output
  
Examples:
  node run-tests.js                    # Run all tests
  node run-tests.js --unit --coverage  # Run unit tests with coverage
  node run-tests.js --e2e --headless   # Run E2E tests headlessly
  node run-tests.js --lint --build     # Run linting and build tests
`);
  process.exit(0);
}

// Run the test suite
const runner = new TestRunner();
runner.run();