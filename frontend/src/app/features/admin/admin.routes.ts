import { Routes } from '@angular/router';

export const adminRoutes: Routes = [
  {
    path: '',
    loadComponent: () => import('./admin.component').then(m => m.AdminComponent),
    children: [
      {
        path: '',
        redirectTo: 'overview',
        pathMatch: 'full'
      },
      {
        path: 'overview',
        loadComponent: () => import('./admin-overview/admin-overview.component').then(m => m.AdminOverviewComponent)
      },
      {
        path: 'users',
        loadComponent: () => import('./user-management/user-management.component').then(m => m.UserManagementComponent)
      },
      {
        path: 'connections',
        loadComponent: () => import('./connection-management/connection-management.component').then(m => m.ConnectionManagementComponent)
      },
      {
        path: 'settings',
        loadComponent: () => import('./system-settings/system-settings.component').then(m => m.SystemSettingsComponent)
      }
    ]
  }
];