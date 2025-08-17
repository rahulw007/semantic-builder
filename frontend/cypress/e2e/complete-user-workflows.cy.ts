// Complete user workflow end-to-end tests
describe('Complete User Workflows', () => {
  beforeEach(() => {
    cy.clearTestData();
    cy.seedTestData();
  });

  afterEach(() => {
    cy.clearTestData();
  });

  describe('Data Analyst Workflow', () => {
    it('should complete full data exploration and analysis workflow', () => {
      // 1. Login as analyst
      cy.loginAsUser('analyst');
      
      // 2. Explore existing catalog
      cy.navigateToModelExplorer();
      cy.get('[data-testid="catalog-tree"]').should('be.visible');
      
      // 3. Search for revenue-related metrics
      cy.searchCatalog('revenue');
      cy.get('[data-testid="search-results"]').should('contain', 'revenue');
      
      // 4. View metric details
      cy.get('[data-testid="metric-item"]').first().click();
      cy.get('[data-testid="metric-details-panel"]').should('be.visible');
      cy.get('[data-testid="metric-formula"]').should('be.visible');
      cy.get('[data-testid="metric-dimensions"]').should('be.visible');
      
      // 5. Execute natural language query
      cy.navigateToNLQuery();
      cy.executeNaturalLanguageQuery('Show me total revenue by region for the last quarter');
      
      // 6. Verify SQL generation
      cy.verifySQLGeneration(['SELECT', 'SUM', 'revenue', 'region', 'GROUP BY']);
      
      // 7. Verify query results
      cy.verifyQueryResults(['region', 'total_revenue'], 1);
      
      // 8. Export results
      cy.get('[data-testid="export-csv-button"]').click();
      cy.get('[data-testid="download-success"]').should('be.visible');
      
      // 9. Save query for reuse
      cy.get('[data-testid="save-query-button"]').click();
      cy.get('[data-testid="query-name-input"]').type('Revenue by Region Analysis');
      cy.get('[data-testid="confirm-save-button"]').click();
      cy.get('[data-testid="save-success"]').should('contain', 'Query saved successfully');
    });

    it('should create and validate new metrics', () => {
      cy.loginAsUser('analyst');
      
      // 1. Create new metric
      cy.createMetric({
        name: 'customer_lifetime_value',
        description: 'Total value of all customer orders',
        formula: 'SUM(orders.total_amount)',
        dataType: 'number'
      });
      
      // 2. Verify metric appears in catalog
      cy.verifyMetricExists('customer_lifetime_value');
      
      // 3. Test metric in query
      cy.executeNaturalLanguageQuery('Show me customer lifetime value by region');
      cy.verifySQLGeneration(['customer_lifetime_value', 'region']);
      
      // 4. Validate metric calculation
      cy.verifyQueryResults(['region', 'customer_lifetime_value'], 1);
    });

    it('should handle complex multi-metric analysis', () => {
      cy.loginAsUser('analyst');
      
      // Execute complex query with multiple metrics
      cy.executeNaturalLanguageQuery(
        'Compare total revenue, average order value, and customer count by region and month'
      );
      
      // Verify complex SQL generation
      cy.verifySQLGeneration([
        'total_revenue',
        'average_order_value', 
        'customer_count',
        'region',
        'month'
      ]);
      
      // Verify multi-dimensional results
      cy.verifyQueryResults([
        'region', 
        'month', 
        'total_revenue', 
        'average_order_value', 
        'customer_count'
      ], 1);
      
      // Test result filtering
      cy.get('[data-testid="filter-results-button"]').click();
      cy.get('[data-testid="region-filter"]').select('North');
      cy.get('[data-testid="apply-filter-button"]').click();
      
      // Verify filtered results
      cy.get('[data-testid="results-row"]').each(($row) => {
        cy.wrap($row).should('contain', 'North');
      });
    });
  });

  describe('Data Engineer Workflow', () => {
    it('should complete model building and relationship design workflow', () => {
      cy.loginAsUser('admin'); // Admin has model building permissions
      
      // 1. Create source table definition
      cy.navigateToModelBuilder();
      cy.get('[data-testid="source-tables-tab"]').click();
      
      cy.get('[data-testid="add-table-button"]').click();
      cy.fillForm({
        'table-name': 'customer_orders',
        'table-schema': 'analytics',
        'table-database': 'warehouse'
      });
      
      // Add columns
      cy.get('[data-testid="add-column-button"]').click();
      cy.fillForm({
        'column-name': 'customer_id',
        'column-type': 'integer'
      });
      cy.get('[data-testid="primary-key-checkbox"]').check();
      
      cy.get('[data-testid="save-table-button"]').click();
      
      // 2. Create dimensions
      cy.createDimension({
        name: 'customer_segment',
        description: 'Customer segmentation category',
        sourceColumn: 'customers.segment',
        dataType: 'string'
      });
      
      // 3. Create metrics with new dimension
      cy.createMetric({
        name: 'segment_revenue',
        description: 'Revenue by customer segment',
        formula: 'SUM(orders.amount)',
        dataType: 'number'
      });
      
      // 4. Design relationships
      cy.get('[data-testid="relationships-tab"]').click();
      cy.get('[data-testid="add-relationship-button"]').click();
      
      // Use relationship designer
      cy.get('[data-testid="source-table-select"]').select('customers');
      cy.get('[data-testid="target-table-select"]').select('customer_orders');
      cy.get('[data-testid="join-type-select"]').select('one_to_many');
      
      cy.get('[data-testid="source-key-select"]').select('id');
      cy.get('[data-testid="target-key-select"]').select('customer_id');
      
      cy.get('[data-testid="save-relationship-button"]').click();
      
      // 5. Preview and validate model
      cy.get('[data-testid="preview-tab"]').click();
      cy.get('[data-testid="model-diagram"]').should('be.visible');
      cy.get('[data-testid="validate-model-button"]').click();
      
      cy.get('[data-testid="validation-results"]').should('contain', 'Model is valid');
      
      // 6. Test new model with query
      cy.executeNaturalLanguageQuery('Show me segment revenue by customer segment');
      cy.verifyQueryResults(['customer_segment', 'segment_revenue'], 1);
    });

    it('should handle AI-assisted model development', () => {
      cy.loginAsUser('admin');
      
      // 1. Use AI to suggest joins
      cy.navigateToModelBuilder();
      cy.get('[data-testid="relationships-tab"]').click();
      cy.get('[data-testid="ai-suggest-joins-button"]').click();
      
      // Select tables for join analysis
      cy.get('[data-testid="table-selector"]').select(['customers', 'orders', 'products']);
      cy.get('[data-testid="analyze-joins-button"]').click();
      
      // Wait for AI suggestions
      cy.waitForSpinner();
      cy.get('[data-testid="join-suggestions"]').should('be.visible');
      
      // Accept a suggested join
      cy.get('[data-testid="suggestion-item"]').first().within(() => {
        cy.get('[data-testid="accept-suggestion-button"]').click();
      });
      
      // 2. Use AI to generate metric definitions
      cy.get('[data-testid="metrics-tab"]').click();
      cy.get('[data-testid="ai-generate-metric-button"]').click();
      
      cy.get('[data-testid="metric-description-input"]').type(
        'Calculate the average time between customer orders'
      );
      cy.get('[data-testid="generate-button"]').click();
      
      // Wait for AI generation
      cy.waitForSpinner();
      cy.get('[data-testid="generated-metric"]').should('be.visible');
      
      // Review and accept generated metric
      cy.get('[data-testid="metric-name"]').should('contain', 'avg_order_interval');
      cy.get('[data-testid="metric-formula"]').should('contain', 'AVG');
      cy.get('[data-testid="accept-generated-metric"]').click();
      
      // 3. Validate AI-generated code
      cy.get('[data-testid="validate-metric-button"]').click();
      cy.get('[data-testid="validation-success"]').should('be.visible');
    });
  });

  describe('Business User Workflow', () => {
    it('should complete self-service analytics workflow', () => {
      cy.loginAsUser('viewer');
      
      // 1. Discover available data through exploration
      cy.navigateToModelExplorer();
      
      // Browse by category
      cy.get('[data-testid="category-sales"]').click();
      cy.get('[data-testid="metrics-list"]').should('be.visible');
      
      // View metric documentation
      cy.get('[data-testid="metric-revenue"]').click();
      cy.get('[data-testid="metric-description"]').should('be.visible');
      cy.get('[data-testid="business-context"]').should('be.visible');
      
      // 2. Ask business questions in natural language
      cy.navigateToNLQuery();
      
      const businessQuestions = [
        'What are our top performing regions this quarter?',
        'How has customer acquisition changed over time?',
        'Which products have the highest profit margins?'
      ];
      
      businessQuestions.forEach((question, index) => {
        cy.executeNaturalLanguageQuery(question);
        
        // Verify query understanding
        cy.get('[data-testid="query-interpretation"]').should('be.visible');
        cy.get('[data-testid="confidence-score"]').should('contain', '%');
        
        // Verify results make business sense
        cy.verifyQueryResults([], 1); // At least some results
        
        // Save insights
        cy.get('[data-testid="save-insight-button"]').click();
        cy.get('[data-testid="insight-title"]').type(`Business Insight ${index + 1}`);
        cy.get('[data-testid="save-insight-confirm"]').click();
      });
      
      // 3. Create dashboard from insights
      cy.get('[data-testid="create-dashboard-button"]').click();
      cy.get('[data-testid="dashboard-title"]').type('Executive Summary Dashboard');
      
      // Add saved insights to dashboard
      cy.get('[data-testid="add-insight-button"]').click();
      cy.get('[data-testid="insight-selector"]').select('Business Insight 1');
      cy.get('[data-testid="add-to-dashboard"]').click();
      
      cy.get('[data-testid="save-dashboard-button"]').click();
      cy.get('[data-testid="dashboard-success"]').should('be.visible');
    });

    it('should handle conversational query refinement', () => {
      cy.loginAsUser('viewer');
      cy.navigateToNLQuery();
      
      // Initial query
      cy.executeNaturalLanguageQuery('Show me sales data');
      
      // Refine with follow-up questions
      cy.get('[data-testid="follow-up-input"]').type('for the last 6 months');
      cy.get('[data-testid="refine-query-button"]').click();
      
      cy.verifySQLGeneration(['6 months', 'date']);
      
      // Further refinement
      cy.get('[data-testid="follow-up-input"]').clear().type('grouped by product category');
      cy.get('[data-testid="refine-query-button"]').click();
      
      cy.verifySQLGeneration(['product_category', 'GROUP BY']);
      
      // Add filters through conversation
      cy.get('[data-testid="follow-up-input"]').clear().type('only for North region');
      cy.get('[data-testid="refine-query-button"]').click();
      
      cy.verifySQLGeneration(['WHERE', 'region', 'North']);
      
      // Verify final results
      cy.verifyQueryResults(['product_category', 'sales'], 1);
    });
  });

  describe('Cross-Engine Consistency Workflow', () => {
    it('should produce consistent results across different database engines', () => {
      cy.loginAsUser('analyst');
      
      const testQuery = 'Show me total revenue by region';
      const engines = ['sqlite', 'duckdb'];
      const results: any[] = [];
      
      engines.forEach((engine, index) => {
        cy.navigateToNLQuery();
        
        // Select engine
        cy.get('[data-testid="engine-selector"]').select(engine);
        
        // Execute same query
        cy.executeNaturalLanguageQuery(testQuery);
        
        // Capture results for comparison
        cy.get('[data-testid="query-results-table"]').then(($table) => {
          // Store results structure for comparison
          cy.wrap($table.find('[data-testid="results-row"]').length).as(`rowCount${index}`);
          cy.wrap($table.find('[data-testid="results-header"] th').length).as(`colCount${index}`);
        });
        
        // Verify execution success
        cy.get('[data-testid="execution-success"]').should('be.visible');
      });
      
      // Compare results consistency
      cy.get('@rowCount0').then((count0) => {
        cy.get('@rowCount1').then((count1) => {
          expect(count0).to.equal(count1);
        });
      });
      
      cy.get('@colCount0').then((count0) => {
        cy.get('@colCount1').then((count1) => {
          expect(count0).to.equal(count1);
        });
      });
    });
  });

  describe('Performance and Scalability Workflow', () => {
    it('should handle large dataset queries efficiently', () => {
      cy.loginAsUser('analyst');
      
      // Test query performance with large dataset
      cy.measureQueryPerformance(
        'Show me daily sales trends for all products over the last 2 years',
        10000 // 10 second max
      );
      
      // Verify results are paginated for large datasets
      cy.get('[data-testid="pagination-controls"]').should('be.visible');
      cy.get('[data-testid="results-per-page"]').should('contain', '100');
      
      // Test pagination
      cy.get('[data-testid="next-page-button"]').click();
      cy.get('[data-testid="current-page"]').should('contain', '2');
      
      // Test result streaming for very large queries
      cy.executeNaturalLanguageQuery(
        'Export all customer transaction details for the last year'
      );
      
      cy.get('[data-testid="streaming-indicator"]').should('be.visible');
      cy.get('[data-testid="download-progress"]').should('be.visible');
    });

    it('should handle concurrent user scenarios', () => {
      // This would typically be handled by load testing tools
      // but we can simulate some concurrent operations
      
      cy.loginAsUser('analyst');
      
      // Start multiple queries in parallel (simulated)
      const queries = [
        'Show me revenue by region',
        'Show me customer count by month',
        'Show me product performance metrics'
      ];
      
      queries.forEach((query, index) => {
        cy.navigateToNLQuery();
        cy.executeNaturalLanguageQuery(query);
        
        // Verify each query completes successfully
        cy.get('[data-testid="query-results"]').should('be.visible');
        
        // Save results with unique names
        cy.get('[data-testid="save-query-button"]').click();
        cy.get('[data-testid="query-name-input"]').type(`Concurrent Query ${index + 1}`);
        cy.get('[data-testid="confirm-save-button"]').click();
      });
      
      // Verify all queries were saved
      cy.get('[data-testid="saved-queries-list"]').should('contain', 'Concurrent Query 1');
      cy.get('[data-testid="saved-queries-list"]').should('contain', 'Concurrent Query 2');
      cy.get('[data-testid="saved-queries-list"]').should('contain', 'Concurrent Query 3');
    });
  });

  describe('Error Handling and Recovery Workflow', () => {
    it('should gracefully handle and recover from various error scenarios', () => {
      cy.loginAsUser('analyst');
      
      // Test invalid natural language query
      cy.navigateToNLQuery();
      cy.executeNaturalLanguageQuery('asdfghjkl random text that makes no sense');
      
      cy.verifyErrorMessage('Unable to interpret query');
      cy.get('[data-testid="query-suggestions"]').should('be.visible');
      
      // Test recovery with suggested query
      cy.get('[data-testid="suggestion-item"]').first().click();
      cy.get('[data-testid="query-results"]').should('be.visible');
      
      // Test network error simulation
      cy.intercept('POST', '**/query/natural-language/', { forceNetworkError: true });
      cy.executeNaturalLanguageQuery('Show me revenue data');
      
      cy.verifyErrorMessage('Network error');
      cy.get('[data-testid="retry-button"]').should('be.visible');
      
      // Test recovery after network restoration
      cy.intercept('POST', '**/query/natural-language/').as('queryRequest');
      cy.get('[data-testid="retry-button"]').click();
      
      cy.wait('@queryRequest');
      cy.get('[data-testid="query-results"]').should('be.visible');
      
      // Test invalid metric creation
      cy.navigateToModelBuilder();
      cy.get('[data-testid="metrics-tab"]').click();
      
      cy.fillForm({
        'metric-name': 'invalid metric name with spaces and special chars!@#',
        'metric-formula': 'INVALID_FUNCTION(nonexistent.column)'
      });
      
      cy.get('[data-testid="save-metric-button"]').click();
      
      cy.verifyErrorMessage('Invalid metric name');
      cy.verifyErrorMessage('Invalid formula');
      
      // Test correction and successful save
      cy.get('[data-testid="metric-name-input"]').clear().type('valid_metric_name');
      cy.get('[data-testid="metric-formula-input"]').clear().type('SUM(sales.amount)');
      
      cy.get('[data-testid="save-metric-button"]').click();
      cy.get('[data-testid="success-message"]').should('be.visible');
    });
  });
});