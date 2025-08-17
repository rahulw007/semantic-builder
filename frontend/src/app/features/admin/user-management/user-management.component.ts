import { Component } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-user-management',
  standalone: true,
  imports: [CommonModule, MatCardModule, MatIconModule],
  template: `
    <mat-card>
      <mat-card-header>
        <mat-icon mat-card-avatar>people</mat-icon>
        <mat-card-title>User Management</mat-card-title>
        <mat-card-subtitle>Manage users, roles, and permissions</mat-card-subtitle>
      </mat-card-header>
      <mat-card-content>
        <p>User management interface will be implemented in future tasks.</p>
      </mat-card-content>
    </mat-card>
  `
})
export class UserManagementComponent {}