import { Component } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-admin-overview',
  standalone: true,
  imports: [CommonModule, MatCardModule, MatIconModule],
  template: `
    <mat-card>
      <mat-card-header>
        <mat-icon mat-card-avatar>admin_panel_settings</mat-icon>
        <mat-card-title>System Overview</mat-card-title>
        <mat-card-subtitle>Administrative dashboard and system status</mat-card-subtitle>
      </mat-card-header>
      <mat-card-content>
        <p>Administrative overview will be implemented in future tasks.</p>
      </mat-card-content>
    </mat-card>
  `
})
export class AdminOverviewComponent {}