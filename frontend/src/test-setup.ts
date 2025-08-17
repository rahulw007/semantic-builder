// Test setup for Angular unit tests
import 'zone.js';
import 'zone.js/testing';
import { getTestBed } from '@angular/core/testing';
import {
  BrowserDynamicTestingModule,
  platformBrowserDynamicTesting
} from '@angular/platform-browser-dynamic/testing';

// Initialize the Angular testing environment
getTestBed().initTestEnvironment(
  BrowserDynamicTestingModule,
  platformBrowserDynamicTesting()
);

// Global test utilities
declare global {
  namespace jasmine {
    interface Matchers<T> {
      toHaveBeenCalledOnceWith(...args: any[]): boolean;
    }
  }
}

// Custom matchers
beforeEach(() => {
  jasmine.addMatchers({
    toHaveBeenCalledOnceWith: () => ({
      compare: (actual: jasmine.Spy, ...expectedArgs: any[]) => {
        const calls = actual.calls.all();
        const result = {
          pass: calls.length === 1 && 
                jasmine.matchersUtil.equals(calls[0].args, expectedArgs),
          message: ''
        };
        
        if (result.pass) {
          result.message = `Expected spy not to have been called once with ${jasmine.pp(expectedArgs)}`;
        } else {
          result.message = `Expected spy to have been called once with ${jasmine.pp(expectedArgs)}, but it was called ${calls.length} times`;
        }
        
        return result;
      }
    })
  });
});

// Mock localStorage for tests
const localStorageMock = (() => {
  let store: { [key: string]: string } = {};

  return {
    getItem: (key: string) => store[key] || null,
    setItem: (key: string, value: string) => {
      store[key] = value.toString();
    },
    removeItem: (key: string) => {
      delete store[key];
    },
    clear: () => {
      store = {};
    },
    length: Object.keys(store).length,
    key: (index: number) => Object.keys(store)[index] || null
  };
})();

Object.defineProperty(window, 'localStorage', {
  value: localStorageMock
});

// Mock sessionStorage for tests
const sessionStorageMock = (() => {
  let store: { [key: string]: string } = {};

  return {
    getItem: (key: string) => store[key] || null,
    setItem: (key: string, value: string) => {
      store[key] = value.toString();
    },
    removeItem: (key: string) => {
      delete store[key];
    },
    clear: () => {
      store = {};
    },
    length: Object.keys(store).length,
    key: (index: number) => Object.keys(store)[index] || null
  };
})();

Object.defineProperty(window, 'sessionStorage', {
  value: sessionStorageMock
});

// Mock console methods for cleaner test output
const originalConsole = { ...console };

beforeEach(() => {
  spyOn(console, 'log').and.stub();
  spyOn(console, 'warn').and.stub();
  spyOn(console, 'error').and.stub();
});

afterEach(() => {
  // Reset console spies
  (console.log as jasmine.Spy).calls.reset();
  (console.warn as jasmine.Spy).calls.reset();
  (console.error as jasmine.Spy).calls.reset();
});

// Global test data factories
export const TestDataFactory = {
  createMockUser: () => ({
    id: '1',
    username: 'testuser',
    email: 'test@example.com',
    firstName: 'Test',
    lastName: 'User',
    roles: ['analyst'],
    permissions: ['read_catalog', 'execute_query']
  }),

  createMockMetric: () => ({
    id: '1',
    name: 'test_metric',
    description: 'Test metric',
    formula: 'SUM(sales.amount)',
    dataType: 'number' as const,
    dimensions: ['date', 'region'],
    owner: 'test-team',
    tags: ['test'],
    createdAt: new Date(),
    updatedAt: new Date()
  }),

  createMockDimension: () => ({
    id: '1',
    name: 'test_dimension',
    description: 'Test dimension',
    dataType: 'string' as const,
    sourceColumn: 'sales.region',
    hierarchyLevel: 1,
    createdAt: new Date(),
    updatedAt: new Date()
  }),

  createMockQueryResult: () => ({
    data: [
      { region: 'North', revenue: 100000 },
      { region: 'South', revenue: 150000 }
    ],
    metadata: {
      columns: ['region', 'revenue'],
      rowCount: 2,
      executionTime: 1.5
    },
    sql: 'SELECT region, SUM(amount) as revenue FROM sales GROUP BY region',
    executionStats: {
      duration: 1.5,
      rowsProcessed: 1000,
      bytesProcessed: 50000
    }
  })
};

// Test utilities
export const TestUtils = {
  // Trigger change detection and wait for async operations
  async detectChangesAsync(fixture: any): Promise<void> {
    fixture.detectChanges();
    await fixture.whenStable();
  },

  // Create a mock HTTP response
  createMockHttpResponse: (data: any, status = 200) => ({
    status,
    data,
    headers: {},
    config: {},
    statusText: status === 200 ? 'OK' : 'Error'
  }),

  // Wait for a specified amount of time
  wait: (ms: number) => new Promise(resolve => setTimeout(resolve, ms)),

  // Get element by test id
  getByTestId: (fixture: any, testId: string) => 
    fixture.nativeElement.querySelector(`[data-testid="${testId}"]`),

  // Trigger input event
  triggerInputEvent: (element: HTMLInputElement, value: string) => {
    element.value = value;
    element.dispatchEvent(new Event('input'));
  },

  // Trigger click event
  triggerClickEvent: (element: HTMLElement) => {
    element.click();
    element.dispatchEvent(new Event('click'));
  }
};