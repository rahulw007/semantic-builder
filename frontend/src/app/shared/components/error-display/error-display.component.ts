import { Component, Input, Output, EventEmitter } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { CommonModule } from '@angular/common';

export interface ErrorInfo {
  title?: string;
  message: string;
  details?: string;
  code?: string;
  retryable?: boolean;
}

@Component({
  selector: 'app-error-display',
  standalone: true,
  imports: [CommonModule, MatCardModule, MatButtonModule, MatIconModule],
  template: `
    <mat-card class="error-card">
      <mat-card-header>
        <mat-icon mat-card-avatar class="error-icon">error</mat-icon>
        <mat-card-title>{{ error.title || 'Error' }}</mat-card-title>
        <mat-card-subtitle *ngIf="error.code">Error Code: {{ error.code }}</mat-card-subtitle>
      </mat-card-header>
      
      <mat-card-content>
        <p class="error-message">{{ error.message }}</p>
        
        <div *ngIf="error.details && showDetails" class="error-details">
          <h4>Details:</h4>
          <pre>{{ error.details }}</pre>
        </div>
        
        <div *ngIf="error.details && !showDetails" class="details-toggle">
          <button mat-button (click)="toggleDetails()">
            <mat-icon>expand_more</mat-icon>
            Show Details
          </button>
        </div>
      </mat-card-content>
      
      <mat-card-actions>
        <button 
          *ngIf="error.retryable" 
          mat-raised-button 
          color="primary" 
          (click)="onRetry()">
          <mat-icon>refresh</mat-icon>
          Retry
        </button>
        
        <button mat-button (click)="onDismiss()">
          Dismiss
        </button>
        
        <button 
          *ngIf="error.details && showDetails" 
          mat-button 
          (click)="toggleDetails()">
          <mat-icon>expand_less</mat-icon>
          Hide Details
        </button>
      </mat-card-actions>
    </mat-card>
  `,
  styles: [`
    .error-card {
      margin: 16px 0;
      border-left: 4px solid #f44336;
    }
    
    .error-icon {
      color: #f44336;
      background-color: transparent;
    }
    
    .error-message {
      margin: 16px 0;
      font-size: 16px;
    }
    
    .error-details {
      margin-top: 16px;
      padding: 12px;
      background-color: #f5f5f5;
      border-radius: 4px;
    }
    
    .error-details h4 {
      margin: 0 0 8px 0;
      font-size: 14px;
      font-weight: 500;
    }
    
    .error-details pre {
      margin: 0;
      font-size: 12px;
      white-space: pre-wrap;
      word-break: break-word;
    }
    
    .details-toggle {
      margin-top: 16px;
    }
    
    mat-card-actions {
      display: flex;
      gap: 8px;
    }
  `]
})
export class ErrorDisplayComponent {
  @Input() error!: ErrorInfo;
  @Output() retry = new EventEmitter<void>();
  @Output() dismiss = new EventEmitter<void>();

  showDetails = false;

  toggleDetails(): void {
    this.showDetails = !this.showDetails;
  }

  onRetry(): void {
    this.retry.emit();
  }

  onDismiss(): void {
    this.dismiss.emit();
  }
}