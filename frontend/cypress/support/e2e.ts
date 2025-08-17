// Cypress E2E support file
import './commands';
import '@cypress/code-coverage/support';

// Global configuration
Cypress.on('uncaught:exception', (err, runnable) => {
  // Prevent Cypress from failing on uncaught exceptions
  // Return false to prevent the error from failing the test
  if (err.message.includes('ResizeObserver loop limit exceeded')) {
    return false;
  }
  return true;
});

// Custom commands for authentication
Cypress.Commands.add('login', (username: string = 'testuser', password: string = 'testpass123') => {
  cy.request({
    method: 'POST',
    url: `${Cypress.env('apiUrl')}/auth/login/`,
    body: {
      username,
      password
    }
  }).then((response) => {
    window.localStorage.setItem('token', response.body.token);
    window.localStorage.setItem('user', JSON.stringify(response.body.user));
  });
});

Cypress.Commands.add('logout', () => {
  window.localStorage.removeItem('token');
  window.localStorage.removeItem('user');
});

// Custom commands for API interactions
Cypress.Commands.add('apiRequest', (method: string, endpoint: string, body?: any) => {
  const token = window.localStorage.getItem('token');
  
  return cy.request({
    method,
    url: `${Cypress.env('apiUrl')}${endpoint}`,
    body,
    headers: token ? { Authorization: `Token ${token}` } : {}
  });
});

// Custom commands for database operations
Cypress.Commands.add('seedTestData', () => {
  cy.task('seedDatabase');
});

Cypress.Commands.add('clearTestData', () => {
  cy.task('clearDatabase');
});

// Custom commands for UI interactions
Cypress.Commands.add('getByTestId', (testId: string) => {
  return cy.get(`[data-testid="${testId}"]`);
});

Cypress.Commands.add('waitForSpinner', () => {
  cy.get('.mat-spinner', { timeout: 1000 }).should('not.exist');
});

Cypress.Commands.add('fillForm', (formData: Record<string, string>) => {
  Object.entries(formData).forEach(([field, value]) => {
    cy.get(`[data-testid="${field}"]`).clear().type(value);
  });
});

// Type definitions for custom commands
declare global {
  namespace Cypress {
    interface Chainable {
      login(username?: string, password?: string): Chainable<void>;
      logout(): Chainable<void>;
      apiRequest(method: string, endpoint: string, body?: any): Chainable<any>;
      seedTestData(): Chainable<void>;
      clearTestData(): Chainable<void>;
      getByTestId(testId: string): Chainable<JQuery<HTMLElement>>;
      waitForSpinner(): Chainable<void>;
      fillForm(formData: Record<string, string>): Chainable<void>;
    }
  }
}