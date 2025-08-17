import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: '',
    redirectTo: '/dashboard',
    pathMatch: 'full'
  },
  {
    path: 'dashboard',
    loadComponent: () => import('./features/dashboard/dashboard.component').then(m => m.DashboardComponent),
    title: 'Dashboard - AI Semantic Data Platform'
  },
  {
    path: 'explorer',
    loadComponent: () => import('./features/model-explorer/model-explorer.component').then(m => m.ModelExplorerComponent),
    title: 'Model Explorer - AI Semantic Data Platform'
  },
  {
    path: 'builder',
    loadComponent: () => import('./features/model-builder/model-builder.component').then(m => m.ModelBuilderComponent),
    title: 'Model Builder - AI Semantic Data Platform'
  },
  {
    path: 'query',
    loadComponent: () => import('./features/natural-language-query/natural-language-query.component').then(m => m.NaturalLanguageQueryComponent),
    title: 'Natural Language Query - AI Semantic Data Platform'
  },
  {
    path: 'analytics',
    loadComponent: () => import('./features/analytics/analytics.component').then(m => m.AnalyticsComponent),
    title: 'Analytics - AI Semantic Data Platform'
  },
  {
    path: 'admin',
    loadChildren: () => import('./features/admin/admin.routes').then(m => m.adminRoutes),
    title: 'Administration - AI Semantic Data Platform'
  },
  {
    path: 'auth',
    loadChildren: () => import('./features/auth/auth.routes').then(m => m.authRoutes)
  },
  {
    path: '**',
    loadComponent: () => import('./features/not-found/not-found.component').then(m => m.NotFoundComponent),
    title: 'Page Not Found - AI Semantic Data Platform'
  }
];