import { Component, Input, OnInit, OnChanges, SimpleChanges } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTabsModule } from '@angular/material/tabs';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatChipsModule } from '@angular/material/chips';
import { MatDividerModule } from '@angular/material/divider';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';

import { MetricDefinition, DimensionDefinition, SourceTable, DataType } from '@app/shared/interfaces';

interface PreviewData {
  sql?: string;
  sampleResults?: any[];
  validationStatus?: {
    isValid: boolean;
    errors: string[];
    warnings: string[];
  };
}

@Component({
  selector: 'app-model-preview',
  standalone: true,
  imports: [
    CommonModule,
    MatCardModule,
    MatButtonModule,
    MatIconModule,
    MatTabsModule,
    MatExpansionModule,
    MatChipsModule,
    MatDividerModule,
    MatProgressSpinnerModule
  ],
  templateUrl: './model-preview.component.html',
  styleUrls: ['./model-preview.component.scss']
})
export class ModelPreviewComponent implements OnInit, OnChanges {
  @Input() metric: Partial<MetricDefinition> | null = null;
  @Input() dimension: Partial<DimensionDefinition> | null = null;
  @Input() tables: SourceTable[] = [];

  previewData: PreviewData = {};
  isGeneratingPreview = false;
  selectedTabIndex = 0;

