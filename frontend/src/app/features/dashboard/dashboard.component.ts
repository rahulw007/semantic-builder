import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatGridListModule } from '@angular/material/grid-list';
import { RouterLink } from '@angular/router';

interface DashboardCard {
  title: string;
  value: string | number;
  icon: string;
  color: string;
  description: string;
  route?: string;
}

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [
    CommonModule,
    MatCardModule,
    MatIconModule,
    MatButtonModule,
    MatGridListModule,
    RouterLink
  ],
  template: `
    <div class="dashboard-container">
      <div class="page-header">
        <h1 class="page-title">Dashboard</h1>
        <p class="page-subtitle">Welcome to the AI Semantic Data Platform</p>
      </div>

      <!-- Key Metrics -->
      <div class="metrics-grid">
        <mat-card 
          *ngFor="let card of dashboardCards" 
          class="metric-card"
          [class]="'card-' + card.color">
          <mat-card-content>
            <div class="metric-content">
              <div class="metric-icon">
                <mat-icon>{{ card.icon }}</mat-icon>
              </div>
              <div class="metric-info">
                <h3 class="metric-value">{{ card.value }}</h3>
                <p class="metric-title">{{ card.title }}</p>
                <p class="metric-description">{{ card.description }}</p>
              </div>
            </div>
          </mat-card-content>
          <mat-card-actions *ngIf="card.route">
            <button mat-button [routerLink]="card.route">
              View Details
              <mat-icon>arrow_forward</mat-icon>
            </button>
          </mat-card-actions>
        </mat-card>
      </div>

      <!-- Quick Actions -->
      <div class="quick-actions-section">
        <h2>Quick Actions</h2>
        <div class="actions-grid">
          <mat-card class="action-card" routerLink="/query">
            <mat-card-content>
              <mat-icon class="action-icon">chat</mat-icon>
              <h3>Ask a Question</h3>
              <p>Use natural language to query your data</p>
            </mat-card-content>
          </mat-card>

          <mat-card class="action-card" routerLink="/builder">
            <mat-card-content>
              <mat-icon class="action-icon">build</mat-icon>
              <h3>Build a Model</h3>
              <p>Create new semantic models and metrics</p>
            </mat-card-content>
          </mat-card>

          <mat-card class="action-card" routerLink="/explorer">
            <mat-card-content>
              <mat-icon class="action-icon">explore</mat-icon>
              <h3>Explore Data</h3>
              <p>Browse existing models and relationships</p>
            </mat-card-content>
          </mat-card>
        </div>
      </div>

      <!-- Recent Activity -->
      <div class="recent-activity-section">
        <h2>Recent Activity</h2>
        <mat-card>
          <mat-card-content>
            <div class="activity-placeholder">
              <mat-icon>history</mat-icon>
              <p>Recent queries and model changes will appear here</p>
            </div>
          </mat-card-content>
        </mat-card>
      </div>
    </div>
  `,
  styles: [`
    .dashboard-container {
      max-width: 1200px;
      margin: 0 auto;
    }

    .metrics-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 24px;
      margin-bottom: 48px;
    }

    .metric-card {
      transition: transform 0.2s ease-in-out;
    }

    .metric-card:hover {
      transform: translateY(-2px);
    }

    .metric-content {
      display: flex;
      align-items: center;
      gap: 16px;
    }

    .metric-icon {
      width: 60px;
      height: 60px;
      border-radius: 50%;
      display: flex;
      align-items: center;
      justify-content: center;
    }

    .card-primary .metric-icon {
      background-color: rgba(63, 81, 181, 0.1);
      color: #3f51b5;
    }

    .card-accent .metric-icon {
      background-color: rgba(255, 64, 129, 0.1);
      color: #ff4081;
    }

    .card-success .metric-icon {
      background-color: rgba(76, 175, 80, 0.1);
      color: #4caf50;
    }

    .card-warning .metric-icon {
      background-color: rgba(255, 152, 0, 0.1);
      color: #ff9800;
    }

    .metric-icon mat-icon {
      font-size: 28px;
      width: 28px;
      height: 28px;
    }

    .metric-info {
      flex: 1;
    }

    .metric-value {
      font-size: 32px;
      font-weight: 500;
      margin: 0 0 4px 0;
      line-height: 1;
    }

    .metric-title {
      font-size: 16px;
      font-weight: 500;
      margin: 0 0 4px 0;
      color: #333;
    }

    .metric-description {
      font-size: 14px;
      color: #666;
      margin: 0;
    }

    .quick-actions-section,
    .recent-activity-section {
      margin-bottom: 48px;
    }

    .quick-actions-section h2,
    .recent-activity-section h2 {
      margin-bottom: 24px;
      color: #333;
    }

    .actions-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
      gap: 24px;
    }

    .action-card {
      cursor: pointer;
      transition: transform 0.2s ease-in-out, box-shadow 0.2s ease-in-out;
      text-align: center;
    }

    .action-card:hover {
      transform: translateY(-4px);
      box-shadow: 0 8px 16px rgba(0,0,0,0.1);
    }

    .action-icon {
      font-size: 48px;
      width: 48px;
      height: 48px;
      color: #3f51b5;
      margin-bottom: 16px;
    }

    .action-card h3 {
      margin: 0 0 8px 0;
      font-size: 18px;
      font-weight: 500;
    }

    .action-card p {
      margin: 0;
      color: #666;
      font-size: 14px;
    }

    .activity-placeholder {
      text-align: center;
      padding: 48px 24px;
      color: #999;
    }

    .activity-placeholder mat-icon {
      font-size: 48px;
      width: 48px;
      height: 48px;
      margin-bottom: 16px;
    }

    @media (max-width: 768px) {
      .metrics-grid {
        grid-template-columns: 1fr;
      }
      
      .actions-grid {
        grid-template-columns: 1fr;
      }
    }
  `]
})
export class DashboardComponent implements OnInit {
  dashboardCards: DashboardCard[] = [
    {
      title: 'Total Models',
      value: 24,
      icon: 'dataset',
      color: 'primary',
      description: 'Semantic models in catalog',
      route: '/explorer'
    },
    {
      title: 'Active Queries',
      value: 156,
      icon: 'query_stats',
      color: 'accent',
      description: 'Queries executed today',
      route: '/analytics'
    },
    {
      title: 'Data Sources',
      value: 8,
      icon: 'storage',
      color: 'success',
      description: 'Connected databases',
      route: '/admin'
    },
    {
      title: 'Cache Hit Rate',
      value: '94%',
      icon: 'speed',
      color: 'warning',
      description: 'Query performance metric'
    }
  ];

  constructor() {}

  ngOnInit(): void {
    // Load dashboard data
    this.loadDashboardData();
  }

  private loadDashboardData(): void {
    // This will be implemented when backend APIs are available
    console.log('Loading dashboard data...');
  }
}