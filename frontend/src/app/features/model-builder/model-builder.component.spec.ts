import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ReactiveFormsModule } from '@angular/forms';
import { MatTabsModule } from '@angular/material/tabs';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { BrowserAnimationsModule } from '@angular/platform-browser/animations';
import { of } from 'rxjs';

import { ModelBuilderComponent } from './model-builder.component';
import { CatalogService } from '../../core/services/catalog.service';
import { MetricFormComponent } from './components/metric-form/metric-form.component';
import { DimensionFormComponent } from './components/dimension-form/dimension-form.component';
import { RelationshipDesignerComponent } from './components/relationship-designer/relationship-designer.component';
import { ModelPreviewComponent } from './components/model-preview/model-preview.component';

describe('ModelBuilderComponent', () => {
  let component: ModelBuilderComponent;
  let fixture: ComponentFixture<ModelBuilderComponent>;
  let catalogService: jasmine.SpyObj<CatalogService>;

  beforeEach(async () => {
    const catalogServiceSpy = jasmine.createSpyObj('CatalogService', [
      'getMetrics',
      'getDimensions',
      'getSourceTables',
      'createMetric',
      'createDimension'
    ]);

    await TestBed.configureTestingModule({
      imports: [
        ReactiveFormsModule,
        MatTabsModule,
        MatCardModule,
        MatButtonModule,
        MatIconModule,
        BrowserAnimationsModule,
        ModelBuilderComponent,
        MetricFormComponent,
        DimensionFormComponent,
        RelationshipDesignerComponent,
        ModelPreviewComponent
      ],
      providers: [
        { provide: CatalogService, useValue: catalogServiceSpy }
      ]
    }).compileComponents();

    catalogService = TestBed.inject(CatalogService) as jasmine.SpyObj<CatalogService>;
    catalogService.getMetrics.and.returnValue(Promise.resolve([]));
    catalogService.getDimensions.and.returnValue(Promise.resolve([]));
    catalogService.getSourceTables.and.returnValue(Promise.resolve([]));
  });

  beforeEach(() => {
    fixture = TestBed.createComponent(ModelBuilderComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should initialize with default tab', () => {
    expect(component.selectedTabIndex).toBe(0);
  });

  it('should load catalog data on init', () => {
    expect(catalogService.getMetrics).toHaveBeenCalled();
    expect(catalogService.getDimensions).toHaveBeenCalled();
    expect(catalogService.getSourceTables).toHaveBeenCalled();
  });

  it('should handle tab change', () => {
    component.onTabChange({ index: 1 } as any);
    expect(component.selectedTabIndex).toBe(1);
  });

  it('should handle metric creation', async () => {
    const mockMetric = {
      name: 'test_metric',
      description: 'Test metric',
      formula: 'SUM(sales.amount)',
      dataType: 'number' as const,
      dimensions: ['date'],
      owner: 'test-user',
      tags: ['test']
    };

    catalogService.createMetric.and.returnValue(Promise.resolve({
      ...mockMetric,
      id: '1',
      createdAt: new Date(),
      updatedAt: new Date()
    }));

    await component.onMetricCreated(mockMetric);

    expect(catalogService.createMetric).toHaveBeenCalledWith(mockMetric);
    expect(component.selectedTabIndex).toBe(3); // Preview tab
  });

  it('should handle dimension creation', async () => {
    const mockDimension = {
      name: 'test_dimension',
      description: 'Test dimension',
      dataType: 'string' as const,
      sourceColumn: 'sales.region',
      hierarchyLevel: 1
    };

    catalogService.createDimension.and.returnValue(Promise.resolve({
      ...mockDimension,
      id: '1',
      createdAt: new Date(),
      updatedAt: new Date()
    }));

    await component.onDimensionCreated(mockDimension);

    expect(catalogService.createDimension).toHaveBeenCalledWith(mockDimension);
    expect(component.selectedTabIndex).toBe(3); // Preview tab
  });

  it('should handle relationship updates', () => {
    const mockRelationships = [
      {
        id: '1',
        type: 'one_to_many' as const,
        sourceTable: 'customers',
        targetTable: 'orders',
        joinKeys: [{ sourceKey: 'id', targetKey: 'customer_id' }]
      }
    ];

    component.onRelationshipsUpdated(mockRelationships);
    expect(component.relationships).toEqual(mockRelationships);
  });

  it('should reset form when reset is called', () => {
    component.selectedTabIndex = 2;
    component.metrics = [{ id: '1', name: 'test' } as any];
    component.dimensions = [{ id: '1', name: 'test' } as any];

    component.resetForm();

    expect(component.selectedTabIndex).toBe(0);
    expect(component.metrics).toEqual([]);
    expect(component.dimensions).toEqual([]);
    expect(component.relationships).toEqual([]);
  });

  it('should validate model completeness', () => {
    // Empty model should be invalid
    expect(component.isModelValid()).toBeFalse();

    // Model with metrics should be valid
    component.metrics = [{ id: '1', name: 'test_metric' } as any];
    expect(component.isModelValid()).toBeTrue();

    // Model with dimensions should be valid
    component.metrics = [];
    component.dimensions = [{ id: '1', name: 'test_dimension' } as any];
    expect(component.isModelValid()).toBeTrue();
  });

  it('should handle errors gracefully', async () => {
    const mockMetric = {
      name: 'test_metric',
      description: 'Test metric',
      formula: 'SUM(sales.amount)',
      dataType: 'number' as const,
      dimensions: ['date'],
      owner: 'test-user',
      tags: ['test']
    };

    catalogService.createMetric.and.returnValue(Promise.reject(new Error('API Error')));
    spyOn(console, 'error');

    await component.onMetricCreated(mockMetric);

    expect(console.error).toHaveBeenCalled();
  });
});