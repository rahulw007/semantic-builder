import { Component } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-analytics',
  standalone: true,
  imports: [CommonModule, MatCardModule, MatIconModule, MatButtonModule],
  template: `
    <div class="page-container">
      <div class="page-header">
        <h1 class="page-title">Analytics</h1>
        <p class="page-subtitle">Data insights and performance metrics</p>
      </div>

      <mat-card>
        <mat-card-header>
          <mat-icon mat-card-avatar>analytics</mat-icon>
          <mat-card-title>Analytics Dashboard</mat-card-title>
          <mat-card-subtitle>Coming soon in future tasks</mat-card-subtitle>
        </mat-card-header>
        <mat-card-content>
          <p>The analytics component will provide comprehensive insights including:</p>
          <ul>
            <li>Query performance metrics</li>
            <li>Data usage patterns</li>
            <li>Model popularity statistics</li>
            <li>System performance dashboards</li>
            <li>User activity reports</li>
          </ul>
        </mat-card-content>
      </mat-card>
    </div>
  `
})
export class AnalyticsComponent {}