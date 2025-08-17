// Custom Cypress commands for the AI Semantic Data Platform

// Authentication commands
Cypress.Commands.add('loginAsUser', (userType: 'admin' | 'analyst' | 'viewer' = 'analyst') => {
  const users = {
    admin: { username: 'admin', password: 'adminpass123' },
    analyst: { username: 'analyst', password: 'analystpass123' },
    viewer: { username: 'viewer', password: 'viewerpass123' }
  };
  
  const user = users[userType];
  
  cy.visit('/login');
  cy.get('[data-testid="username-input"]').type(user.username);
  cy.get('[data-testid="password-input"]').type(user.password);
  cy.get('[data-testid="login-button"]').click();
  
  // Wait for successful login
  cy.url().should('not.include', '/login');
  cy.get('[data-testid="user-menu"]').should('be.visible');
});

// Navigation commands
Cypress.Commands.add('navigateToModelExplorer', () => {
  cy.get('[data-testid="nav-model-explorer"]').click();
  cy.url().should('include', '/model-explorer');
  cy.get('[data-testid="model-explorer-container"]').should('be.visible');
});

Cypress.Commands.add('navigateToModelBuilder', () => {
  cy.get('[data-testid="nav-model-builder"]').click();
  cy.url().should('include', '/model-builder');
  cy.get('[data-testid="model-builder-container"]').should('be.visible');
});

Cypress.Commands.add('navigateToNLQuery', () => {
  cy.get('[data-testid="nav-nl-query"]').click();
  cy.url().should('include', '/natural-language-query');
  cy.get('[data-testid="nl-query-container"]').should('be.visible');
});

// Model management commands
Cypress.Commands.add('createMetric', (metricData: {
  name: string;
  description: string;
  formula: string;
  dataType: string;
}) => {
  cy.navigateToModelBuilder();
  
  // Switch to metrics tab
  cy.get('[data-testid="metrics-tab"]').click();
  
  // Fill metric form
  cy.get('[data-testid="metric-name-input"]').type(metricData.name);
  cy.get('[data-testid="metric-description-input"]').type(metricData.description);
  cy.get('[data-testid="metric-formula-input"]').type(metricData.formula);
  cy.get('[data-testid="metric-data-type-select"]').click();
  cy.get(`[data-testid="data-type-${metricData.dataType}"]`).click();
  
  // Save metric
  cy.get('[data-testid="save-metric-button"]').click();
  
  // Verify success
  cy.get('[data-testid="success-message"]').should('contain', 'Metric created successfully');
});

Cypress.Commands.add('createDimension', (dimensionData: {
  name: string;
  description: string;
  sourceColumn: string;
  dataType: string;
}) => {
  cy.navigateToModelBuilder();
  
  // Switch to dimensions tab
  cy.get('[data-testid="dimensions-tab"]').click();
  
  // Fill dimension form
  cy.get('[data-testid="dimension-name-input"]').type(dimensionData.name);
  cy.get('[data-testid="dimension-description-input"]').type(dimensionData.description);
  cy.get('[data-testid="dimension-source-column-input"]').type(dimensionData.sourceColumn);
  cy.get('[data-testid="dimension-data-type-select"]').click();
  cy.get(`[data-testid="data-type-${dimensionData.dataType}"]`).click();
  
  // Save dimension
  cy.get('[data-testid="save-dimension-button"]').click();
  
  // Verify success
  cy.get('[data-testid="success-message"]').should('contain', 'Dimension created successfully');
});

// Query commands
Cypress.Commands.add('executeNaturalLanguageQuery', (query: string) => {
  cy.navigateToNLQuery();
  
  // Enter query
  cy.get('[data-testid="nl-query-input"]').clear().type(query);
  
  // Execute query
  cy.get('[data-testid="execute-query-button"]').click();
  
  // Wait for results
  cy.waitForSpinner();
  cy.get('[data-testid="query-results"]').should('be.visible');
});

Cypress.Commands.add('verifySQLGeneration', (expectedSQLParts: string[]) => {
  cy.get('[data-testid="sql-preview"]').should('be.visible');
  
  expectedSQLParts.forEach(sqlPart => {
    cy.get('[data-testid="sql-preview"]').should('contain', sqlPart);
  });
});

Cypress.Commands.add('verifyQueryResults', (expectedColumns: string[], minRows: number = 1) => {
  cy.get('[data-testid="query-results-table"]').should('be.visible');
  
  // Verify columns
  expectedColumns.forEach(column => {
    cy.get('[data-testid="results-header"]').should('contain', column);
  });
  
  // Verify minimum number of rows
  cy.get('[data-testid="results-row"]').should('have.length.at.least', minRows);
});

