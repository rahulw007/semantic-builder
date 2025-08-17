import { Component, Input, Output, EventEmitter, OnInit, OnDestroy, OnChanges, SimpleChanges } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ReactiveFormsModule, FormBuilder, FormGroup, Validators, FormArray } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatAutocompleteModule } from '@angular/material/autocomplete';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatDividerModule } from '@angular/material/divider';
import { MatSnackBarModule, MatSnackBar } from '@angular/material/snack-bar';
import { Subject, takeUntil, debounceTime, distinctUntilChanged, startWith, map } from 'rxjs';
import { COMMA, ENTER } from '@angular/cdk/keycodes';

import { CatalogService } from '@app/core/services/catalog.service';
import { MetricDefinition, DimensionDefinition, DataType, SourceTable } from '@app/shared/interfaces';

@Component({
  selector: 'app-metric-form',
  standalone: true,
  imports: [
    CommonModule,
    ReactiveFormsModule,
    MatCardModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatAutocompleteModule,
    MatProgressSpinnerModule,
    MatDividerModule,
    MatSnackBarModule
  ],
  templateUrl: './metric-form.component.html',
  styleUrls: ['./metric-form.component.scss']
})
export class MetricFormComponent implements OnInit, OnDestroy, OnChanges {
  @Input() metric: Partial<MetricDefinition> | null = null;
  @Input() availableTables: SourceTable[] = [];
  @Input() availableDimensions: DimensionDefinition[] = [];
  
  @Output() metricChange = new EventEmitter<Partial<MetricDefinition>>();
  @Output() save = new EventEmitter<MetricDefinition>();

  private destroy$ = new Subject<void>();
  
  metricForm: FormGroup;
  dataTypes = Object.values(DataType);
  isValidating = false;
  validationErrors: string[] = [];
  
  // Chips configuration
  readonly separatorKeysCodes = [ENTER, COMMA] as const;
  
  // Filtered options for autocomplete
  filteredDimensions$ = this.availableDimensions;
  filteredTables$ = this.availableTables;

  constructor(
    private fb: FormBuilder,
    private catalogService: CatalogService,
    private snackBar: MatSnackBar
  ) {
    this.metricForm = this.createForm();
    this.setupFormValidation();
  }

  ngOnInit(): void {
    this.setupFormSubscriptions();
  }

