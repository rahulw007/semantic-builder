import { Component, Input, Output, EventEmitter, OnInit, OnDestroy, OnChanges, SimpleChanges } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ReactiveFormsModule, FormBuilder, FormGroup, Validators } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSnackBarModule, MatSnackBar } from '@angular/material/snack-bar';
import { MatDividerModule } from '@angular/material/divider';
import { Subject, takeUntil, debounceTime, distinctUntilChanged } from 'rxjs';

import { DimensionDefinition, DataType, SourceTable, ColumnDefinition } from '@app/shared/interfaces';

@Component({
  selector: 'app-dimension-form',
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
    MatSnackBarModule,
    MatDividerModule
  ],
  templateUrl: './dimension-form.component.html',
  styleUrls: ['./dimension-form.component.scss']
})
export class DimensionFormComponent implements OnInit, OnDestroy, OnChanges {
  @Input() dimension: Partial<DimensionDefinition> | null = null;
  @Input() availableTables: SourceTable[] = [];
  
  @Output() dimensionChange = new EventEmitter<Partial<DimensionDefinition>>();
  @Output() save = new EventEmitter<DimensionDefinition>();

  private destroy$ = new Subject<void>();
  
  dimensionForm: FormGroup;
  dataTypes = Object.values(DataType);
  availableColumns: ColumnDefinition[] = [];
  selectedTable: SourceTable | null = null;

  constructor(
    private fb: FormBuilder,
    private snackBar: MatSnackBar
  ) {
    this.dimensionForm = this.createForm();
  }

  ngOnInit(): void {
    this.setupFormSubscriptions();
  }

