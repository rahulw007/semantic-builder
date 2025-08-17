import { TestBed } from '@angular/core/testing';
import { HttpClientTestingModule } from '@angular/common/http/testing';
import { QueryService } from './query.service';
import { ApiService } from './api.service';
import { QueryRequest, QueryResult, QueryIntent } from '../../shared/interfaces/query.interface';

describe('QueryService', () => {
  let service: QueryService;
  let apiService: jasmine.SpyObj<ApiService>;

  const mockQueryRequest: QueryRequest = {
    type: 'natural_language',
    content: 'Show me total revenue by region',
    context: {}
  };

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

  beforeEach(() => {
    const apiServiceSpy = jasmine.createSpyObj('ApiService', ['post', 'get']);

    TestBed.configureTestingModule({
      imports: [HttpClientTestingModule],
      providers: [
        QueryService,
        { provide: ApiService, useValue: apiServiceSpy }
      ]
    });

    service = TestBed.inject(QueryService);
    apiService = TestBed.inject(ApiService) as jasmine.SpyObj<ApiService>;
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });

  describe('Natural Language Queries', () => {
    it('should execute natural language query', () => {
      apiService.post.and.returnValue(Promise.resolve(mockQueryResult));

      service.executeNaturalLanguageQuery('Show me total revenue by region').then(result => {
        expect(result).toEqual(mockQueryResult);
      });

      expect(apiService.post).toHaveBeenCalledWith('/query/natural-language/', {
        query: 'Show me total revenue by region'
      });
    });

    it('should interpret natural language query', () => {
      apiService.post.and.returnValue(Promise.resolve(mockQueryIntent));

      service.interpretQuery('Show me total revenue by region').then(intent => {
        expect(intent).toEqual(mockQueryIntent);
      });

      expect(apiService.post).toHaveBeenCalledWith('/query/interpret/', {
        query: 'Show me total revenue by region'
      });
    });

    it('should get query suggestions', () => {
      const suggestions = ['Show revenue by region', 'Show sales by product'];
      apiService.get.and.returnValue(Promise.resolve(suggestions));

      service.getQuerySuggestions('revenue').then(result => {
        expect(result).toEqual(suggestions);
      });

      expect(apiService.get).toHaveBeenCalledWith('/query/suggestions/?q=revenue');
    });
  });

  describe('SQL Queries', () => {
    it('should execute SQL query', () => {
      const sql = 'SELECT * FROM sales';
      apiService.post.and.returnValue(Promise.resolve(mockQueryResult));

      service.executeSqlQuery(sql).then(result => {
        expect(result).toEqual(mockQueryResult);
      });

      expect(apiService.post).toHaveBeenCalledWith('/query/sql/', { sql });
    });

    it('should validate SQL query', () => {
      const sql = 'SELECT * FROM sales';
      const validationResult = { valid: true, errors: [] };
      apiService.post.and.returnValue(Promise.resolve(validationResult));

      service.validateSqlQuery(sql).then(result => {
        expect(result).toEqual(validationResult);
      });

      expect(apiService.post).toHaveBeenCalledWith('/query/validate/', { sql });
    });

    it('should format SQL query', () => {
      const sql = 'select * from sales';
      const formattedSql = 'SELECT *\nFROM sales';
      apiService.post.and.returnValue(Promise.resolve({ formatted_sql: formattedSql }));

      service.formatSqlQuery(sql).then(result => {
        expect(result).toBe(formattedSql);
      });

      expect(apiService.post).toHaveBeenCalledWith('/query/format/', { sql });
    });
  });

  describe('Query History', () => {
    it('should get query history', () => {
      const history = [mockQueryResult];
      apiService.get.and.returnValue(Promise.resolve(history));

      service.getQueryHistory().then(result => {
        expect(result).toEqual(history);
      });

      expect(apiService.get).toHaveBeenCalledWith('/query/history/');
    });

    it('should save query', () => {
      const savedQuery = { id: '1', name: 'Revenue by Region', sql: 'SELECT ...' };
      apiService.post.and.returnValue(Promise.resolve(savedQuery));

      service.saveQuery('Revenue by Region', 'SELECT ...').then(result => {
        expect(result).toEqual(savedQuery);
      });

      expect(apiService.post).toHaveBeenCalledWith('/query/saved/', {
        name: 'Revenue by Region',
        sql: 'SELECT ...'
      });
    });
  });

  describe('Export Functions', () => {
    it('should export query results to CSV', () => {
      const csvData = 'region,revenue\nNorth,100000\nSouth,150000';
      apiService.post.and.returnValue(Promise.resolve({ data: csvData }));

      service.exportToCsv(mockQueryResult.data).then(result => {
        expect(result).toBe(csvData);
      });

      expect(apiService.post).toHaveBeenCalledWith('/query/export/csv/', {
        data: mockQueryResult.data
      });
    });

    it('should export query results to Excel', () => {
      const excelBlob = new Blob(['excel data'], { type: 'application/vnd.ms-excel' });
      apiService.post.and.returnValue(Promise.resolve(excelBlob));

      service.exportToExcel(mockQueryResult.data).then(result => {
        expect(result).toEqual(excelBlob);
      });

      expect(apiService.post).toHaveBeenCalledWith('/query/export/excel/', {
        data: mockQueryResult.data
      });
    });
  });
});