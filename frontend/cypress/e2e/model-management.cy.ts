// Model management end-to-end tests
describe('Model Management', () => {
  beforeEach(() => {
    cy.clearTestData();
    cy.seedTestData();
    cy.loginAsUser('admin');
  });

  describe('Metric Management', () => {
    it('should create, edit, and delete metrics', () => {
      // Create new metric
      cy.createMetric({
        name: 'profit_margin',
        description: 'Profit margin percentage calculation',
        formula: '(revenue - cost) / revenue * 100',
        dataType: 'number'
      });

      // Verify metric appears in explorer
      cy.verifyMetricExists('profit_margin');

      // Edit metric
      cy.navigateToModelExplorer();
      cy.searchCatalog('profit_margin');
      cy.get('[data-testid="metric-item"]').first().click();
      cy.get('[data-testid="edit-metric-button"]').click();

      // Update description
      cy.get('[data-testid="metric-description-input"]')
        .clear()
        .type('Updated profit margin calculation with better accuracy');
      
      cy.get('[data-testid="save-changes-button"]').click();
      cy.get('[data-testid="success-message"]').should('contain', 'Metric updated');

      // Verify changes
      cy.get('[data-testid="metric-description"]')
        .should('contain', 'Updated profit margin calculation');

      // Delete metric
      cy.get('[data-testid="delete-metric-button"]').click();
      cy.get('[data-testid="confirm-delete-button"]').click();
      cy.get('[data-testid="success-message"]').should('contain', 'Metric deleted');

      // Verify deletion
      cy.searchCatalog('profit_margin');
      cy.get('[data-testid="no-results-message"]').should('be.visible');
    });

    it('should validate metric formulas', () => {
      cy.navigateToModelBuilder();
      cy.get('[data-testid="metrics-tab"]').click();

      // Test invalid formula
      cy.fillForm({
        'metric-name': 'test_metric',
        'metric-formula': 'INVALID_FUNCTION(unknown.column)'
      });

      cy.get('[data-testid="validate-formula-button"]').click();
      cy.get('[data-testid="validation-error"]').should('contain', 'Invalid function');

      // Test valid formula
      cy.get('[data-testid="metric-formula-input"]')
        .clear()
        .type('SUM(sales.amount)');
      
      cy.get('[data-testid="validate-formula-button"]').click();
      cy.get('[data-testid="validation-success"]').should('be.visible');

      // Test formula with dependencies
      cy.get('[data-testid="metric-formula-input"]')
        .clear()
        .type('total_revenue / customer_count');
      
      cy.get('[data-testid="validate-formula-button"]').click();
      cy.get('[data-testid="dependency-warning"]')
        .should('contain', 'Depends on: total_revenue, customer_count');
    });

    it('should handle metric versioning', () => {
      // Create initial metric version
      cy.createMetric({
        name: 'customer_satisfaction',
        description: 'Customer satisfaction score',
        formula: 'AVG(reviews.rating)',
        dataType: 'number'
      });

      // Update metric (creates new version)
      cy.navigateToModelExplorer();
      cy.searchCatalog('customer_satisfaction');
      cy.get('[data-testid="metric-item"]').first().click();
      cy.get('[data-testid="edit-metric-button"]').click();

      cy.get('[data-testid="metric-formula-input"]')
        .clear()
        .type('(SUM(reviews.rating * reviews.weight) / SUM(reviews.weight))');
      
      cy.get('[data-testid="version-comment-input"]')
        .type('Updated to use weighted average');
      
      cy.get('[data-testid="save-as-new-version-button"]').click();

      // Verify version history
      cy.get('[data-testid="version-history-button"]').click();
      cy.get('[data-testid="version-list"]').should('contain', 'v1.0');
      cy.get('[data-testid="version-list"]').should('contain', 'v2.0');

      // Compare versions
      cy.get('[data-testid="compare-versions-button"]').click();
      cy.get('[data-testid="version-diff"]').should('be.visible');
      cy.get('[data-testid="formula-change"]').should('contain', 'weighted average');

      // Rollback to previous version
      cy.get('[data-testid="rollback-to-v1"]').click();
      cy.get('[data-testid="confirm-rollback"]').click();
      
      cy.get('[data-testid="current-version"]').should('contain', 'v3.0 (rollback to v1.0)');
    });
  });

  describe('Dimension Management', () => {
    it('should create hierarchical dimensions', () => {
      // Create parent dimension
      cy.createDimension({
        name: 'geography_country',
        description: 'Country level geography',
        sourceColumn: 'locations.country',
        dataType: 'string'
      });

      // Create child dimension
      cy.createDimension({
        name: 'geography_state',
        description: 'State level geography',
        sourceColumn: 'locations.state',
        dataType: 'string'
      });

      // Set up hierarchy
      cy.navigateToModelBuilder();
      cy.get('[data-testid="dimensions-tab"]').click();
      cy.get('[data-testid="manage-hierarchies-button"]').click();

      cy.get('[data-testid="create-hierarchy-button"]').click();
      cy.fillForm({
        'hierarchy-name': 'geographic_hierarchy',
        'hierarchy-description': 'Geographic drill-down hierarchy'
      });

      // Add levels to hierarchy
      cy.get('[data-testid="add-level-button"]').click();
      cy.get('[data-testid="level-dimension-select"]').select('geography_country');
      cy.get('[data-testid="level-order-input"]').type('1');

      cy.get('[data-testid="add-level-button"]').click();
      cy.get('[data-testid="level-dimension-select"]').select('geography_state');
      cy.get('[data-testid="level-order-input"]').type('2');

      cy.get('[data-testid="save-hierarchy-button"]').click();

      // Test hierarchy in query
      cy.executeNaturalLanguageQuery('Show me sales by country and state');
      cy.get('[data-testid="hierarchy-drill-down"]').should('be.visible');
      
      // Test drill-down functionality
      cy.get('[data-testid="country-row"]').first().click();
      cy.get('[data-testid="state-breakdown"]').should('be.visible');
    });

    it('should validate dimension source columns', () => {
      cy.navigateToModelBuilder();
      cy.get('[data-testid="dimensions-tab"]').click();

      // Test invalid source column
      cy.fillForm({
        'dimension-name': 'invalid_dimension',
        'dimension-source-column': 'nonexistent.table.column'
      });

      cy.get('[data-testid="validate-source-button"]').click();
      cy.get('[data-testid="validation-error"]')
        .should('contain', 'Source column not found');

      // Test valid source column
      cy.get('[data-testid="dimension-source-column-input"]')
        .clear()
        .type('sales.region');
      
      cy.get('[data-testid="validate-source-button"]').click();
      cy.get('[data-testid="validation-success"]').should('be.visible');

      // Test column data type compatibility
      cy.get('[data-testid="dimension-data-type-select"]').select('date');
      cy.get('[data-testid="validate-source-button"]').click();
      cy.get('[data-testid="validation-warning"]')
        .should('contain', 'Data type mismatch');
    });
  });

  describe('Relationship Management', () => {
    it('should create and validate table relationships', () => {
      cy.navigateToModelBuilder();
      cy.get('[data-testid="relationships-tab"]').click();

      // Create one-to-many relationship
      cy.get('[data-testid="add-relationship-button"]').click();
      
      cy.fillForm({
        'relationship-name': 'customer_orders_relationship',
        'relationship-description': 'Customers to their orders'
      });

      cy.get('[data-testid="source-table-select"]').select('customers');
      cy.get('[data-testid="target-table-select"]').select('orders');
      cy.get('[data-testid="relationship-type-select"]').select('one_to_many');

      // Define join keys
      cy.get('[data-testid="add-join-key-button"]').click();
      cy.get('[data-testid="source-key-select"]').select('id');
      cy.get('[data-testid="target-key-select"]').select('customer_id');

      cy.get('[data-testid="save-relationship-button"]').click();

      // Validate relationship
      cy.get('[data-testid="validate-relationship-button"]').click();
      cy.get('[data-testid="validation-results"]').should('contain', 'Relationship is valid');

      // Test relationship in visual designer
      cy.get('[data-testid="visual-designer-button"]').click();
      cy.get('[data-testid="relationship-diagram"]').should('be.visible');
      
      // Verify relationship appears in diagram
      cy.get('[data-testid="relationship-line"]').should('be.visible');
      cy.get('[data-testid="relationship-label"]').should('contain', 'one_to_many');
    });

    it('should detect and suggest relationships using AI', () => {
      cy.navigateToModelBuilder();
      cy.get('[data-testid="relationships-tab"]').click();

      // Use AI to analyze potential relationships
      cy.get('[data-testid="ai-analyze-button"]').click();
      
      cy.get('[data-testid="table-selector"]').select(['customers', 'orders', 'products']);
      cy.get('[data-testid="start-analysis-button"]').click();

      // Wait for AI analysis
      cy.waitForSpinner();
      cy.get('[data-testid="ai-suggestions"]').should('be.visible');

      // Review suggestions
      cy.get('[data-testid="suggestion-item"]').should('have.length.at.least', 1);
      
      cy.get('[data-testid="suggestion-item"]').first().within(() => {
        cy.get('[data-testid="confidence-score"]').should('be.visible');
        cy.get('[data-testid="reasoning"]').should('be.visible');
        cy.get('[data-testid="preview-join"]').click();
      });

      // Preview suggested join
      cy.get('[data-testid="join-preview"]').should('be.visible');
      cy.get('[data-testid="sample-results"]').should('be.visible');

      // Accept suggestion
      cy.get('[data-testid="accept-suggestion-button"]').click();
      cy.get('[data-testid="relationship-created"]').should('be.visible');
    });

    it('should handle complex many-to-many relationships', () => {
      cy.navigateToModelBuilder();
      cy.get('[data-testid="relationships-tab"]').click();

      // Create many-to-many relationship through junction table
      cy.get('[data-testid="add-relationship-button"]').click();
      
      cy.get('[data-testid="relationship-type-select"]').select('many_to_many');
      cy.get('[data-testid="source-table-select"]').select('products');
      cy.get('[data-testid="target-table-select"]').select('categories');
      cy.get('[data-testid="junction-table-select"]').select('product_categories');

      // Define junction table keys
      cy.get('[data-testid="source-junction-key"]').select('product_id');
      cy.get('[data-testid="target-junction-key']').select('category_id');

      cy.get('[data-testid="save-relationship-button"]').click();

      // Test many-to-many in query
      cy.executeNaturalLanguageQuery('Show me products and their categories');
      
      // Verify proper join handling
      cy.verifySQLGeneration(['JOIN', 'product_categories', 'products', 'categories']);
      cy.verifyQueryResults(['product_name', 'category_name'], 1);
    });
  });

  describe('Model Validation and Testing', () => {
    it('should perform comprehensive model validation', () => {
      cy.navigateToModelBuilder();
      cy.get('[data-testid="validation-tab"]').click();

      // Run full model validation
      cy.get('[data-testid="validate-all-button"]').click();
      cy.waitForSpinner();

      // Check validation results
      cy.get('[data-testid="validation-summary"]').should('be.visible');
      
      // Metrics validation
      cy.get('[data-testid="metrics-validation"]').within(() => {
        cy.get('[data-testid="total-metrics"]').should('contain', 'Total: ');
        cy.get('[data-testid="valid-metrics"]').should('contain', 'Valid: ');
        cy.get('[data-testid="invalid-metrics"]').should('contain', 'Invalid: ');
      });

      // Dimensions validation
      cy.get('[data-testid="dimensions-validation"]').within(() => {
        cy.get('[data-testid="total-dimensions"]').should('contain', 'Total: ');
        cy.get('[data-testid="valid-dimensions"]').should('contain', 'Valid: ');
      });

      // Relationships validation
      cy.get('[data-testid="relationships-validation"]').within(() => {
        cy.get('[data-testid="total-relationships"]').should('contain', 'Total: ');
        cy.get('[data-testid="valid-relationships"]').should('contain', 'Valid: ');
      });

      // View detailed validation report
      cy.get('[data-testid="detailed-report-button"]').click();
      cy.get('[data-testid="validation-details"]').should('be.visible');

      // Fix validation issues if any
      cy.get('[data-testid="validation-issue"]').then(($issues) => {
        if ($issues.length > 0) {
          cy.wrap($issues).first().within(() => {
            cy.get('[data-testid="fix-issue-button"]').click();
          });
          
          // Auto-fix should resolve the issue
          cy.get('[data-testid="issue-resolved"]').should('be.visible');
        }
      });
    });

    it('should test model performance with sample queries', () => {
      cy.navigateToModelBuilder();
      cy.get('[data-testid="testing-tab"]').click();

      // Generate test queries
      cy.get('[data-testid="generate-test-queries-button"]').click();
      cy.waitForSpinner();

      cy.get('[data-testid="test-queries-list"]').should('be.visible');
      cy.get('[data-testid="test-query-item"]').should('have.length.at.least', 3);

      // Run performance tests
      cy.get('[data-testid="run-performance-tests-button"]').click();
      cy.waitForSpinner();

      // Check performance results
      cy.get('[data-testid="performance-results"]').should('be.visible');
      
      cy.get('[data-testid="test-query-item"]').each(($query) => {
        cy.wrap($query).within(() => {
          cy.get('[data-testid="execution-time"]').should('be.visible');
          cy.get('[data-testid="result-count"]').should('be.visible');
          cy.get('[data-testid="performance-status"]').should('be.visible');
        });
      });

      // Identify slow queries
      cy.get('[data-testid="slow-queries"]').then(($slowQueries) => {
        if ($slowQueries.length > 0) {
          cy.get('[data-testid="optimization-suggestions"]').should('be.visible');
          
          cy.get('[data-testid="suggestion-item"]').first().within(() => {
            cy.get('[data-testid="apply-optimization"]').click();
          });
          
          // Re-run test to verify improvement
          cy.get('[data-testid="rerun-test-button"]').click();
          cy.waitForSpinner();
        }
      });
    });

    it('should handle model deployment and rollback', () => {
      cy.navigateToModelBuilder();
      cy.get('[data-testid="deployment-tab"]').click();

      // Review changes before deployment
      cy.get('[data-testid="review-changes-button"]').click();
      cy.get('[data-testid="changes-summary"]').should('be.visible');

      // Deploy to staging
      cy.get('[data-testid="deploy-to-staging-button"]').click();
      cy.get('[data-testid="deployment-confirmation"]').should('be.visible');
      cy.get('[data-testid="confirm-deployment"]').click();

      // Monitor deployment progress
      cy.get('[data-testid="deployment-progress"]').should('be.visible');
      cy.waitForSpinner();

      cy.get('[data-testid="deployment-success"]').should('be.visible');

      // Test in staging environment
      cy.get('[data-testid="test-in-staging-button"]').click();
      cy.executeNaturalLanguageQuery('Show me revenue by region');
      cy.get('[data-testid="staging-results"]').should('be.visible');

      // Deploy to production
      cy.get('[data-testid="deploy-to-production-button"]').click();
      cy.get('[data-testid="production-deployment-warning"]').should('be.visible');
      cy.get('[data-testid="confirm-production-deployment"]').click();

      cy.waitForSpinner();
      cy.get('[data-testid="production-deployment-success"]').should('be.visible');

      // Simulate issue requiring rollback
      cy.get('[data-testid="simulate-issue-button"]').click(); // Test helper
      cy.get('[data-testid="deployment-alert"]').should('be.visible');

      // Perform rollback
      cy.get('[data-testid="rollback-button"]').click();
      cy.get('[data-testid="rollback-confirmation"]').should('be.visible');
      cy.get('[data-testid="confirm-rollback"]').click();

      cy.waitForSpinner();
      cy.get('[data-testid="rollback-success"]').should('be.visible');

      // Verify rollback worked
      cy.executeNaturalLanguageQuery('Show me revenue by region');
      cy.get('[data-testid="query-results"]').should('be.visible');
    });
  });

  describe('Model Documentation and Governance', () => {
    it('should manage model documentation and lineage', () => {
      // Create metric with comprehensive documentation
      cy.navigateToModelBuilder();
      cy.get('[data-testid="metrics-tab"]').click();

      cy.fillForm({
        'metric-name': 'documented_metric',
        'metric-description': 'Well documented metric for testing',
        'metric-formula': 'SUM(sales.amount)',
        'business-context': 'Used for executive reporting and KPI tracking',
        'calculation-logic': 'Sums all sales amounts excluding returns and refunds',
        'data-sources': 'sales table from warehouse database',
        'update-frequency': 'Daily at 6 AM UTC',
        'owner': 'Analytics Team',
        'stakeholders': 'Finance, Sales, Executive teams'
      });

      cy.get('[data-testid="save-metric-button"]').click();

      // Add data lineage information
      cy.get('[data-testid="lineage-tab"]').click();
      cy.get('[data-testid="add-upstream-dependency"]').click();
      
      cy.fillForm({
        'dependency-type': 'table',
        'dependency-name': 'raw_sales',
        'dependency-description': 'Raw sales data from CRM system'
      });

      cy.get('[data-testid="save-lineage-button"]').click();

      // View lineage diagram
      cy.get('[data-testid="view-lineage-diagram"]').click();
      cy.get('[data-testid="lineage-graph"]').should('be.visible');
      cy.get('[data-testid="upstream-node"]').should('contain', 'raw_sales');
      cy.get('[data-testid="current-node"]').should('contain', 'documented_metric');

      // Add impact analysis
      cy.get('[data-testid="impact-analysis-button"]').click();
      cy.get('[data-testid="downstream-dependencies"]').should('be.visible');
    });

    it('should handle approval workflows for model changes', () => {
      cy.navigateToModelBuilder();
      cy.get('[data-testid="governance-tab"]').click();

      // Configure approval workflow
      cy.get('[data-testid="configure-workflow-button"]').click();
      
      cy.fillForm({
        'approval-required': 'true',
        'approver-role': 'Data Steward',
        'auto-approve-minor': 'true',
        'require-testing': 'true'
      });

      cy.get('[data-testid="save-workflow-config"]').click();

      // Create metric requiring approval
      cy.get('[data-testid="metrics-tab"]').click();
      cy.createMetric({
        name: 'critical_business_metric',
        description: 'Critical metric requiring approval',
        formula: 'SUM(revenue.amount) / COUNT(DISTINCT customers.id)',
        dataType: 'number'
      });

      // Submit for approval
      cy.get('[data-testid="submit-for-approval-button"]').click();
      cy.get('[data-testid="approval-request-form"]').should('be.visible');
      
      cy.fillForm({
        'change-reason': 'New business requirement for customer revenue analysis',
        'impact-assessment': 'Low risk - new metric, no existing dependencies',
        'testing-completed': 'true'
      });

      cy.get('[data-testid="submit-approval-request"]').click();
      cy.get('[data-testid="approval-submitted"]').should('be.visible');

      // Simulate approval process (would normally be done by different user)
      cy.loginAsUser('admin'); // Switch to approver role
      
      cy.get('[data-testid="pending-approvals"]').click();
      cy.get('[data-testid="approval-item"]').first().within(() => {
        cy.get('[data-testid="review-button"]').click();
      });

      cy.get('[data-testid="approval-details"]').should('be.visible');
      cy.get('[data-testid="approve-button"]').click();
      
      cy.fillForm({
        'approval-comments': 'Approved - meets business requirements and testing standards'
      });
      
      cy.get('[data-testid="confirm-approval"]').click();
      cy.get('[data-testid="approval-confirmed"]').should('be.visible');

      // Verify metric is now active
      cy.verifyMetricExists('critical_business_metric');
    });
  });
});