  ngOnInit(): void {
    this.generatePreview();
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['metric'] || changes['dimension']) {
      this.generatePreview();
    }
  }

  private generatePreview(): void {
    if (!this.metric && !this.dimension) {
      this.previewData = {};
      return;
    }

    this.isGeneratingPreview = true;
    
    // Simulate preview generation
    setTimeout(() => {
      if (this.metric) {
        this.generateMetricPreview();
      } else if (this.dimension) {
        this.generateDimensionPreview();
      }
      this.isGeneratingPreview = false;
    }, 1000);
  }

  private generateMetricPreview(): void {
    if (!this.metric) return;

    // Generate SQL preview
    const sql = this.generateMetricSQL(this.metric);
    
    // Generate sample results
    const sampleResults = this.generateSampleResults(this.metric);
    
    // Validate metric
    const validationStatus = this.validateMetric(this.metric);

    this.previewData = {
      sql,
      sampleResults,
      validationStatus
    };
  }

  private generateDimensionPreview(): void {
    if (!this.dimension) return;

    // Generate SQL preview
    const sql = this.generateDimensionSQL(this.dimension);
    
    // Generate sample results
    const sampleResults = this.generateDimensionSampleResults(this.dimension);
    
    // Validate dimension
    const validationStatus = this.validateDimension(this.dimension);

    this.previewData = {
      sql,
      sampleResults,
      validationStatus
    };
  }

  private generateMetricSQL(metric: Partial<MetricDefinition>): string {
    if (!metric.formula) return '';

    // Simple SQL generation for preview
    const baseSQL = `-- Generated SQL for metric: ${metric.name || 'Unnamed Metric'}
SELECT 
  ${metric.formula} as ${metric.name || 'metric_value'}`;

    // Add dimensions if specified
    if (metric.dimensions && metric.dimensions.length > 0) {
      const dimensionColumns = metric.dimensions.join(', ');
      return `${baseSQL},
  ${dimensionColumns}
FROM source_table
GROUP BY ${dimensionColumns}
ORDER BY ${metric.name || 'metric_value'} DESC;`;
    }

    return `${baseSQL}
FROM source_table;`;
  }

  private generateDimensionSQL(dimension: Partial<DimensionDefinition>): string {
    if (!dimension.sourceColumn) return '';

    return `-- Generated SQL for dimension: ${dimension.name || 'Unnamed Dimension'}
SELECT DISTINCT
  ${dimension.sourceColumn.column} as ${dimension.name || 'dimension_value'}
FROM ${dimension.sourceColumn.table}
WHERE ${dimension.sourceColumn.column} IS NOT NULL
ORDER BY ${dimension.name || 'dimension_value'};`;
  }

  private generateSampleResults(metric: Partial<MetricDefinition>): any[] {
    if (!metric.name) return [];

    // Generate mock sample data
    const sampleData = [];
    const metricName = metric.name.toLowerCase().replace(/\s+/g, '_');
    
    for (let i = 0; i < 5; i++) {
      const row: any = {};
      
      // Add metric value
      row[metricName] = this.generateMockValue(metric.dataType || DataType.FLOAT);
      
      // Add dimension values if specified
      if (metric.dimensions && metric.dimensions.length > 0) {
        metric.dimensions.forEach(dim => {
          row[dim.toLowerCase().replace(/\s+/g, '_')] = this.generateMockDimensionValue(dim);
        });
      }
      
      sampleData.push(row);
    }
    
    return sampleData;
  }

  private generateDimensionSampleResults(dimension: Partial<DimensionDefinition>): any[] {
    if (!dimension.name) return [];

    const sampleData = [];
    const dimensionName = dimension.name.toLowerCase().replace(/\s+/g, '_');
    
    for (let i = 0; i < 10; i++) {
      sampleData.push({
        [dimensionName]: this.generateMockDimensionValue(dimension.name)
      });
    }
    
    return sampleData;
  }

  private generateMockValue(dataType: DataType): any {
    switch (dataType) {
      case DataType.INTEGER:
        return Math.floor(Math.random() * 1000) + 1;
      case DataType.FLOAT:
        return Math.round((Math.random() * 1000 + 1) * 100) / 100;
      case DataType.STRING:
        return `Sample ${Math.floor(Math.random() * 100)}`;
      case DataType.BOOLEAN:
        return Math.random() > 0.5;
      case DataType.DATE:
        return new Date(2024, Math.floor(Math.random() * 12), Math.floor(Math.random() * 28) + 1).toISOString().split('T')[0];
      default:
        return Math.floor(Math.random() * 1000);
    }
  }

  private generateMockDimensionValue(dimensionName: string): string {
    const mockValues: { [key: string]: string[] } = {
      'region': ['North', 'South', 'East', 'West', 'Central'],
      'category': ['Electronics', 'Clothing', 'Books', 'Home', 'Sports'],
      'status': ['Active', 'Inactive', 'Pending', 'Completed'],
      'type': ['Type A', 'Type B', 'Type C'],
      'default': ['Value 1', 'Value 2', 'Value 3', 'Value 4', 'Value 5']
    };

    const key = Object.keys(mockValues).find(k => 
      dimensionName.toLowerCase().includes(k)
    ) || 'default';

    const values = mockValues[key];
    return values[Math.floor(Math.random() * values.length)];
  }

  private validateMetric(metric: Partial<MetricDefinition>): { isValid: boolean; errors: string[]; warnings: string[] } {
    const errors: string[] = [];
    const warnings: string[] = [];

    // Basic validation
    if (!metric.name) {
      errors.push('Metric name is required');
    }
    
    if (!metric.formula) {
      errors.push('Formula is required');
    }
    
    if (!metric.description) {
      warnings.push('Description is recommended for better documentation');
    }

    // Formula validation
    if (metric.formula) {
      if (!metric.formula.includes('(') && !metric.formula.includes(')')) {
        warnings.push('Formula might be too simple - consider using aggregation functions');
      }
      
      const openParens = (metric.formula.match(/\(/g) || []).length;
      const closeParens = (metric.formula.match(/\)/g) || []).length;
      if (openParens !== closeParens) {
        errors.push('Formula has unbalanced parentheses');
      }
    }

    // Dimension validation
    if (metric.dimensions && metric.dimensions.length === 0) {
      warnings.push('Consider adding dimensions to make this metric more useful for analysis');
    }

    return {
      isValid: errors.length === 0,
      errors,
      warnings
    };
  }

  private validateDimension(dimension: Partial<DimensionDefinition>): { isValid: boolean; errors: string[]; warnings: string[] } {
    const errors: string[] = [];
    const warnings: string[] = [];

    // Basic validation
    if (!dimension.name) {
      errors.push('Dimension name is required');
    }
    
    if (!dimension.sourceColumn?.table || !dimension.sourceColumn?.column) {
      errors.push('Source table and column are required');
    }
    
    if (!dimension.description) {
      warnings.push('Description is recommended for better documentation');
    }

    // Hierarchy validation
    if (dimension.hierarchyLevel && dimension.hierarchyLevel > 5) {
      warnings.push('High hierarchy levels might make navigation complex');
    }

    return {
      isValid: errors.length === 0,
      errors,
      warnings
    };
  }

  onTabChange(index: number): void {
    this.selectedTabIndex = index;
  }

  copySQL(): void {
    if (this.previewData.sql) {
      navigator.clipboard.writeText(this.previewData.sql);
    }
  }

  exportResults(): void {
    if (this.previewData.sampleResults) {
      const dataStr = JSON.stringify(this.previewData.sampleResults, null, 2);
      const dataBlob = new Blob([dataStr], { type: 'application/json' });
      const url = URL.createObjectURL(dataBlob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'sample-results.json';
      link.click();
      URL.revokeObjectURL(url);
    }
  }

  refreshPreview(): void {
    this.generatePreview();
  }

  // Helper methods
  get hasPreviewData(): boolean {
    return !!(this.previewData.sql || this.previewData.sampleResults);
  }

  get validationStatusIcon(): string {
    if (!this.previewData.validationStatus) return 'help';
    return this.previewData.validationStatus.isValid ? 'check_circle' : 'error';
  }

  get validationStatusColor(): string {
    if (!this.previewData.validationStatus) return '';
    return this.previewData.validationStatus.isValid ? 'primary' : 'warn';
  }

  formatValue(value: any): string {
    if (value === null || value === undefined) return 'null';
    if (typeof value === 'number') return value.toLocaleString();
    if (typeof value === 'boolean') return value ? 'true' : 'false';
    return String(value);
  }

  getObjectKeys(obj: any): string[] {
    return Object.keys(obj || {});
  }

  hasValidationErrors(): boolean {
    return !!(this.previewData.validationStatus?.errors?.length);
  }

  hasValidationWarnings(): boolean {
    return !!(this.previewData.validationStatus?.warnings?.length);
  }

  getValidationErrors(): string[] {
    return this.previewData.validationStatus?.errors || [];
  }

  getValidationWarnings(): string[] {
    return this.previewData.validationStatus?.warnings || [];
  }

  getValidationErrorCount(): number {
    return this.previewData.validationStatus?.errors?.length || 0;
  }

  getValidationWarningCount(): number {
    return this.previewData.validationStatus?.warnings?.length || 0;
  }

  isValidationSuccessful(): boolean {
    return !!(this.previewData.validationStatus?.isValid && !this.hasValidationErrors());
  }

  followsBestPractices(): boolean {
    return !this.hasValidationWarnings();
  }

  // Metric helper methods
  getMetricName(): string {
    return this.metric?.name || 'Not specified';
  }

  getMetricDataType(): string {
    const dataType = this.metric?.dataType || 'Not specified';
    return dataType.charAt(0).toUpperCase() + dataType.slice(1);
  }

  getMetricOwner(): string {
    return this.metric?.owner || 'Not specified';
  }

  getMetricDimensionCount(): number {
    return this.metric?.dimensions?.length || 0;
  }

  getMetricDescription(): string {
    return this.metric?.description || 'No description provided';
  }

  getMetricFormula(): string {
    return this.metric?.formula || 'No formula specified';
  }

  hasMetricTags(): boolean {
    return !!(this.metric?.tags?.length);
  }

  getMetricTags(): string[] {
    return this.metric?.tags || [];
  }

  // Dimension helper methods
  getDimensionName(): string {
    return this.dimension?.name || 'Not specified';
  }

  getDimensionDataType(): string {
    const dataType = this.dimension?.dataType || 'Not specified';
    return dataType.charAt(0).toUpperCase() + dataType.slice(1);
  }

  getDimensionSourceTable(): string {
    return this.dimension?.sourceColumn?.table || 'Not specified';
  }

  getDimensionSourceColumn(): string {
    return this.dimension?.sourceColumn?.column || 'Not specified';
  }

  getDimensionHierarchyLevel(): string {
    return this.dimension?.hierarchyLevel?.toString() || 'Not specified';
  }

  getDimensionDescription(): string {
    return this.dimension?.description || 'No description provided';
  }
}