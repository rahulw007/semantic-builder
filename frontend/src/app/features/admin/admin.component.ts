import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterOutlet, RouterLink, RouterLinkActive } from '@angular/router';
import { MatTabsModule } from '@angular/material/tabs';
import { MatIconModule } from '@angular/material/icon';

@Component({
  selector: 'app-admin',
  standalone: true,
  imports: [CommonModule, RouterOutlet, RouterLink, RouterLinkActive, MatTabsModule, MatIconModule],
  template: `
    <div class="admin-container">
      <div class="page-header">
        <h1 class="page-title">Administration</h1>
        <p class="page-subtitle">System administration and configuration</p>
      </div>

      <nav mat-tab-nav-bar>
        <a mat-tab-link routerLink="overview" routerLinkActive #rla1="routerLinkActive" [active]="rla1.isActive">
          <mat-icon>dashboard</mat-icon>
          Overview
        </a>
        <a mat-tab-link routerLink="users" routerLinkActive #rla2="routerLinkActive" [active]="rla2.isActive">
          <mat-icon>people</mat-icon>
          Users
        </a>
        <a mat-tab-link routerLink="connections" routerLinkActive #rla3="routerLinkActive" [active]="rla3.isActive">
          <mat-icon>storage</mat-icon>
          Connections
        </a>
        <a mat-tab-link routerLink="settings" routerLinkActive #rla4="routerLinkActive" [active]="rla4.isActive">
          <mat-icon>settings</mat-icon>
          Settings
        </a>
      </nav>

      <div class="admin-content">
        <router-outlet></router-outlet>
      </div>
    </div>
  `,
  styles: [`
    .admin-container {
      max-width: 1200px;
      margin: 0 auto;
    }

    .admin-content {
      margin-top: 24px;
    }

    .mat-mdc-tab-link {
      display: flex;
      align-items: center;
      gap: 8px;
    }
  `]
})
export class AdminComponent {}