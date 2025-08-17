import { Component } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-system-settings',
  standalone: true,
  imports: [CommonModule, MatCardModule, MatIconModule],
  template: `
    <mat-card>
      <mat-card-header>
        <mat-icon mat-card-avatar>settings</mat-icon>
        <mat-card-title>System Settings</mat-card-title>
        <mat-card-subtitle>Configure system-wide settings and preferences</mat-card-subtitle>
      </mat-card-header>
      <mat-card-content>
        <p>System settings interface will be implemented in future tasks.</p>
      </mat-card-content>
    </mat-card>
  `
})
export class SystemSettingsComponent {}