  ngOnDestroy(): void {
    this.destroy$.next();
    this.destroy$.complete();
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['dimension'] && this.dimension) {
      this.populateForm(this.dimension);
    }
  }

  private createForm(): FormGroup {
    return this.fb.group({
      id: [''],
      name: ['', [Validators.required, Validators.minLength(2)]],
      description: ['', [Validators.required, Validators.minLength(10)]],
      dataType: [DataType.STRING, Validators.required],
      sourceTable: ['', Validators.required],
      sourceColumn: ['', Validators.required],
      hierarchyLevel: [0, [Validators.min(0), Validators.max(10)]]
    });
  }

  private populateForm(dimension: Partial<DimensionDefinition>): void {
    this.dimensionForm.patchValue({
      id: dimension.id || '',
      name: dimension.name || '',
      description: dimension.description || '',
      dataType: dimension.dataType || DataType.STRING,
      sourceTable: dimension.sourceColumn?.table || '',
      sourceColumn: dimension.sourceColumn?.column || '',
      hierarchyLevel: dimension.hierarchyLevel || 0
    });

    // Load columns for the selected table
    if (dimension.sourceColumn?.table) {
      this.onTableChange(dimension.sourceColumn.table);
    }
  }

  private setupFormSubscriptions(): void {
    // Emit form changes
    this.dimensionForm.valueChanges
      .pipe(
        takeUntil(this.destroy$),
        debounceTime(300),
        distinctUntilChanged()
      )
      .subscribe(value => {
        const dimension: Partial<DimensionDefinition> = {
          id: value.id,
          name: value.name,
          description: value.description,
          dataType: value.dataType,
          sourceColumn: {
            table: value.sourceTable,
            column: value.sourceColumn
          },
          hierarchyLevel: value.hierarchyLevel
        };
        this.dimensionChange.emit(dimension);
      });

    // Watch for table changes to update available columns
    this.dimensionForm.get('sourceTable')?.valueChanges
      .pipe(takeUntil(this.destroy$))
      .subscribe(tableName => {
        this.onTableChange(tableName);
        // Reset column selection when table changes
        this.dimensionForm.get('sourceColumn')?.setValue('');
      });

    // Auto-suggest dimension name based on column selection
    this.dimensionForm.get('sourceColumn')?.valueChanges
      .pipe(takeUntil(this.destroy$))
      .subscribe(columnName => {
        if (columnName && !this.dimensionForm.get('name')?.value) {
          this.suggestDimensionName(columnName);
        }
      });

    // Auto-suggest data type based on column selection
    this.dimensionForm.get('sourceColumn')?.valueChanges
      .pipe(takeUntil(this.destroy$))
      .subscribe(columnName => {
        if (columnName && this.selectedTable) {
          this.suggestDataType(columnName);
        }
      });

    // Auto-suggest hierarchy level based on column name patterns
    this.dimensionForm.get('sourceColumn')?.valueChanges
      .pipe(takeUntil(this.destroy$))
      .subscribe(columnName => {
        if (columnName) {
          this.suggestHierarchyLevel(columnName);
        }
      });
  }

  onTableChange(tableName: string): void {
    this.selectedTable = this.availableTables.find(table => table.name === tableName) || null;
    this.availableColumns = this.selectedTable?.columns || [];
  }

  onSave(): void {
    if (this.dimensionForm.valid) {
      const formValue = this.dimensionForm.value;
      const dimension: DimensionDefinition = {
        id: formValue.id,
        name: formValue.name,
        description: formValue.description,
        dataType: formValue.dataType,
        sourceColumn: {
          table: formValue.sourceTable,
          column: formValue.sourceColumn
        },
        hierarchyLevel: formValue.hierarchyLevel
      };
      this.save.emit(dimension);
    }
  }

  onReset(): void {
    this.dimensionForm.reset();
    this.availableColumns = [];
    this.selectedTable = null;
    this.dimensionChange.emit({});
  }

  // Helper methods
  get isFormValid(): boolean {
    return this.dimensionForm.valid;
  }

  get formErrors(): string[] {
    const errors: string[] = [];
    
    Object.keys(this.dimensionForm.controls).forEach(key => {
      const control = this.dimensionForm.get(key);
      if (control?.errors && control.touched) {
        if (control.errors['required']) {
          errors.push(`${key} is required`);
        }
        if (control.errors['minlength']) {
          errors.push(`${key} must be at least ${control.errors['minlength'].requiredLength} characters`);
        }
        if (control.errors['min']) {
          errors.push(`${key} must be at least ${control.errors['min'].min}`);
        }
        if (control.errors['max']) {
          errors.push(`${key} must be at most ${control.errors['max'].max}`);
        }
      }
    });
    
    return errors;
  }

  getColumnTypeIcon(column: ColumnDefinition): string {
    switch (column.dataType) {
      case DataType.STRING:
        return 'text_fields';
      case DataType.INTEGER:
      case DataType.FLOAT:
        return 'numbers';
      case DataType.BOOLEAN:
        return 'toggle_on';
      case DataType.DATE:
      case DataType.DATETIME:
      case DataType.TIMESTAMP:
        return 'calendar_today';
      default:
        return 'help';
    }
  }

  // Auto-suggestion methods
  private suggestDimensionName(columnName: string): void {
    // Convert column name to a more readable dimension name
    const suggestedName = columnName
      .replace(/_/g, ' ')
      .replace(/([A-Z])/g, ' $1')
      .toLowerCase()
      .split(' ')
      .map(word => word.charAt(0).toUpperCase() + word.slice(1))
      .join(' ');
    
    this.dimensionForm.get('name')?.setValue(suggestedName);
  }

  private suggestDataType(columnName: string): void {
    if (!this.selectedTable) return;
    
    const column = this.selectedTable.columns.find(col => col.name === columnName);
    if (column) {
      this.dimensionForm.get('dataType')?.setValue(column.dataType);
    }
  }

  private suggestHierarchyLevel(columnName: string): void {
    const lowerColumnName = columnName.toLowerCase();
    
    // Suggest hierarchy levels based on common patterns
    if (lowerColumnName.includes('country') || lowerColumnName.includes('nation')) {
      this.dimensionForm.get('hierarchyLevel')?.setValue(0);
    } else if (lowerColumnName.includes('state') || lowerColumnName.includes('region') || lowerColumnName.includes('province')) {
      this.dimensionForm.get('hierarchyLevel')?.setValue(1);
    } else if (lowerColumnName.includes('city') || lowerColumnName.includes('town')) {
      this.dimensionForm.get('hierarchyLevel')?.setValue(2);
    } else if (lowerColumnName.includes('zip') || lowerColumnName.includes('postal') || lowerColumnName.includes('district')) {
      this.dimensionForm.get('hierarchyLevel')?.setValue(3);
    } else if (lowerColumnName.includes('year')) {
      this.dimensionForm.get('hierarchyLevel')?.setValue(0);
    } else if (lowerColumnName.includes('quarter') || lowerColumnName.includes('season')) {
      this.dimensionForm.get('hierarchyLevel')?.setValue(1);
    } else if (lowerColumnName.includes('month')) {
      this.dimensionForm.get('hierarchyLevel')?.setValue(2);
    } else if (lowerColumnName.includes('day') || lowerColumnName.includes('date')) {
      this.dimensionForm.get('hierarchyLevel')?.setValue(3);
    }
  }

  // Generate description based on column and table info
  generateDescription(): void {
    const tableName = this.dimensionForm.get('sourceTable')?.value;
    const columnName = this.dimensionForm.get('sourceColumn')?.value;
    const dimensionName = this.dimensionForm.get('name')?.value;
    
    if (!tableName || !columnName) {
      this.snackBar.open('Please select a table and column first', 'Close', { duration: 3000 });
      return;
    }
    
    if (tableName && columnName && dimensionName) {
      const description = `${dimensionName} dimension derived from the ${columnName} column in the ${tableName} table. Use this dimension to group and filter data by ${dimensionName.toLowerCase()}.`;
      this.dimensionForm.get('description')?.setValue(description);
      this.snackBar.open('Description generated successfully', 'Close', { duration: 2000 });
    }
  }

  // Validate dimension name for duplicates
  validateDimensionName(): void {
    const name = this.dimensionForm.get('name')?.value;
    if (!name) return;

    // Mock validation - in real app would check against backend
    const existingNames = ['customer_region', 'product_category', 'order_status'];
    
    if (existingNames.includes(name.toLowerCase().replace(/\s+/g, '_'))) {
      this.dimensionForm.get('name')?.setErrors({ 'duplicate': true });
    }
  }

  // Get column recommendations based on data type
  getRecommendedColumns(): ColumnDefinition[] {
    if (!this.selectedTable) return [];
    
    // Recommend columns that are good for dimensions (strings, dates, small integers)
    return this.selectedTable.columns.filter(column => 
      column.dataType === DataType.STRING ||
      column.dataType === DataType.DATE ||
      column.dataType === DataType.DATETIME ||
      (column.dataType === DataType.INTEGER && column.name.toLowerCase().includes('id'))
    );
  }
}