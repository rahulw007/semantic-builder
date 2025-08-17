import { Injectable } from '@angular/core';
import { Observable, BehaviorSubject, of } from 'rxjs';
import { map, catchError } from 'rxjs/operators';
import { ApiService } from './api.service';
import { MockCatalogService } from './mock-catalog.service';
import { 
  MetricDefinition, 
  DimensionDefinition, 
  SourceTable, 
  Relationship 
} from '@app/shared/interfaces';

@Injectable({
  providedIn: 'root'
})
export class CatalogService {
  private metricsSubject = new BehaviorSubject<MetricDefinition[]>([]);
  private dimensionsSubject = new BehaviorSubject<DimensionDefinition[]>([]);
  private tablesSubject = new BehaviorSubject<SourceTable[]>([]);

  public metrics$ = this.metricsSubject.asObservable();
  public dimensions$ = this.dimensionsSubject.asObservable();
  public tables$ = this.tablesSubject.asObservable();

  constructor(
    private apiService: ApiService,
    private mockCatalogService: MockCatalogService
  ) {
    this.loadCatalogData();
  }

  /**
   * Load all catalog data
   */
  private loadCatalogData(): void {
    this.loadMetrics();
    this.loadDimensions();
    this.loadTables();
  }

  /**
   * Get all metrics
   */
  getMetrics(): Observable<MetricDefinition[]> {
    return this.apiService.get<MetricDefinition[]>('/api/v1/catalog/metrics/').pipe(
      catchError(() => this.mockCatalogService.getMetrics())
    );
  }

  /**
   * Get metric by ID
   */
  getMetric(id: string): Observable<MetricDefinition> {
    return this.apiService.get<MetricDefinition>(`/api/v1/catalog/metrics/${id}/`);
  }

  /**
   * Create new metric
   */
  createMetric(metric: Omit<MetricDefinition, 'id'>): Observable<MetricDefinition> {
    return this.apiService.post<MetricDefinition>('/api/v1/catalog/metrics/', metric);
  }

  /**
   * Update existing metric
   */
  updateMetric(id: string, metric: Partial<MetricDefinition>): Observable<MetricDefinition> {
    return this.apiService.put<MetricDefinition>(`/api/v1/catalog/metrics/${id}/`, metric);
  }

  /**
   * Delete metric
   */
  deleteMetric(id: string): Observable<void> {
    return this.apiService.delete<void>(`/api/v1/catalog/metrics/${id}/`);
  }

  /**
   * Get all dimensions
   */
  getDimensions(): Observable<DimensionDefinition[]> {
    return this.apiService.get<DimensionDefinition[]>('/api/v1/catalog/dimensions/').pipe(
      catchError(() => this.mockCatalogService.getDimensions())
    );
  }

  /**
   * Get all source tables
   */
  getTables(): Observable<SourceTable[]> {
    return this.apiService.get<SourceTable[]>('/api/v1/catalog/tables/').pipe(
      catchError(() => this.mockCatalogService.getTables())
    );
  }

  /**
   * Search catalog items
   */
  searchCatalog(query: string, type?: 'metrics' | 'dimensions' | 'tables'): Observable<any[]> {
    const params = new URLSearchParams();
    params.set('q', query);
    if (type) {
      params.set('type', type);
    }
    
    return this.apiService.get<any[]>(`/api/v1/catalog/search/?${params.toString()}`);
  }

  /**
   * Get relationships for a table
   */
  getTableRelationships(tableId: string): Observable<Relationship[]> {
    return this.apiService.get<Relationship[]>(`/api/v1/catalog/tables/${tableId}/relationships/`);
  }

  /**
   * Validate metric definition
   */
  validateMetric(metric: Partial<MetricDefinition>): Observable<{ valid: boolean; errors?: string[] }> {
    return this.apiService.post<{ valid: boolean; errors?: string[] }>('/api/v1/catalog/validate/metric/', metric);
  }

  /**
   * Load metrics and update subject
   */
  private loadMetrics(): void {
    this.getMetrics().subscribe({
      next: (metrics) => this.metricsSubject.next(metrics),
      error: (error) => console.error('Error loading metrics:', error)
    });
  }

  /**
   * Load dimensions and update subject
   */
  private loadDimensions(): void {
    this.getDimensions().subscribe({
      next: (dimensions) => this.dimensionsSubject.next(dimensions),
      error: (error) => console.error('Error loading dimensions:', error)
    });
  }

  /**
   * Load tables and update subject
   */
  private loadTables(): void {
    this.getTables().subscribe({
      next: (tables) => this.tablesSubject.next(tables),
      error: (error) => console.error('Error loading tables:', error)
    });
  }

  /**
   * Refresh catalog data
   */
  refreshCatalog(): void {
    this.loadCatalogData();
  }
}