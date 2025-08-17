import { Component, Input, Output, EventEmitter, OnInit, ViewChild } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatTableModule, MatTableDataSource } from '@angular/material/table';
import { MatPaginatorModule, MatPaginator } from '@angular/material/paginator';
import { MatSortModule, MatSort } from '@angular/material/sort';
import { MatChipsModule } from '@angular/material/chips';
import { MatMenuModule } from '@angular/material/menu';
import { MatDividerModule } from '@angular/material/divider';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { QueryResult, ColumnMetadata } from '@app/shared/interfaces';

@Component({
  selector: 'app-query-results',
  standalone: true,
  imports: [
    CommonModule,
    MatCardModule,
    MatButtonModule,
    MatIconModule,
    MatTooltipModule,
    MatTableModule,
    MatPaginatorModule,
    MatSortModule,
    MatChipsModule,
    MatMenuModule,
    MatDividerModule,
    MatSnackBarModule
  ],
  template: `
    <mat-card class="results-card" *ngIf="queryResult">
      <!-- Header -->
      <mat-card-header class="results-header">
        <mat-card-title>
          <mat-icon>table_view</mat-icon>
          Query Results
        </mat-card-title>
        <div class="header-actions">
          <button 
            mat-icon-button 
            [matMenuTriggerFor]="exportMenu"
            matTooltip="Export results">
            <mat-icon>download</mat-icon>
          </button>
          <button 
            mat-icon-button 
            (click)="refreshResults()"
            matTooltip="Refresh results">
            <mat-icon>refresh</mat-icon>
          </button>
          <button 
            mat-icon-button 
            [matMenuTriggerFor]="viewMenu"
            matTooltip="View options">
            <mat-icon>more_vert</mat-icon>
          </button>
          
          <mat-menu #exportMenu="matMenu">
            <button mat-menu-item (click)="exportResults('csv')">
              <mat-icon>description</mat-icon>
              <span>Export as CSV</span>
            </button>
            <button mat-menu-item (click)="exportResults('excel')">
              <mat-icon>table_chart</mat-icon>
              <span>Export as Excel</span>
            </button>
            <button mat-menu-item (click)="exportResults('json')">
              <mat-icon>code</mat-icon>
              <span>Export as JSON</span>
            </button>
          </mat-menu>
          
          <mat-menu #viewMenu="matMenu">
            <button mat-menu-item (click)="toggleFullscreen()">
              <mat-icon>{{ isFullscreen ? 'fullscreen_exit' : 'fullscreen' }}</mat-icon>
              <span>{{ isFullscreen ? 'Exit Fullscreen' : 'Fullscreen' }}</span>
            </button>
            <mat-divider></mat-divider>
            <button mat-menu-item (click)="showColumnInfo()">
              <mat-icon>info</mat-icon>
              <span>Column Information</span>
            </button>
          </mat-menu>
        </div>
      </mat-card-header>

      <!-- Results Summary -->
      <div class="results-summary">
        <mat-chip-listbox>
          <mat-chip-option>
            <mat-icon>table_rows</mat-icon>
            {{ queryResult.metadata.rowCount | number }} rows
          </mat-chip-option>
          <mat-chip-option>
            <mat-icon>view_column</mat-icon>
            {{ queryResult.metadata.columns.length }} columns
          </mat-chip-option>
          <mat-chip-option>
            <mat-icon>timer</mat-icon>
            {{ queryResult.executionStats.executionTime }}ms
          </mat-chip-option>
          <mat-chip-option>
            <mat-icon>storage</mat-icon>
            {{ formatBytes(queryResult.executionStats.bytesProcessed) }}
          </mat-chip-option>
          <mat-chip-option *ngIf="queryResult.cacheInfo.cached">
            <mat-icon>cached</mat-icon>
            Cached Result
          </mat-chip-option>
          <mat-chip-option>
            <mat-icon>dns</mat-icon>
            {{ queryResult.metadata.engine }}
          </mat-chip-option>
        </mat-chip-listbox>
      </div>

      <!-- Data Table -->
      <mat-card-content class="results-content" [class.fullscreen]="isFullscreen">
        <div class="table-container">
          <table 
            mat-table 
            [dataSource]="dataSource" 
            matSort
            class="results-table">
            
            <!-- Dynamic columns -->
            <ng-container 
              *ngFor="let column of displayedColumns; trackBy: trackByColumn"
              [matColumnDef]="column">
              <th mat-header-cell *matHeaderCellDef mat-sort-header>
                <div class="column-header">
                  <span class="column-name">{{ column }}</span>
                  <span class="column-type">{{ getColumnType(column) }}</span>
                </div>
              </th>
              <td mat-cell *matCellDef="let row">
                <div class="cell-content" [ngClass]="getCellClass(column, row[column])">
                  {{ formatCellValue(column, row[column]) }}
                </div>
              </td>
            </ng-container>

            <tr mat-header-row *matHeaderRowDef="displayedColumns; sticky: true"></tr>
            <tr mat-row *matRowDef="let row; columns: displayedColumns;"></tr>
          </table>
          
          <!-- No data message -->
          <div class="no-data" *ngIf="queryResult.data.length === 0">
            <mat-icon>inbox</mat-icon>
            <h3>No Results Found</h3>
            <p>Your query returned no data. Try adjusting your filters or criteria.</p>
          </div>
        </div>

        <!-- Pagination -->
        <mat-paginator 
          #paginator
          [pageSizeOptions]="[10, 25, 50, 100]"
          [pageSize]="25"
          showFirstLastButtons
          class="results-paginator">
        </mat-paginator>
      </mat-card-content>

      <!-- Column Information Panel -->
      <div class="column-info-panel" *ngIf="showColumnDetails">
        <div class="panel-header">
          <h4>Column Information</h4>
          <button mat-icon-button (click)="showColumnDetails = false">
            <mat-icon>close</mat-icon>
          </button>
        </div>
        <div class="column-list">
          <div 
            *ngFor="let column of queryResult.metadata.columns"
            class="column-item">
            <div class="column-name">{{ column.name }}</div>
            <div class="column-details">
              <span class="column-type">{{ column.dataType }}</span>
              <span class="column-nullable" *ngIf="column.nullable">Nullable</span>
            </div>
          </div>
        </div>
      </div>
    </mat-card>
  `,
  styleUrls: ['./query-results.component.scss']
})
export class QueryResultsComponent implements OnInit {
  @ViewChild(MatPaginator) paginator!: MatPaginator;
  @ViewChild(MatSort) sort!: MatSort;

