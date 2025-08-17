import { TestBed } from '@angular/core/testing';
import { HttpClientTestingModule, HttpTestingController } from '@angular/common/http/testing';
import { CatalogService } from './catalog.service';
import { ApiService } from './api.service';
import { MetricDefinition, DimensionDefinition, SourceTable } from '../../shared/interfaces/catalog.interface';

describe('CatalogService', () => {
  let service: CatalogService;
  let httpMock: HttpTestingController;
  let apiService: jasmine.SpyObj<ApiService>;

  const mockMetric: MetricDefinition = {
    id: '1',
    name: 'revenue',
    description: 'Total revenue',
    formula: 'SUM(sales.amount)',
    dataType: 'number',
    dimensions: ['date', 'region'],
    owner: 'data-team',
    tags: ['finance'],
    createdAt: new Date(),
    updatedAt: new Date()
  };

  const mockDimension: DimensionDefinition = {
    id: '1',
    name: 'region',
    description: 'Sales region',
    dataType: 'string',
    sourceColumn: 'sales.region',
    hierarchyLevel: 1,
    createdAt: new Date(),
    updatedAt: new Date()
  };

  const mockTable: SourceTable = {
    id: '1',
    name: 'sales',
    schema: 'public',
    database: 'analytics',
    columns: [],
    relationships: [],
    createdAt: new Date(),
    updatedAt: new Date()
  };

  beforeEach(() => {
    const apiServiceSpy = jasmine.createSpyObj('ApiService', ['get', 'post', 'put', 'delete']);

    TestBed.configureTestingModule({
      imports: [HttpClientTestingModule],
      providers: [
        CatalogService,
        { provide: ApiService, useValue: apiServiceSpy }
      ]
    });

    service = TestBed.inject(CatalogService);
    apiService = TestBed.inject(ApiService) as jasmine.SpyObj<ApiService>;
    httpMock = TestBed.inject(HttpTestingController);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });

  describe('Metrics', () => {
    it('should get all metrics', () => {
      const mockMetrics = [mockMetric];
      apiService.get.and.returnValue(Promise.resolve(mockMetrics));

      service.getMetrics().then(metrics => {
        expect(metrics).toEqual(mockMetrics);
      });

      expect(apiService.get).toHaveBeenCalledWith('/catalog/metrics/');
    });

    it('should get metric by id', () => {
      apiService.get.and.returnValue(Promise.resolve(mockMetric));

      service.getMetric('1').then(metric => {
        expect(metric).toEqual(mockMetric);
      });

      expect(apiService.get).toHaveBeenCalledWith('/catalog/metrics/1/');
    });

    it('should create metric', () => {
      const newMetric = { ...mockMetric };
      delete newMetric.id;
      apiService.post.and.returnValue(Promise.resolve(mockMetric));

      service.createMetric(newMetric as any).then(metric => {
        expect(metric).toEqual(mockMetric);
      });

      expect(apiService.post).toHaveBeenCalledWith('/catalog/metrics/', newMetric);
    });

    it('should update metric', () => {
      apiService.put.and.returnValue(Promise.resolve(mockMetric));

      service.updateMetric('1', mockMetric).then(metric => {
        expect(metric).toEqual(mockMetric);
      });

      expect(apiService.put).toHaveBeenCalledWith('/catalog/metrics/1/', mockMetric);
    });

    it('should delete metric', () => {
      apiService.delete.and.returnValue(Promise.resolve({}));

      service.deleteMetric('1').then(result => {
        expect(result).toEqual({});
      });

      expect(apiService.delete).toHaveBeenCalledWith('/catalog/metrics/1/');
    });
  });

  describe('Dimensions', () => {
    it('should get all dimensions', () => {
      const mockDimensions = [mockDimension];
      apiService.get.and.returnValue(Promise.resolve(mockDimensions));

      service.getDimensions().then(dimensions => {
        expect(dimensions).toEqual(mockDimensions);
      });

      expect(apiService.get).toHaveBeenCalledWith('/catalog/dimensions/');
    });

    it('should create dimension', () => {
      const newDimension = { ...mockDimension };
      delete newDimension.id;
      apiService.post.and.returnValue(Promise.resolve(mockDimension));

      service.createDimension(newDimension as any).then(dimension => {
        expect(dimension).toEqual(mockDimension);
      });

      expect(apiService.post).toHaveBeenCalledWith('/catalog/dimensions/', newDimension);
    });
  });

  describe('Source Tables', () => {
    it('should get all source tables', () => {
      const mockTables = [mockTable];
      apiService.get.and.returnValue(Promise.resolve(mockTables));

      service.getSourceTables().then(tables => {
        expect(tables).toEqual(mockTables);
      });

      expect(apiService.get).toHaveBeenCalledWith('/catalog/source-tables/');
    });
  });

  describe('Search', () => {
    it('should search catalog', () => {
      const searchResults = {
        metrics: [mockMetric],
        dimensions: [mockDimension],
        tables: [mockTable]
      };
      apiService.get.and.returnValue(Promise.resolve(searchResults));

      service.searchCatalog('revenue').then(results => {
        expect(results).toEqual(searchResults);
      });

      expect(apiService.get).toHaveBeenCalledWith('/catalog/search/?q=revenue');
    });
  });
});