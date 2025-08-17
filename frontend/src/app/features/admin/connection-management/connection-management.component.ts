import { Component } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-connection-management',
  standalone: true,
  imports: [CommonModule, MatCardModule, MatIconModule],
  template: `
    <mat-card>
      <mat-card-header>
        <mat-icon mat-card-avatar>storage</mat-icon>
        <mat-card-title>Connection Management</mat-card-title>
        <mat-card-subtitle>Configure database connections and data sources</mat-card-subtitle>
      </mat-card-header>
      <mat-card-content>
        <p>Connection management interface will be implemented in future tasks.</p>
      </mat-card-content>
    </mat-card>
  `
})
export class ConnectionManagementComponent {}