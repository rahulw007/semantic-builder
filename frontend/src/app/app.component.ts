import { Component, OnInit } from '@angular/core';
import { RouterOutlet, RouterLink, Router, NavigationEnd } from '@angular/router';
import { CommonModule } from '@angular/common';
import { MatToolbarModule } from '@angular/material/toolbar';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatMenuModule } from '@angular/material/menu';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatListModule } from '@angular/material/list';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatBadgeModule } from '@angular/material/badge';
import { filter } from 'rxjs/operators';
import { AuthService } from './core/services/auth.service';
import { environment } from '@environments/environment';

interface NavigationItem {
  path: string;
  label: string;
  icon: string;
  description: string;
}

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [
    CommonModule,
    RouterOutlet,
    RouterLink,
    MatToolbarModule,
    MatButtonModule,
    MatIconModule,
    MatMenuModule,
    MatSidenavModule,
    MatListModule,
    MatTooltipModule,
    MatBadgeModule
  ],
  template: `
    <div class="app-container">
      <!-- Main Toolbar -->
      <mat-toolbar color="primary" class="app-toolbar">
        <button 
          mat-icon-button 
          (click)="toggleSidenav()"
          matTooltip="Toggle Navigation"
          class="menu-button">
          <mat-icon>menu</mat-icon>
        </button>
        
        <span class="app-title">{{ environment.appName }}</span>
        
        <div class="toolbar-spacer"></div>
        
        <!-- Quick Actions -->
        <button 
          mat-icon-button 
          routerLink="/query"
          matTooltip="New Query"
          class="quick-action">
          <mat-icon>add</mat-icon>
        </button>
        
        <button 
          mat-icon-button 
          matTooltip="Notifications"
          [matBadge]="notificationCount"
          matBadgeColor="accent"
          [matBadgeHidden]="notificationCount === 0"
          class="quick-action">
          <mat-icon>notifications</mat-icon>
        </button>
        
        <!-- User Menu -->
        <button 
          mat-icon-button 
          [matMenuTriggerFor]="userMenu"
          matTooltip="User Menu"
          class="user-button">
          <mat-icon>account_circle</mat-icon>
        </button>
        
        <mat-menu #userMenu="matMenu">
          <button mat-menu-item>
            <mat-icon>person</mat-icon>
            <span>Profile</span>
          </button>
          <button mat-menu-item>
            <mat-icon>settings</mat-icon>
            <span>Settings</span>
          </button>
          <mat-divider></mat-divider>
          <button mat-menu-item (click)="logout()">
            <mat-icon>logout</mat-icon>
            <span>Logout</span>
          </button>
        </mat-menu>
      </mat-toolbar>

      <!-- Side Navigation -->
      <mat-sidenav-container class="sidenav-container">
        <mat-sidenav 
          #sidenav 
          mode="side" 
          opened="true"
          class="app-sidenav">
          
          <div class="sidenav-header">
            <h3>Navigation</h3>
          </div>
          
          <mat-nav-list>
            <a 
              mat-list-item 
              *ngFor="let item of navigationItems"
              [routerLink]="item.path"
              routerLinkActive="active-nav-item"
              [matTooltip]="item.description"
              matTooltipPosition="right">
              <mat-icon matListItemIcon>{{ item.icon }}</mat-icon>
              <span matListItemTitle>{{ item.label }}</span>
            </a>
          </mat-nav-list>
          
          <div class="sidenav-footer">
            <mat-divider></mat-divider>
            <div class="version-info">
              <small>Version {{ environment.version }}</small>
            </div>
          </div>
        </mat-sidenav>

        <!-- Main Content -->
        <mat-sidenav-content class="main-content">
          <div class="content-container">
            <!-- Breadcrumb -->
            <nav class="breadcrumb" *ngIf="currentPageTitle">
              <span class="breadcrumb-item">{{ currentPageTitle }}</span>
            </nav>
            
            <!-- Router Outlet -->
            <router-outlet></router-outlet>
          </div>
        </mat-sidenav-content>
      </mat-sidenav-container>
    </div>
  `,
  styles: [`
    .app-container {
      height: 100vh;
      display: flex;
      flex-direction: column;
    }
    
    .app-toolbar {
      position: sticky;
      top: 0;
      z-index: 1000;
      box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    
    .menu-button {
      margin-right: 16px;
    }
    
    .app-title {
      font-size: 20px;
      font-weight: 500;
    }
    
    .toolbar-spacer {
      flex: 1 1 auto;
    }
    
    .quick-action {
      margin-left: 8px;
    }
    
    .user-button {
      margin-left: 16px;
    }
    
    .sidenav-container {
      flex: 1;
    }
    
    .app-sidenav {
      width: 280px;
      border-right: 1px solid #e0e0e0;
    }
    
    .sidenav-header {
      padding: 16px;
      border-bottom: 1px solid #e0e0e0;
      background-color: #fafafa;
    }
    
    .sidenav-header h3 {
      margin: 0;
      font-size: 16px;
      font-weight: 500;
      color: #666;
    }
    
    .sidenav-footer {
      position: absolute;
      bottom: 0;
      left: 0;
      right: 0;
      padding: 16px;
    }
    
    .version-info {
      text-align: center;
      color: #999;
      margin-top: 8px;
    }
    
    .active-nav-item {
      background-color: rgba(63, 81, 181, 0.1) !important;
      color: #3f51b5 !important;
    }
    
    .active-nav-item mat-icon {
      color: #3f51b5 !important;
    }
    
    .main-content {
      background-color: #fafafa;
    }
    
    .content-container {
      padding: 24px;
      min-height: calc(100vh - 64px);
    }
    
    .breadcrumb {
      margin-bottom: 24px;
      padding: 8px 0;
      border-bottom: 1px solid #e0e0e0;
    }
    
    .breadcrumb-item {
      font-size: 14px;
      color: #666;
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }
    
    @media (max-width: 768px) {
      .app-sidenav {
        width: 100%;
      }
      
      .content-container {
        padding: 16px;
      }
    }
  `]
})
export class AppComponent implements OnInit {
  title = 'AI Semantic Data Platform';
  environment = environment;
  notificationCount = 0;
  currentPageTitle = '';
  