  @Input() queryResult?: QueryResult;
  @Output() export = new EventEmitter<{ format: string; data: any[] }>();
  @Output() refresh = new EventEmitter<void>();

  dataSource = new MatTableDataSource<any>([]);
  displayedColumns: string[] = [];
  isFullscreen = false;
  showColumnDetails = false;

  constructor(private snackBar: MatSnackBar) {}

  ngOnInit(): void {
    this.updateDataSource();
  }

  ngOnChanges(): void {
    this.updateDataSource();
  }

  ngAfterViewInit(): void {
    if (this.paginator) {
      this.dataSource.paginator = this.paginator;
    }
    if (this.sort) {
      this.dataSource.sort = this.sort;
    }
  }

  private updateDataSource(): void {
    if (!this.queryResult) {
      this.dataSource.data = [];
      this.displayedColumns = [];
      return;
    }

    this.dataSource.data = this.queryResult.data;
    this.displayedColumns = this.queryResult.metadata.columns.map(col => col.name);
    
    // Update paginator and sort if they exist
    if (this.paginator) {
      this.dataSource.paginator = this.paginator;
    }
    if (this.sort) {
      this.dataSource.sort = this.sort;
    }
  }

  trackByColumn(index: number, column: string): string {
    return column;
  }

  getColumnType(columnName: string): string {
    if (!this.queryResult) return '';
    const column = this.queryResult.metadata.columns.find(col => col.name === columnName);
    return column ? column.dataType : '';
  }