  ngOnDestroy(): void {
    this.destroy$.next();
    this.destroy$.complete();
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['metric'] && this.metric) {
      this.populateForm(this.metric);
    }
  }

  private createForm(): FormGroup {
    return this.fb.group({
      id: [''],
      name: ['', [Validators.required, Validators.minLength(2)]],
      description: ['', [Validators.required, Validators.minLength(10)]],
      formula: ['', [Validators.required]],
      dimensions: [[]],
      dataType: [DataType.FLOAT, Validators.required],
      owner: ['', Validators.required],
      tags: [[]]
    });
  }

  private populateForm(metric: Partial<MetricDefinition>): void {
    this.metricForm.patchValue({
      id: metric.id || '',
      name: metric.name || '',
      description: metric.description || '',
      formula: metric.formula || '',
      dimensions: metric.dimensions || [],
      dataType: metric.dataType || DataType.FLOAT,
      owner: metric.owner || '',
      tags: metric.tags || []
    });
  }

  private setupFormSubscriptions(): void {
    // Emit form changes
    this.metricForm.valueChanges
      .pipe(
        takeUntil(this.destroy$),
        debounceTime(300),
        distinctUntilChanged()
      )
      .subscribe(value => {
        this.metricChange.emit(value);
        this.validateMetric(value);
      });
  }

  private setupFormValidation(): void {
    // Real-time validation for formula field
    this.metricForm.get('formula')?.valueChanges
      .pipe(
        takeUntil(this.destroy$),
        debounceTime(500),
        distinctUntilChanged()
      )
      .subscribe(formula => {
        if (formula && formula.length > 5) {
          this.validateFormula(formula);
        }
      });

    // Real-time validation for name field (check for duplicates)
    this.metricForm.get('name')?.valueChanges
      .pipe(
        takeUntil(this.destroy$),
        debounceTime(300),
        distinctUntilChanged()
      )
      .subscribe(name => {
        if (name && name.length > 2) {
          this.validateMetricName(name);
        }
      });

    // Auto-suggest data type based on formula
    this.metricForm.get('formula')?.valueChanges
      .pipe(
        takeUntil(this.destroy$),
        debounceTime(1000),
        distinctUntilChanged()
      )
      .subscribe(formula => {
        if (formula) {
          this.suggestDataType(formula);
        }
      });
  }

  private validateMetric(metric: Partial<MetricDefinition>): void {
    if (!metric.name || !metric.formula) {
      return;
    }

    this.isValidating = true;
    this.catalogService.validateMetric(metric)
      .pipe(takeUntil(this.destroy$))
      .subscribe({
        next: (result) => {
          this.validationErrors = result.errors || [];
          this.isValidating = false;
        },
        error: (error) => {
          console.error('Validation error:', error);
          this.validationErrors = ['Validation service unavailable'];
          this.isValidating = false;
        }
      });
  }

  private validateFormula(formula: string): void {
    const formulaControl = this.metricForm.get('formula');
    const errors: any = {};

    // Check for balanced parentheses
    const openParens = (formula.match(/\(/g) || []).length;
    const closeParens = (formula.match(/\)/g) || []).length;
    
    if (openParens !== closeParens) {
      errors['unbalancedParentheses'] = true;
    }

    // Check for SQL injection patterns
    const dangerousPatterns = [
      /;\s*drop\s+table/i,
      /;\s*delete\s+from/i,
      /;\s*update\s+.*\s+set/i,
      /;\s*insert\s+into/i
    ];

    if (dangerousPatterns.some(pattern => pattern.test(formula))) {
      errors['potentialSqlInjection'] = true;
    }

    // Check for valid aggregation functions
    const aggregationFunctions = ['SUM', 'COUNT', 'AVG', 'MIN', 'MAX', 'STDDEV', 'VARIANCE'];
    const hasAggregation = aggregationFunctions.some(func => 
      formula.toUpperCase().includes(func + '(')
    );

    if (!hasAggregation && formula.includes('FROM')) {
      errors['missingAggregation'] = true;
    }

    // Set errors or clear them
    if (Object.keys(errors).length > 0) {
      formulaControl?.setErrors(errors);
    } else {
      // Only clear formula-specific errors, keep other validation errors
      const currentErrors = formulaControl?.errors;
      if (currentErrors) {
        delete currentErrors['unbalancedParentheses'];
        delete currentErrors['potentialSqlInjection'];
        delete currentErrors['missingAggregation'];
        
        if (Object.keys(currentErrors).length === 0) {
          formulaControl?.setErrors(null);
        }
      }
    }
  }

  private validateMetricName(name: string): void {
    // Check for duplicate metric names (simplified - in real app would check against backend)
    const existingNames = ['revenue', 'profit', 'sales_count']; // Mock existing names
    
    if (existingNames.includes(name.toLowerCase())) {
      this.metricForm.get('name')?.setErrors({ 'duplicate': true });
    }
  }

  private suggestDataType(formula: string): void {
    const upperFormula = formula.toUpperCase();
    
    // Auto-suggest data type based on formula patterns
    if (upperFormula.includes('COUNT(')) {
      this.metricForm.get('dataType')?.setValue(DataType.INTEGER);
    } else if (upperFormula.includes('AVG(') || upperFormula.includes('STDDEV(') || upperFormula.includes('VARIANCE(')) {
      this.metricForm.get('dataType')?.setValue(DataType.FLOAT);
    } else if (upperFormula.includes('SUM(') && upperFormula.includes('DECIMAL')) {
      this.metricForm.get('dataType')?.setValue(DataType.FLOAT);
    }
  }

  onSave(): void {
    if (this.metricForm.valid && this.validationErrors.length === 0) {
      const formValue = this.metricForm.value;
      this.save.emit(formValue);
    }
  }

  onReset(): void {
    this.metricForm.reset();
    this.validationErrors = [];
    this.metricChange.emit({});
  }

  // Dimension chips methods
  addDimension(dimensionName: string): void {
    const dimensions = this.metricForm.get('dimensions')?.value || [];
    if (dimensionName && !dimensions.includes(dimensionName)) {
      dimensions.push(dimensionName);
      this.metricForm.get('dimensions')?.setValue(dimensions);
    }
  }

  removeDimension(dimensionName: string): void {
    const dimensions = this.metricForm.get('dimensions')?.value || [];
    const index = dimensions.indexOf(dimensionName);
    if (index >= 0) {
      dimensions.splice(index, 1);
      this.metricForm.get('dimensions')?.setValue(dimensions);
    }
  }

  // Tag chips methods
  addTag(tagName: string): void {
    const tags = this.metricForm.get('tags')?.value || [];
    if (tagName && !tags.includes(tagName)) {
      tags.push(tagName);
      this.metricForm.get('tags')?.setValue(tags);
    }
  }

  removeTag(tagName: string): void {
    const tags = this.metricForm.get('tags')?.value || [];
    const index = tags.indexOf(tagName);
    if (index >= 0) {
      tags.splice(index, 1);
      this.metricForm.get('tags')?.setValue(tags);
    }
  }

  // Helper methods
  get isFormValid(): boolean {
    return this.metricForm.valid && this.validationErrors.length === 0;
  }

  get formErrors(): string[] {
    const errors: string[] = [];
    
    Object.keys(this.metricForm.controls).forEach(key => {
      const control = this.metricForm.get(key);
      if (control?.errors && control.touched) {
        if (control.errors['required']) {
          errors.push(`${key} is required`);
        }
        if (control.errors['minlength']) {
          errors.push(`${key} must be at least ${control.errors['minlength'].requiredLength} characters`);
        }
        if (control.errors['unbalancedParentheses']) {
          errors.push('Formula has unbalanced parentheses');
        }
        if (control.errors['potentialSqlInjection']) {
          errors.push('Formula contains potentially dangerous SQL patterns');
        }
        if (control.errors['missingAggregation']) {
          errors.push('Formula should include an aggregation function (SUM, COUNT, AVG, etc.)');
        }
        if (control.errors['duplicate']) {
          errors.push('A metric with this name already exists');
        }
      }
    });
    
    return errors;
  }

  // AI-powered formula suggestions
  generateFormulaFromDescription(): void {
    const description = this.metricForm.get('description')?.value;
    if (!description) {
      this.snackBar.open('Please enter a description first', 'Close', { duration: 3000 });
      return;
    }

    // Mock AI-generated formula based on description keywords
    let suggestedFormula = '';
    
    if (description.toLowerCase().includes('revenue') || description.toLowerCase().includes('sales')) {
      suggestedFormula = 'SUM(orders.amount) WHERE orders.status = \'completed\'';
    } else if (description.toLowerCase().includes('count') || description.toLowerCase().includes('number')) {
      suggestedFormula = 'COUNT(DISTINCT customer_id)';
    } else if (description.toLowerCase().includes('average') || description.toLowerCase().includes('avg')) {
      suggestedFormula = 'AVG(order_value)';
    } else {
      suggestedFormula = 'SUM(column_name)';
    }

    this.metricForm.get('formula')?.setValue(suggestedFormula);
    this.snackBar.open('Formula generated from description', 'Close', { duration: 2000 });
  }

  // Formula builder helpers
  insertAggregationFunction(func: string): void {
    const formulaControl = this.metricForm.get('formula');
    const currentValue = formulaControl?.value || '';
    const newValue = currentValue + `${func}()`;
    formulaControl?.setValue(newValue);
  }

  insertTableReference(table: SourceTable): void {
    const formulaControl = this.metricForm.get('formula');
    const currentValue = formulaControl?.value || '';
    const newValue = currentValue + `${table.name}.`;
    formulaControl?.setValue(newValue);
  }

  // Dimension suggestions based on available tables
  suggestDimensions(): string[] {
    const suggestions: string[] = [];
    
    this.availableTables.forEach(table => {
      table.columns.forEach(column => {
        if (column.dataType === DataType.STRING || column.dataType === DataType.DATE) {
          suggestions.push(`${table.name}.${column.name}`);
        }
      });
    });
    
    return suggestions.slice(0, 10); // Limit to 10 suggestions
  }
}