// Search and filter commands
Cypress.Commands.add('searchCatalog', (searchTerm: string) => {
  cy.navigateToModelExplorer();
  
  cy.get('[data-testid="catalog-search-input"]').clear().type(searchTerm);
  cy.get('[data-testid="search-button"]').click();
  
  // Wait for search results
  cy.waitForSpinner();
});

Cypress.Commands.add('filterByType', (entityType: 'metrics' | 'dimensions' | 'tables') => {
  cy.get('[data-testid="filter-dropdown"]').click();
  cy.get(`[data-testid="filter-${entityType}"]`).click();
  
  // Wait for filter to apply
  cy.waitForSpinner();
});

// Validation commands
Cypress.Commands.add('verifyMetricExists', (metricName: string) => {
  cy.navigateToModelExplorer();
  cy.searchCatalog(metricName);
  
  cy.get('[data-testid="search-results"]')
    .should('contain', metricName)
    .and('contain', 'Metric');
});

Cypress.Commands.add('verifyDimensionExists', (dimensionName: string) => {
  cy.navigateToModelExplorer();
  cy.searchCatalog(dimensionName);
  
  cy.get('[data-testid="search-results"]')
    .should('contain', dimensionName)
    .and('contain', 'Dimension');
});

// Error handling commands
Cypress.Commands.add('verifyErrorMessage', (expectedMessage: string) => {
  cy.get('[data-testid="error-message"]')
    .should('be.visible')
    .and('contain', expectedMessage);
});

Cypress.Commands.add('dismissError', () => {
  cy.get('[data-testid="dismiss-error-button"]').click();
  cy.get('[data-testid="error-message"]').should('not.exist');
});

// Performance testing commands
Cypress.Commands.add('measureQueryPerformance', (query: string, maxDuration: number = 5000) => {
  const startTime = Date.now();
  
  cy.executeNaturalLanguageQuery(query);
  
  cy.then(() => {
    const endTime = Date.now();
    const duration = endTime - startTime;
    
    expect(duration).to.be.lessThan(maxDuration);
    cy.log(`Query executed in ${duration}ms`);
  });
});

// Data validation commands
Cypress.Commands.add('verifyDataIntegrity', (tableName: string, expectedRowCount?: number) => {
  cy.apiRequest('GET', `/catalog/source-tables/?name=${tableName}`)
    .then((response) => {
      expect(response.status).to.eq(200);
      expect(response.body).to.have.length.greaterThan(0);
      
      if (expectedRowCount) {
        // This would require additional API endpoint for row counts
        cy.log(`Verified table ${tableName} exists`);
      }
    });
});

// Accessibility commands
Cypress.Commands.add('checkAccessibility', () => {
  // This would integrate with axe-core for accessibility testing
  cy.injectAxe();
  cy.checkA11y();
});

// Visual regression commands
Cypress.Commands.add('compareScreenshot', (name: string) => {
  // This would integrate with visual regression testing tools
  cy.screenshot(name);
  // Additional comparison logic would go here
});

// Type definitions for new commands
declare global {
  namespace Cypress {
    interface Chainable {
      loginAsUser(userType?: 'admin' | 'analyst' | 'viewer'): Chainable<void>;
      navigateToModelExplorer(): Chainable<void>;
      navigateToModelBuilder(): Chainable<void>;
      navigateToNLQuery(): Chainable<void>;
      createMetric(metricData: {
        name: string;
        description: string;
        formula: string;
        dataType: string;
      }): Chainable<void>;
      createDimension(dimensionData: {
        name: string;
        description: string;
        sourceColumn: string;
        dataType: string;
      }): Chainable<void>;
      executeNaturalLanguageQuery(query: string): Chainable<void>;
      verifySQLGeneration(expectedSQLParts: string[]): Chainable<void>;
      verifyQueryResults(expectedColumns: string[], minRows?: number): Chainable<void>;
      searchCatalog(searchTerm: string): Chainable<void>;
      filterByType(entityType: 'metrics' | 'dimensions' | 'tables'): Chainable<void>;
      verifyMetricExists(metricName: string): Chainable<void>;
      verifyDimensionExists(dimensionName: string): Chainable<void>;
      verifyErrorMessage(expectedMessage: string): Chainable<void>;
      dismissError(): Chainable<void>;
      measureQueryPerformance(query: string, maxDuration?: number): Chainable<void>;
      verifyDataIntegrity(tableName: string, expectedRowCount?: number): Chainable<void>;
      checkAccessibility(): Chainable<void>;
      compareScreenshot(name: string): Chainable<void>;
    }
  }
}