  navigationItems: NavigationItem[] = [
    {
      path: '/dashboard',
      label: 'Dashboard',
      icon: 'dashboard',
      description: 'Overview and key metrics'
    },
    {
      path: '/explorer',
      label: 'Model Explorer',
      icon: 'explore',
      description: 'Browse and explore semantic models'
    },
    {
      path: '/builder',
      label: 'Model Builder',
      icon: 'build',
      description: 'Create and edit semantic models'
    },
    {
      path: '/query',
      label: 'Natural Language Query',
      icon: 'chat',
      description: 'Ask questions in plain English'
    },
    {
      path: '/analytics',
      label: 'Analytics',
      icon: 'analytics',
      description: 'Data insights and reports'
    },
    {
      path: '/admin',
      label: 'Administration',
      icon: 'admin_panel_settings',
      description: 'System administration and settings'
    }
  ];

  constructor(
    private router: Router,
    private authService: AuthService
  ) {}

  ngOnInit(): void {
    // Listen to route changes to update page title
    this.router.events
      .pipe(filter(event => event instanceof NavigationEnd))
      .subscribe((event) => {
        if (event instanceof NavigationEnd) {
          this.updatePageTitle(event.url);
        }
      });
  }

  toggleSidenav(): void {
    // This will be implemented when we add ViewChild for sidenav
    console.log('Toggle sidenav');
  }

  logout(): void {
    this.authService.logout().subscribe({
      next: () => {
        this.router.navigate(['/login']);
      },
      error: (error) => {
        console.error('Logout error:', error);
      }
    });
  }

  private updatePageTitle(url: string): void {
    const item = this.navigationItems.find(nav => url.startsWith(nav.path));
    this.currentPageTitle = item ? item.label : '';
  }
}