  getCellClass(columnName: string, value: any): string {
    const columnType = this.getColumnType(columnName).toLowerCase();
    
    if (value === null || value === undefined) {
      return 'cell-null';
    }
    
    if (columnType.includes('number') || columnType.includes('int') || columnType.includes('decimal')) {
      return 'cell-number';
    }
    
    if (columnType.includes('date') || columnType.includes('time')) {
      return 'cell-date';
    }
    
    if (columnType.includes('bool')) {
      return 'cell-boolean';
    }
    
    return 'cell-text';
  }

  formatCellValue(columnName: string, value: any): string {
    if (value === null || value === undefined) {
      return 'NULL';
    }

    const columnType = this.getColumnType(columnName).toLowerCase();
    
    if (columnType.includes('number') || columnType.includes('int') || columnType.includes('decimal')) {
      if (typeof value === 'number') {
        return value.toLocaleString();
      }
    }
    
    if (columnType.includes('date') || columnType.includes('time')) {
      if (value instanceof Date) {
        return value.toLocaleDateString();
      }
      // Try to parse as date
      const date = new Date(value);
      if (!isNaN(date.getTime())) {
        return date.toLocaleDateString();
      }
    }
    
    if (columnType.includes('bool')) {
      return value ? 'True' : 'False';
    }
    
    return String(value);
  }

  formatBytes(bytes: number): string {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
  }

  exportResults(format: string): void {
    if (!this.queryResult) return;
    
    this.export.emit({ 
      format, 
      data: this.queryResult.data 
    });
    
    // Create and download file
    let content: string;
    let mimeType: string;
    let filename: string;
    
    const timestamp = new Date().toISOString().slice(0, 19).replace(/:/g, '-');
    
    switch (format) {
      case 'csv':
        content = this.convertToCSV(this.queryResult.data);
        mimeType = 'text/csv';
        filename = `query_results_${timestamp}.csv`;
        break;
      case 'json':
        content = JSON.stringify(this.queryResult.data, null, 2);
        mimeType = 'application/json';
        filename = `query_results_${timestamp}.json`;
        break;
      case 'excel':
        // For Excel, we'll use CSV format as a simple implementation
        content = this.convertToCSV(this.queryResult.data);
        mimeType = 'application/vnd.ms-excel';
        filename = `query_results_${timestamp}.csv`;
        break;
      default:
        return;
    }
    
    const blob = new Blob([content], { type: mimeType });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.click();
    window.URL.revokeObjectURL(url);
    
    this.snackBar.open(`Results exported as ${filename}`, 'Close', {
      duration: 3000
    });
  }

  private convertToCSV(data: any[]): string {
    if (!data || data.length === 0) return '';
    
    const headers = Object.keys(data[0]);
    const csvHeaders = headers.join(',');
    
    const csvRows = data.map(row => {
      return headers.map(header => {
        const value = row[header];
        if (value === null || value === undefined) return '';
        if (typeof value === 'string' && (value.includes(',') || value.includes('"'))) {
          return `"${value.replace(/"/g, '""')}"`;
        }
        return String(value);
      }).join(',');
    });
    
    return [csvHeaders, ...csvRows].join('\n');
  }

  refreshResults(): void {
    this.refresh.emit();
  }

  toggleFullscreen(): void {
    this.isFullscreen = !this.isFullscreen;
    
    if (this.isFullscreen) {
      document.body.style.overflow = 'hidden';
    } else {
      document.body.style.overflow = 'auto';
    }
  }

  showColumnInfo(): void {
    this.showColumnDetails = !this.showColumnDetails;
  }
}