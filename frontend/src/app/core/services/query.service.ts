import { Injectable } from '@angular/core';
import { Observable, BehaviorSubject } from 'rxjs';
import { ApiService } from './api.service';
import { 
  QueryRequest, 
  QueryResult, 
  LogicalPlan,
  QueryType 
} from '@app/shared/interfaces';

@Injectable({
  providedIn: 'root'
})
export class QueryService {
  private queryHistorySubject = new BehaviorSubject<QueryResult[]>([]);
  public queryHistory$ = this.queryHistorySubject.asObservable();

  constructor(private apiService: ApiService) {}

  /**
   * Execute natural language query
   */
  executeNaturalLanguageQuery(query: string, context?: any): Observable<QueryResult> {
    const request: QueryRequest = {
      type: QueryType.NATURAL_LANGUAGE,
      content: query,
      context
    };
    
    return this.apiService.post<QueryResult>('/api/v1/query/natural-language/', request);
  }

  /**
   * Execute structured query
   */
  executeStructuredQuery(logicalPlan: LogicalPlan): Observable<QueryResult> {
    const request: QueryRequest = {
      type: QueryType.STRUCTURED,
      content: JSON.stringify(logicalPlan)
    };
    
    return this.apiService.post<QueryResult>('/api/v1/query/structured/', request);
  }

  /**
   * Get SQL preview for natural language query
   */
  getSqlPreview(query: string): Observable<{ sql: string; explanation: string }> {
    return this.apiService.post<{ sql: string; explanation: string }>('/api/v1/query/preview/', {
      query,
      type: QueryType.NATURAL_LANGUAGE
    });
  }

  /**
   * Validate query before execution
   */
  validateQuery(request: QueryRequest): Observable<{ valid: boolean; errors?: string[]; warnings?: string[] }> {
    return this.apiService.post<{ valid: boolean; errors?: string[]; warnings?: string[] }>('/api/v1/query/validate/', request);
  }

  /**
   * Get query suggestions based on partial input
   */
  getQuerySuggestions(partialQuery: string): Observable<string[]> {
    return this.apiService.post<string[]>('/api/v1/query/suggestions/', {
      query: partialQuery
    });
  }

  /**
   * Get query execution plan
   */
  getExecutionPlan(request: QueryRequest): Observable<LogicalPlan> {
    return this.apiService.post<LogicalPlan>('/api/v1/query/plan/', request);
  }

  /**
   * Export query results
   */
  exportResults(queryId: string, format: 'csv' | 'excel' | 'json'): Observable<Blob> {
    return this.apiService.get<Blob>(`/api/v1/query/export/${queryId}/?format=${format}`);
  }

  /**
   * Save query for later use
   */
  saveQuery(name: string, description: string, request: QueryRequest): Observable<{ id: string }> {
    return this.apiService.post<{ id: string }>('/api/v1/query/saved/', {
      name,
      description,
      query: request
    });
  }

  /**
   * Get saved queries
   */
  getSavedQueries(): Observable<any[]> {
    return this.apiService.get<any[]>('/api/v1/query/saved/');
  }

  /**
   * Add query result to history
   */
  addToHistory(result: QueryResult): void {
    const currentHistory = this.queryHistorySubject.value;
    const updatedHistory = [result, ...currentHistory].slice(0, 50); // Keep last 50 queries
    this.queryHistorySubject.next(updatedHistory);
  }

  /**
   * Clear query history
   */
  clearHistory(): void {
    this.queryHistorySubject.next([]);
  }
}