import { TestBed } from '@angular/core/testing';
import { HttpClientTestingModule } from '@angular/common/http/testing';
import { Router } from '@angular/router';
import { AuthService } from './auth.service';
import { ApiService } from './api.service';
import { User, LoginRequest, LoginResponse } from '../../shared/interfaces/auth.interface';

describe('AuthService', () => {
  let service: AuthService;
  let apiService: jasmine.SpyObj<ApiService>;
  let router: jasmine.SpyObj<Router>;

  const mockUser: User = {
    id: '1',
    username: 'testuser',
    email: 'test@example.com',
    firstName: 'Test',
    lastName: 'User',
    roles: ['analyst'],
    permissions: ['read_catalog', 'execute_query']
  };

  const mockLoginRequest: LoginRequest = {
    username: 'testuser',
    password: 'password123'
  };

  const mockLoginResponse: LoginResponse = {
    user: mockUser,
    token: 'jwt-token-123',
    refreshToken: 'refresh-token-123',
    expiresIn: 3600
  };

  beforeEach(() => {
    const apiServiceSpy = jasmine.createSpyObj('ApiService', ['post', 'get']);
    const routerSpy = jasmine.createSpyObj('Router', ['navigate']);

    TestBed.configureTestingModule({
      imports: [HttpClientTestingModule],
      providers: [
        AuthService,
        { provide: ApiService, useValue: apiServiceSpy },
        { provide: Router, useValue: routerSpy }
      ]
    });

    service = TestBed.inject(AuthService);
    apiService = TestBed.inject(ApiService) as jasmine.SpyObj<ApiService>;
    router = TestBed.inject(Router) as jasmine.SpyObj<Router>;

    // Clear localStorage before each test
    localStorage.clear();
  });

  afterEach(() => {
    localStorage.clear();
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });

  describe('Authentication', () => {
    it('should login successfully', async () => {
      apiService.post.and.returnValue(Promise.resolve(mockLoginResponse));

      const result = await service.login(mockLoginRequest);

      expect(result).toEqual(mockLoginResponse);
      expect(apiService.post).toHaveBeenCalledWith('/auth/login/', mockLoginRequest);
      expect(localStorage.getItem('token')).toBe('jwt-token-123');
      expect(localStorage.getItem('refreshToken')).toBe('refresh-token-123');
    });

    it('should logout successfully', () => {
      // Set up logged in state
      localStorage.setItem('token', 'jwt-token-123');
      localStorage.setItem('user', JSON.stringify(mockUser));
      service['currentUserSubject'].next(mockUser);

      service.logout();

      expect(localStorage.getItem('token')).toBeNull();
      expect(localStorage.getItem('user')).toBeNull();
      expect(service.currentUser).toBeNull();
      expect(router.navigate).toHaveBeenCalledWith(['/login']);
    });

    it('should refresh token', async () => {
      const newToken = 'new-jwt-token-123';
      localStorage.setItem('refreshToken', 'refresh-token-123');
      apiService.post.and.returnValue(Promise.resolve({ token: newToken }));

      const result = await service.refreshToken();

      expect(result).toBe(newToken);
      expect(apiService.post).toHaveBeenCalledWith('/auth/refresh/', {
        refreshToken: 'refresh-token-123'
      });
      expect(localStorage.getItem('token')).toBe(newToken);
    });
  });

  describe('User State', () => {
    it('should return current user', () => {
      service['currentUserSubject'].next(mockUser);
      expect(service.currentUser).toEqual(mockUser);
    });

    it('should check if user is authenticated', () => {
      // Not authenticated
      expect(service.isAuthenticated()).toBeFalse();

      // Authenticated
      localStorage.setItem('token', 'jwt-token-123');
      expect(service.isAuthenticated()).toBeTrue();
    });

    it('should get user profile', async () => {
      apiService.get.and.returnValue(Promise.resolve(mockUser));

      const result = await service.getUserProfile();

      expect(result).toEqual(mockUser);
      expect(apiService.get).toHaveBeenCalledWith('/auth/profile/');
    });

    it('should update user profile', async () => {
      const updatedUser = { ...mockUser, firstName: 'Updated' };
      apiService.post.and.returnValue(Promise.resolve(updatedUser));

      const result = await service.updateUserProfile(updatedUser);

      expect(result).toEqual(updatedUser);
      expect(apiService.post).toHaveBeenCalledWith('/auth/profile/', updatedUser);
    });
  });

  describe('Permissions', () => {
    beforeEach(() => {
      service['currentUserSubject'].next(mockUser);
    });

    it('should check if user has permission', () => {
      expect(service.hasPermission('read_catalog')).toBeTrue();
      expect(service.hasPermission('admin_access')).toBeFalse();
    });

    it('should check if user has role', () => {
      expect(service.hasRole('analyst')).toBeTrue();
      expect(service.hasRole('admin')).toBeFalse();
    });

    it('should check if user has any of the specified roles', () => {
      expect(service.hasAnyRole(['analyst', 'admin'])).toBeTrue();
      expect(service.hasAnyRole(['admin', 'superuser'])).toBeFalse();
    });
  });

  describe('Token Management', () => {
    it('should get token from localStorage', () => {
      localStorage.setItem('token', 'jwt-token-123');
      expect(service.getToken()).toBe('jwt-token-123');
    });

    it('should return null when no token exists', () => {
      expect(service.getToken()).toBeNull();
    });

    it('should check if token is expired', () => {
      // Mock a token that expires in the future
      const futureTime = Math.floor(Date.now() / 1000) + 3600;
      const token = `header.${btoa(JSON.stringify({ exp: futureTime }))}.signature`;
      localStorage.setItem('token', token);
      expect(service.isTokenExpired()).toBeFalse();

      // Mock an expired token
      const pastTime = Math.floor(Date.now() / 1000) - 3600;
      const expiredToken = `header.${btoa(JSON.stringify({ exp: pastTime }))}.signature`;
      localStorage.setItem('token', expiredToken);
      expect(service.isTokenExpired()).toBeTrue();
    });
  });

  describe('Password Management', () => {
    it('should change password', async () => {
      const passwordData = {
        currentPassword: 'oldpass',
        newPassword: 'newpass',
        confirmPassword: 'newpass'
      };
      apiService.post.and.returnValue(Promise.resolve({ success: true }));

      const result = await service.changePassword(passwordData);

      expect(result).toEqual({ success: true });
      expect(apiService.post).toHaveBeenCalledWith('/auth/change-password/', passwordData);
    });

    it('should request password reset', async () => {
      const email = 'test@example.com';
      apiService.post.and.returnValue(Promise.resolve({ success: true }));

      const result = await service.requestPasswordReset(email);

      expect(result).toEqual({ success: true });
      expect(apiService.post).toHaveBeenCalledWith('/auth/password-reset/', { email });
    });
  });
});