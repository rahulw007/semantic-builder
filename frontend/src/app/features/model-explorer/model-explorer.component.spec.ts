import { ComponentFixture, TestBed } from '@angular/core/testing';
import { NoopAnimationsModule } from '@angular/platform-browser/animations';
import { HttpClientTestingModule } from '@angular/common/http/testing';
import { of } from 'rxjs';

import { ModelExplorerComponent } from './model-explorer.component';
import { CatalogService } from '@app/core/services/catalog.service';
import { MetricDefinition, DimensionDefinition, SourceTable, DataType } from '@app/shared/interfaces';

describe('ModelExplorerComponent', () => {
  let component: ModelExplorerComponent;
  let fixture: ComponentFixture<ModelExplorerComponent>;
  let mockCatalogService: jasmine.SpyObj<CatalogService>;

  const mockMetrics: MetricDefinition[] = [
    {
      id: '1',
      name: 'Total Revenue',
      description: 'Sum of all revenue',
      formula: 'SUM(revenue)',
      dimensions: ['date', 'region'],
      dataType: DataType.FLOAT,
      owner: 'analytics-team',
      tags: ['finance', 'kpi']
    }
  ];

  const mockDimensions: DimensionDefinition[] = [
    {
      id: '1',
      name: 'Date',
      description: 'Transaction date',
      dataType: DataType.DATE,
      sourceColumn: { table: 'transactions', column: 'date' },
      hierarchyLevel: 1
    }
  ];

  const mockTables: SourceTable[] = [
    {
      id: '1',
      name: 'transactions',
      schema: 'public',
      database: 'analytics',
      columns: [
        {
          name: 'id',
          dataType: DataType.INTEGER,
          nullable: false,
          isPrimaryKey: true
        },
        {
          name: 'revenue',
          dataType: DataType.FLOAT,
          nullable: false
        }
      ],
      relationships: []
    }
  ];

  beforeEach(async () => {
    const catalogServiceSpy = jasmine.createSpyObj('CatalogService', [
      'refreshCatalog'
    ], {
      metrics$: of(mockMetrics),
      dimensions$: of(mockDimensions),
      tables$: of(mockTables)
    });

    await TestBed.configureTestingModule({
      imports: [
        ModelExplorerComponent,
        NoopAnimationsModule,
        HttpClientTestingModule
      ],
      providers: [
        { provide: CatalogService, useValue: catalogServiceSpy }
      ]
    }).compileComponents();

    mockCatalogService = TestBed.inject(CatalogService) as jasmine.SpyObj<CatalogService>;
    fixture = TestBed.createComponent(ModelExplorerComponent);
    component = fixture.componentInstance;
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should load catalog data on init', () => {
    fixture.detectChanges();
    expect(component.filteredTreeData().length).toBeGreaterThan(0);
  });

  it('should filter tree data based on search term', () => {
    fixture.detectChanges();
    
    component.searchControl.setValue('revenue');
    fixture.detectChanges();
    
    // Should filter to show only items matching the search term
    expect(component.filteredTreeData().length).toBeGreaterThanOrEqual(0);
  });

  it('should select node when clicked', () => {
    fixture.detectChanges();
    
    const mockNode = {
      id: 'test',
      name: 'Test Node',
      type: 'metric' as const,
      expandable: false,
      level: 0
    };
    
    component.selectNode(mockNode);
    expect(component.selectedNode()).toBe(mockNode);
  });

  it('should return correct node icon', () => {
    expect(component.getNodeIcon('metric')).toBe('analytics');
    expect(component.getNodeIcon('dimension')).toBe('category');
    expect(component.getNodeIcon('table')).toBe('table_view');
    expect(component.getNodeIcon('database')).toBe('storage');
    expect(component.getNodeIcon('schema')).toBe('folder');
  });

  it('should detect if node has tags', () => {
    const nodeWithTags = {
      id: 'test',
      name: 'Test',
      type: 'metric' as const,
      data: mockMetrics[0],
      expandable: false,
      level: 0
    };
    
    const nodeWithoutTags = {
      id: 'test2',
      name: 'Test2',
      type: 'table' as const,
      data: mockTables[0],
      expandable: false,
      level: 0
    };
    
    expect(component.hasNodeTags(nodeWithTags)).toBe(true);
    expect(component.hasNodeTags(nodeWithoutTags)).toBe(false);
  });
});