import { TestBed } from '@angular/core/testing';
import { HttpClientTestingModule, HttpTestingController } from '@angular/common/http/testing';
import { ApiService } from './api.service';
import { environment } from '../../../environments/environment';

describe('ApiService', () => {
  let service: ApiService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [HttpClientTestingModule],
      providers: [ApiService]
    });
    service = TestBed.inject(ApiService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });

  it('should make GET request', () => {
    const testData = { id: 1, name: 'test' };
    const endpoint = '/test';

    service.get(endpoint).subscribe(data => {
      expect(data).toEqual(testData);
    });

    const req = httpMock.expectOne(`${environment.apiUrl}${endpoint}`);
    expect(req.request.method).toBe('GET');
    req.flush(testData);
  });

  it('should make POST request', () => {
    const testData = { name: 'test' };
    const responseData = { id: 1, name: 'test' };
    const endpoint = '/test';

    service.post(endpoint, testData).subscribe(data => {
      expect(data).toEqual(responseData);
    });

    const req = httpMock.expectOne(`${environment.apiUrl}${endpoint}`);
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual(testData);
    req.flush(responseData);
  });

  it('should make PUT request', () => {
    const testData = { id: 1, name: 'updated' };
    const endpoint = '/test/1';

    service.put(endpoint, testData).subscribe(data => {
      expect(data).toEqual(testData);
    });

    const req = httpMock.expectOne(`${environment.apiUrl}${endpoint}`);
    expect(req.request.method).toBe('PUT');
    expect(req.request.body).toEqual(testData);
    req.flush(testData);
  });

  it('should make DELETE request', () => {
    const endpoint = '/test/1';

    service.delete(endpoint).subscribe(response => {
      expect(response).toBeTruthy();
    });

    const req = httpMock.expectOne(`${environment.apiUrl}${endpoint}`);
    expect(req.request.method).toBe('DELETE');
    req.flush({});
  });

  it('should handle HTTP errors', () => {
    const endpoint = '/test';
    const errorMessage = 'Server error';

    service.get(endpoint).subscribe({
      next: () => fail('Should have failed'),
      error: (error) => {
        expect(error.status).toBe(500);
        expect(error.statusText).toBe('Server Error');
      }
    });

    const req = httpMock.expectOne(`${environment.apiUrl}${endpoint}`);
    req.flush(errorMessage, { status: 500, statusText: 'Server Error' });
  });
});