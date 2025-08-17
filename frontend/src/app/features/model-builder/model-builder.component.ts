import { Component, OnInit, OnDestroy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ReactiveFormsModule, FormBuilder, FormGroup, Validators } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatTabsModule } from '@angular/material/tabs';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatChipsModule } from '@angular/material/chips';
import { MatAutocompleteModule } from '@angular/material/autocomplete';
import { MatSnackBarModule, MatSnackBar } from '@angular/material/snack-bar';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatDividerModule } from '@angular/material/divider';
import { Subject, takeUntil, debounceTime, distinctUntilChanged } from 'rxjs';

import { CatalogService } from '@app/core/services/catalog.service';
import { MetricDefinition, DimensionDefinition, DataType, SourceTable } from '@app/shared/interfaces';
import { MetricFormComponent } from './components/metric-form/metric-form.component';
import { DimensionFormComponent } from './components/dimension-form/dimension-form.component';
import { RelationshipDesignerComponent } from './components/relationship-designer/relationship-designer.component';
import { ModelPreviewComponent } from './components/model-preview/model-preview.component';

@Component({
  selector: 'app-model-builder',
  standalone: true,
  imports: [
    CommonModule,
    ReactiveFormsModule,
    MatCardModule,
    MatTabsModule,
    MatButtonModule,
    MatIconModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatChipsModule,
    MatAutocompleteModule,
    MatSnackBarModule,
    MatProgressSpinnerModule,
    MatDividerModule,
    MetricFormComponent,
    DimensionFormComponent,
    RelationshipDesignerComponent,
    ModelPreviewComponent
  ],
  templateUrl: './model-builder.component.html',
  styleUrls: ['./model-builder.component.scss']
})
export class ModelBuilderComponent implements OnInit, OnDestroy {
  private destroy$ = new Subject<void>();
  
  selectedTabIndex = 0;
  isLoading = false;
  
  // Current model being built
  currentMetric: Partial<MetricDefinition> | null = null;
  currentDimension: Partial<DimensionDefinition> | null = null;
  
  // Available data for forms
  availableTables: SourceTable[] = [];
  availableDimensions: DimensionDefinition[] = [];
  availableMetrics: MetricDefinition[] = [];

  constructor(
    private fb: FormBuilder,
    private catalogService: CatalogService,
    private snackBar: MatSnackBar
  ) {}

  ngOnInit(): void {
    this.loadCatalogData();
  }

  ngOnDestroy(): void {
    this.destroy$.next();
    this.destroy$.complete();
  }

  private loadCatalogData(): void {
    this.isLoading = true;
    
    // Load tables
    this.catalogService.getTables()
      .pipe(takeUntil(this.destroy$))
      .subscribe({
        next: (tables) => {
          this.availableTables = tables;
        },
        error: (error) => {
          console.error('Error loading tables:', error);
          this.showError('Failed to load tables');
        }
      });

    // Load dimensions
    this.catalogService.getDimensions()
      .pipe(takeUntil(this.destroy$))
      .subscribe({
        next: (dimensions) => {
          this.availableDimensions = dimensions;
        },
        error: (error) => {
          console.error('Error loading dimensions:', error);
          this.showError('Failed to load dimensions');
        }
      });

    // Load metrics
    this.catalogService.getMetrics()
      .pipe(takeUntil(this.destroy$))
      .subscribe({
        next: (metrics) => {
          this.availableMetrics = metrics;
          this.isLoading = false;
        },
        error: (error) => {
          console.error('Error loading metrics:', error);
          this.showError('Failed to load metrics');
          this.isLoading = false;
        }
      });
  }

  onTabChange(index: number): void {
    this.selectedTabIndex = index;
  }

  onMetricFormChange(metric: Partial<MetricDefinition>): void {
    this.currentMetric = metric;
  }

  onDimensionFormChange(dimension: Partial<DimensionDefinition>): void {
    this.currentDimension = dimension;
  }

  onSaveMetric(metric: MetricDefinition): void {
    this.isLoading = true;
    
    if (metric.id) {
      // Update existing metric
      this.catalogService.updateMetric(metric.id, metric)
        .pipe(takeUntil(this.destroy$))
        .subscribe({
          next: (updatedMetric) => {
            this.showSuccess('Metric updated successfully');
            this.loadCatalogData();
            this.currentMetric = null;
          },
          error: (error) => {
            console.error('Error updating metric:', error);
            this.showError('Failed to update metric');
            this.isLoading = false;
          }
        });
    } else {
      // Create new metric
      this.catalogService.createMetric(metric)
        .pipe(takeUntil(this.destroy$))
        .subscribe({
          next: (newMetric) => {
            this.showSuccess('Metric created successfully');
            this.loadCatalogData();
            this.currentMetric = null;
          },
          error: (error) => {
            console.error('Error creating metric:', error);
            this.showError('Failed to create metric');
            this.isLoading = false;
          }
        });
    }
  }

  onNewMetric(): void {
    this.currentMetric = {
      name: '',
      description: '',
      formula: '',
      dimensions: [],
      dataType: DataType.FLOAT,
      owner: '',
      tags: []
    };
    this.selectedTabIndex = 0;
  }

  onNewDimension(): void {
    this.currentDimension = {
      name: '',
      description: '',
      dataType: DataType.STRING,
      sourceColumn: { table: '', column: '' },
      hierarchyLevel: 0
    };
    this.selectedTabIndex = 1;
  }

  private showSuccess(message: string): void {
    this.snackBar.open(message, 'Close', {
      duration: 3000,
      panelClass: ['success-snackbar']
    });
  }

  private showError(message: string): void {
    this.snackBar.open(message, 'Close', {
      duration: 5000,
      panelClass: ['error-snackbar']
    });
  }
}