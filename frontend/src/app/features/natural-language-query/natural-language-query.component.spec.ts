import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ReactiveFormsModule } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { BrowserAnimationsModule } from '@angular/platform-browser/animations';
import { of, throwError } from 'rxjs';

import { NaturalLanguageQueryComponent } from './natural-language-query.component';
import { QueryService } from '../../core/services/query.service';
import { SqlPreviewComponent } from './components/sql-preview/sql-preview.component';
import { QueryResultsComponent } from './components/query-results/query-results.component';
import { QueryResult, QueryIntent } from '../../shared/interfaces/query.interface';

describe('NaturalLanguageQueryComponent', () => {
  let component: NaturalLanguageQueryComponent;
  let fixture: ComponentFixture<NaturalLanguageQueryComponent>;
  let queryService: jasmine.SpyObj<QueryService>;

  const mockQueryResult: QueryResult = {
    data: [
      { region: 'North', revenue: 100000 },
      { region: 'South', revenue: 150000 }
    ],
    metadata: {
      columns: ['region', 'revenue'],
      rowCount: 2,
      executionTime: 1.5
    },
    sql: 'SELECT region, SUM(amount) as revenue FROM sales GROUP BY region',
    executionStats: {
      duration: 1.5,
      rowsProcessed: 1000,
      bytesProcessed: 50000
    }
  };

  const mockQueryIntent: QueryIntent = {
    intent: 'aggregate',
    entities: ['revenue', 'region'],
    metrics: ['revenue'],
    dimensions: ['region'],
    filters: [],
    confidence: 0.95
  };

  beforeEach(async () => {
    const queryServiceSpy = jasmine.createSpyObj('QueryService', [
      'executeNaturalLanguageQuery',
      'interpretQuery',
      'getQuerySuggestions'
    ]);

    await TestBed.configureTestingModule({
      imports: [
        ReactiveFormsModule,
        MatCardModule,
        MatFormFieldModule,
        MatInputModule,
        MatButtonModule,
        MatIconModule,
        MatProgressSpinnerModule,
        BrowserAnimationsModule,
        NaturalLanguageQueryComponent,
        SqlPreviewComponent,
        QueryResultsComponent
      ],
      providers: [
        { provide: QueryService, useValue: queryServiceSpy }
      ]
    }).compileComponents();

    queryService = TestBed.inject(QueryService) as jasmine.SpyObj<QueryService>;
  });

  beforeEach(() => {
    fixture = TestBed.createComponent(NaturalLanguageQueryComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should initialize with empty form', () => {
    expect(component.queryForm.get('query')?.value).toBe('');
    expect(component.isLoading).toBeFalse();
    expect(component.queryResult).toBeNull();
    expect(component.error).toBeNull();
  });

  it('should execute query successfully', async () => {
    queryService.executeNaturalLanguageQuery.and.returnValue(Promise.resolve(mockQueryResult));
    queryService.interpretQuery.and.returnValue(Promise.resolve(mockQueryIntent));

    component.queryForm.patchValue({ query: 'Show me total revenue by region' });
    await component.executeQuery();

    expect(queryService.executeNaturalLanguageQuery).toHaveBeenCalledWith('Show me total revenue by region');
    expect(component.queryResult).toEqual(mockQueryResult);
    expect(component.queryIntent).toEqual(mockQueryIntent);
    expect(component.isLoading).toBeFalse();
    expect(component.error).toBeNull();
  });

  it('should handle query execution error', async () => {
    const errorMessage = 'Query execution failed';
    queryService.executeNaturalLanguageQuery.and.returnValue(Promise.reject(new Error(errorMessage)));

    component.queryForm.patchValue({ query: 'Invalid query' });
    await component.executeQuery();

    expect(component.error).toBe(errorMessage);
    expect(component.queryResult).toBeNull();
    expect(component.isLoading).toBeFalse();
  });

  it('should not execute empty query', async () => {
    component.queryForm.patchValue({ query: '' });
    await component.executeQuery();

    expect(queryService.executeNaturalLanguageQuery).not.toHaveBeenCalled();
    expect(component.queryResult).toBeNull();
  });

  it('should not execute query with only whitespace', async () => {
    component.queryForm.patchValue({ query: '   ' });
    await component.executeQuery();

    expect(queryService.executeNaturalLanguageQuery).not.toHaveBeenCalled();
    expect(component.queryResult).toBeNull();
  });

  it('should clear results', () => {
    component.queryResult = mockQueryResult;
    component.queryIntent = mockQueryIntent;
    component.error = 'Some error';

    component.clearResults();

    expect(component.queryResult).toBeNull();
    expect(component.queryIntent).toBeNull();
    expect(component.error).toBeNull();
  });

  it('should handle query suggestions', async () => {
    const suggestions = ['Show revenue by region', 'Show sales by product'];
    queryService.getQuerySuggestions.and.returnValue(Promise.resolve(suggestions));

    await component.getQuerySuggestions('revenue');

    expect(queryService.getQuerySuggestions).toHaveBeenCalledWith('revenue');
    expect(component.querySuggestions).toEqual(suggestions);
  });

  it('should apply suggestion to query form', () => {
    const suggestion = 'Show revenue by region';
    component.applySuggestion(suggestion);

    expect(component.queryForm.get('query')?.value).toBe(suggestion);
  });

  it('should show loading state during query execution', () => {
    queryService.executeNaturalLanguageQuery.and.returnValue(new Promise(() => {})); // Never resolves

    component.queryForm.patchValue({ query: 'Test query' });
    component.executeQuery();

    expect(component.isLoading).toBeTrue();
  });

  it('should validate form before execution', () => {
    spyOn(component, 'executeQuery');
    
    // Invalid form should not execute
    component.queryForm.patchValue({ query: '' });
    component.onSubmit();
    expect(component.executeQuery).not.toHaveBeenCalled();

    // Valid form should execute
    component.queryForm.patchValue({ query: 'Valid query' });
    component.onSubmit();
    expect(component.executeQuery).toHaveBeenCalled();
  });

  it('should handle keyboard shortcuts', () => {
    spyOn(component, 'executeQuery');
    
    const event = new KeyboardEvent('keydown', { key: 'Enter', ctrlKey: true });
    component.onKeyDown(event);

    expect(component.executeQuery).toHaveBeenCalled();
  });

  it('should track query history', async () => {
    queryService.executeNaturalLanguageQuery.and.returnValue(Promise.resolve(mockQueryResult));
    queryService.interpretQuery.and.returnValue(Promise.resolve(mockQueryIntent));

    const query1 = 'Show revenue by region';
    const query2 = 'Show sales by product';

    component.queryForm.patchValue({ query: query1 });
    await component.executeQuery();

    component.queryForm.patchValue({ query: query2 });
    await component.executeQuery();

    expect(component.queryHistory).toContain(query1);
    expect(component.queryHistory).toContain(query2);
    expect(component.queryHistory.length).toBe(2);
  });
});