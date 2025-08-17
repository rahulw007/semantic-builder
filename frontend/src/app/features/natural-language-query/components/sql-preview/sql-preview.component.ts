import { Component, Input, Output, EventEmitter, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { MatMenuModule } from '@angular/material/menu';
import { MatDividerModule } from '@angular/material/divider';
import { QueryResult } from '@app/shared/interfaces';

@Component({
  selector: 'app-sql-preview',
  standalone: true,
  imports: [
    CommonModule,
    MatCardModule,
    MatButtonModule,
    MatIconModule,
    MatTooltipModule,
    MatProgressSpinnerModule,
    MatSnackBarModule,
    MatMenuModule,
    MatDividerModule
  ],
  template: `
    <mat-card class="sql-preview-card">
      <!-- Header -->
      <mat-card-header class="sql-header">
        <mat-card-title>
          <mat-icon>code</mat-icon>
          Generated SQL Query
        </mat-card-title>
        <div class="header-actions">
          <button 
            mat-icon-button 
            (click)="copySQL()"
            matTooltip="Copy SQL to clipboard">
            <mat-icon>content_copy</mat-icon>
          </button>
          <button 
            mat-icon-button 
            (click)="formatSQL()"
            matTooltip="Format SQL">
            <mat-icon>auto_fix_high</mat-icon>
          </button>
          <button 
            mat-icon-button 
            [matMenuTriggerFor]="exportMenu"
            matTooltip="Export options">
            <mat-icon>more_vert</mat-icon>
          </button>
          
          <mat-menu #exportMenu="matMenu">
            <button mat-menu-item (click)="saveQuery()">
              <mat-icon>save</mat-icon>
              <span>Save Query</span>
            </button>
            <button mat-menu-item (click)="exportSQL('sql')">
              <mat-icon>download</mat-icon>
              <span>Export as .sql</span>
            </button>
            <mat-divider></mat-divider>
            <button mat-menu-item (click)="shareQuery()">
              <mat-icon>share</mat-icon>
              <span>Share Query</span>
            </button>
          </mat-menu>
        </div>
      </mat-card-header>

      <!-- SQL Content -->
      <mat-card-content class="sql-content">
        <div class="sql-editor-container">
          <pre class="sql-code" [innerHTML]="highlightedSQL"></pre>
          
          <!-- Line numbers -->
          <div class="line-numbers">
            <div 
              *ngFor="let line of getLineNumbers()" 
              class="line-number">
              {{ line }}
            </div>
          </div>
        </div>
        
        <!-- SQL Metadata -->
        <div class="sql-metadata" *ngIf="explanation">
          <div class="metadata-header">
            <mat-icon>info</mat-icon>
            <span>Query Explanation</span>
          </div>
          <p class="explanation-text">{{ explanation }}</p>
        </div>
      </mat-card-content>

      <!-- Actions -->
      <mat-card-actions class="sql-actions">
        <button 
          mat-raised-button 
          color="primary"
          (click)="executeQuery()"
          [disabled]="isExecuting || !sql"
          class="execute-button">
          <mat-icon *ngIf="!isExecuting">play_arrow</mat-icon>
          <mat-spinner *ngIf="isExecuting" diameter="18"></mat-spinner>
          {{ isExecuting ? 'Executing...' : 'Execute Query' }}
        </button>
        
        <button 
          mat-stroked-button
          (click)="validateQuery()"
          [disabled]="isValidating || !sql"
          matTooltip="Validate SQL syntax">
          <mat-icon *ngIf="!isValidating">check_circle</mat-icon>
          <mat-spinner *ngIf="isValidating" diameter="18"></mat-spinner>
          Validate
        </button>
        
        <button 
          mat-stroked-button
          (click)="explainQuery()"
          [disabled]="isExplaining || !sql"
          matTooltip="Get execution plan">
          <mat-icon *ngIf="!isExplaining">analytics</mat-icon>
          <mat-spinner *ngIf="isExplaining" diameter="18"></mat-spinner>
          Explain
        </button>
        
        <div class="action-spacer"></div>
        
        <!-- Validation Status -->
        <div class="validation-status" *ngIf="validationResult">
          <mat-icon 
            [class]="validationResult.valid ? 'valid-icon' : 'invalid-icon'">
            {{ validationResult.valid ? 'check_circle' : 'error' }}
          </mat-icon>
          <span class="status-text">
            {{ validationResult.valid ? 'Valid SQL' : 'Invalid SQL' }}
          </span>
        </div>
      </mat-card-actions>
      
      <!-- Validation Errors -->
      <div class="validation-errors" *ngIf="validationResult && !validationResult.valid">
        <div class="error-header">
          <mat-icon>error</mat-icon>
          <span>Validation Errors</span>
        </div>
        <ul class="error-list">
          <li *ngFor="let error of getErrors()">{{ error }}</li>
        </ul>
      </div>
      
      <!-- Validation Warnings -->
      <div class="validation-warnings" *ngIf="validationResult?.warnings?.length">
        <div class="warning-header">
          <mat-icon>warning</mat-icon>
          <span>Warnings</span>
        </div>
        <ul class="warning-list">
          <li *ngFor="let warning of getWarnings()">{{ warning }}</li>
        </ul>
      </div>
    </mat-card>
  `,
  styleUrls: ['./sql-preview.component.scss']
})
export class SqlPreviewComponent implements OnInit {
  @Input() sql: string = '';
  @Input() explanation?: string;
  @Input() isExecuting: boolean = false;
  
  @Output() execute = new EventEmitter<void>();
  @Output() copy = new EventEmitter<void>();
  @Output() save = new EventEmitter<{ name: string; description: string }>();
  @Output() export = new EventEmitter<{ format: string; filename: string }>();

  highlightedSQL: string = '';
  isValidating: boolean = false;
  isExplaining: boolean = false;
  validationResult?: { valid: boolean; errors?: string[]; warnings?: string[] };

  constructor(private snackBar: MatSnackBar) {}

  ngOnInit(): void {
    this.updateHighlighting();
  }

  ngOnChanges(): void {
    this.updateHighlighting();
  }

  private updateHighlighting(): void {
    if (!this.sql) {
      this.highlightedSQL = '';
      return;
    }
    
    // Simple SQL syntax highlighting
    this.highlightedSQL = this.highlightSQL(this.sql);
  }

  private highlightSQL(sql: string): string {
    // SQL keywords
    const keywords = [
      'SELECT', 'FROM', 'WHERE', 'JOIN', 'INNER', 'LEFT', 'RIGHT', 'FULL', 'OUTER',
      'ON', 'GROUP', 'BY', 'ORDER', 'HAVING', 'LIMIT', 'OFFSET', 'UNION', 'ALL',
      'DISTINCT', 'AS', 'AND', 'OR', 'NOT', 'IN', 'EXISTS', 'BETWEEN', 'LIKE',
      'IS', 'NULL', 'TRUE', 'FALSE', 'CASE', 'WHEN', 'THEN', 'ELSE', 'END',
      'COUNT', 'SUM', 'AVG', 'MIN', 'MAX', 'COALESCE', 'CAST', 'EXTRACT',
      'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'ALTER', 'DROP', 'TABLE', 'VIEW',
      'INDEX', 'DATABASE', 'SCHEMA'
    ];

    let highlighted = sql;

    // Highlight keywords
    keywords.forEach(keyword => {
      const regex = new RegExp(`\\b${keyword}\\b`, 'gi');
      highlighted = highlighted.replace(regex, `<span class="sql-keyword">${keyword}</span>`);
    });

    // Highlight strings
    highlighted = highlighted.replace(/'([^']*)'/g, '<span class="sql-string">\'$1\'</span>');
    highlighted = highlighted.replace(/"([^"]*)"/g, '<span class="sql-string">"$1"</span>');

    // Highlight numbers
    highlighted = highlighted.replace(/\b\d+(\.\d+)?\b/g, '<span class="sql-number">$&</span>');

    // Highlight comments
    highlighted = highlighted.replace(/--.*$/gm, '<span class="sql-comment">$&</span>');
    highlighted = highlighted.replace(/\/\*[\s\S]*?\*\//g, '<span class="sql-comment">$&</span>');

    return highlighted;
  }

  getLineNumbers(): number[] {
    if (!this.sql) return [];
    const lines = this.sql.split('\n').length;
    return Array.from({ length: lines }, (_, i) => i + 1);
  }

  copySQL(): void {
    if (!this.sql) return;
    
    navigator.clipboard.writeText(this.sql).then(() => {
      this.snackBar.open('SQL copied to clipboard', 'Close', {
        duration: 2000
      });
      this.copy.emit();
    }).catch(() => {
      this.snackBar.open('Failed to copy SQL', 'Close', {
        duration: 2000,
        panelClass: ['error-snackbar']
      });
    });
  }

  formatSQL(): void {
    if (!this.sql) return;
    
    // Simple SQL formatting
    let formatted = this.sql
      .replace(/\s+/g, ' ')
      .replace(/,/g, ',\n  ')
      .replace(/\bFROM\b/gi, '\nFROM')
      .replace(/\bWHERE\b/gi, '\nWHERE')
      .replace(/\bJOIN\b/gi, '\nJOIN')
      .replace(/\bGROUP BY\b/gi, '\nGROUP BY')
      .replace(/\bORDER BY\b/gi, '\nORDER BY')
      .replace(/\bHAVING\b/gi, '\nHAVING')
      .replace(/\bLIMIT\b/gi, '\nLIMIT');

    this.sql = formatted.trim();
    this.updateHighlighting();
    
    this.snackBar.open('SQL formatted', 'Close', {
      duration: 2000
    });
  }

  executeQuery(): void {
    if (!this.sql) return;
    this.execute.emit();
  }

  validateQuery(): void {
    if (!this.sql) return;
    
    this.isValidating = true;
    
    // Simulate validation (in real app, this would call the backend)
    setTimeout(() => {
      // Simple validation - check for basic SQL structure
      const hasSelect = /\bSELECT\b/i.test(this.sql);
      const hasFrom = /\bFROM\b/i.test(this.sql);
      
      if (hasSelect && hasFrom) {
        this.validationResult = { valid: true };
        this.snackBar.open('SQL is valid', 'Close', {
          duration: 2000,
          panelClass: ['success-snackbar']
        });
      } else {
        this.validationResult = {
          valid: false,
          errors: [
            !hasSelect ? 'Missing SELECT clause' : '',
            !hasFrom ? 'Missing FROM clause' : ''
          ].filter(Boolean)
        };
      }
      
      this.isValidating = false;
    }, 1000);
  }

  explainQuery(): void {
    if (!this.sql) return;
    
    this.isExplaining = true;
    
    // Simulate explain plan (in real app, this would call the backend)
    setTimeout(() => {
      this.snackBar.open('Execution plan generated', 'Close', {
        duration: 2000
      });
      this.isExplaining = false;
    }, 1500);
  }

  saveQuery(): void {
    // This would typically open a dialog to get name and description
    const name = prompt('Enter query name:');
    if (name) {
      const description = prompt('Enter query description (optional):') || '';
      this.save.emit({ name, description });
    }
  }

  exportSQL(format: string): void {
    const timestamp = new Date().toISOString().slice(0, 19).replace(/:/g, '-');
    const filename = `query_${timestamp}.${format}`;
    this.export.emit({ format, filename });
    
    // Create and download file
    const blob = new Blob([this.sql], { type: 'text/plain' });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.click();
    window.URL.revokeObjectURL(url);
    
    this.snackBar.open(`Query exported as ${filename}`, 'Close', {
      duration: 3000
    });
  }

  shareQuery(): void {
    // This would typically generate a shareable link
    this.snackBar.open('Share functionality coming soon', 'Close', {
      duration: 2000
    });
  }

  getErrors(): string[] {
    return this.validationResult?.errors || [];
  }

  getWarnings(): string[] {
    return this.validationResult?.warnings || [];
  }
}