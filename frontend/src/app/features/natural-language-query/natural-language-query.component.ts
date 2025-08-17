import { Component, OnInit, OnDestroy, ViewChild, ElementRef, AfterViewInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule, ReactiveFormsModule, FormControl } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatChipsModule } from '@angular/material/chips';
import { MatAutocompleteModule } from '@angular/material/autocomplete';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDividerModule } from '@angular/material/divider';
import { MatSnackBarModule, MatSnackBar } from '@angular/material/snack-bar';
import { TextFieldModule } from '@angular/cdk/text-field';
import { SqlPreviewComponent } from './components/sql-preview/sql-preview.component';
import { QueryResultsComponent } from './components/query-results/query-results.component';
import { Subject, takeUntil, debounceTime, distinctUntilChanged, switchMap, of } from 'rxjs';
import { QueryService } from '@app/core/services/query.service';
import { CatalogService } from '@app/core/services/catalog.service';
import { 
  ConversationMessage, 
  MessageRole, 
  QueryResult, 
  AIQueryResponse,
  CatalogContext 
} from '@app/shared/interfaces';

interface ChatMessage extends ConversationMessage {
  id: string;
  isLoading?: boolean;
  sqlPreview?: string;
  explanation?: string;
  queryResult?: QueryResult;
  error?: string;
}

@Component({
  selector: 'app-natural-language-query',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    ReactiveFormsModule,
    MatCardModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    MatProgressSpinnerModule,
    MatChipsModule,
    MatAutocompleteModule,
    MatTooltipModule,
    MatDividerModule,
    MatSnackBarModule,
    TextFieldModule,
    SqlPreviewComponent,
    QueryResultsComponent
  ],
  templateUrl: './natural-language-query.component.html',
  styleUrls: ['./natural-language-query.component.scss']
})
export class NaturalLanguageQueryComponent implements OnInit, OnDestroy, AfterViewInit {
  @ViewChild('messageContainer') messageContainer!: ElementRef;
  @ViewChild('queryInput') queryInput!: ElementRef;

  private destroy$ = new Subject<void>();
  
  // Form controls
  queryControl = new FormControl('');
  
  // Component state
  messages: ChatMessage[] = [];
  isLoading = false;
  suggestions: string[] = [];
  catalogContext: CatalogContext = {
    availableMetrics: [],
    availableDimensions: []
  };
  
  // Auto-complete suggestions
  filteredSuggestions: string[] = [];
  
  // Message roles enum for template
  MessageRole = MessageRole;

  constructor(
    private queryService: QueryService,
    private catalogService: CatalogService,
    private snackBar: MatSnackBar
  ) {}

  ngOnInit(): void {
    this.loadCatalogContext();
    this.setupAutoComplete();
    this.addWelcomeMessage();
  }

  ngAfterViewInit(): void {
    // Focus on input after view init
    setTimeout(() => {
      if (this.queryInput) {
        this.queryInput.nativeElement.focus();
      }
    }, 100);
  }

  ngOnDestroy(): void {
    this.destroy$.next();
    this.destroy$.complete();
  }

  private loadCatalogContext(): void {
    // Load available metrics and dimensions for context
    this.catalogService.getMetrics()
      .pipe(takeUntil(this.destroy$))
      .subscribe({
        next: (metrics) => {
          this.catalogContext.availableMetrics = metrics.map(m => m.name);
        },
        error: (error) => {
          console.error('Error loading metrics:', error);
        }
      });

    this.catalogService.getDimensions()
      .pipe(takeUntil(this.destroy$))
      .subscribe({
        next: (dimensions) => {
          this.catalogContext.availableDimensions = dimensions.map(d => d.name);
        },
        error: (error) => {
          console.error('Error loading dimensions:', error);
        }
      });
  }

  private setupAutoComplete(): void {
    this.queryControl.valueChanges
      .pipe(
        takeUntil(this.destroy$),
        debounceTime(300),
        distinctUntilChanged(),
        switchMap(value => {
          if (!value || value.length < 2) {
            return of([]);
          }
          return this.queryService.getQuerySuggestions(value);
        })
      )
      .subscribe({
        next: (suggestions) => {
          this.filteredSuggestions = suggestions;
        },
        error: (error) => {
          console.error('Error getting suggestions:', error);
          this.filteredSuggestions = [];
        }
      });
  }

  private addWelcomeMessage(): void {
    const welcomeMessage: ChatMessage = {
      id: this.generateMessageId(),
      role: MessageRole.ASSISTANT,
      content: `Hello! I'm your AI assistant for querying data. You can ask me questions in plain English about your data, and I'll help you find the answers.

Try asking something like:
• "Show me total sales by region"
• "What are the top 10 products by revenue?"
• "Compare this month's performance to last month"

I'll show you the SQL query I generate and execute it for you.`,
      timestamp: new Date()
    };
    
    this.messages.push(welcomeMessage);
  }

  onSubmitQuery(): void {
    const query = this.queryControl.value?.trim();
    if (!query) {
      return;
    }

    // Add user message
    const userMessage: ChatMessage = {
      id: this.generateMessageId(),
      role: MessageRole.USER,
      content: query,
      timestamp: new Date()
    };
    this.messages.push(userMessage);

    // Add loading assistant message
    const assistantMessage: ChatMessage = {
      id: this.generateMessageId(),
      role: MessageRole.ASSISTANT,
      content: 'Let me analyze your query...',
      timestamp: new Date(),
      isLoading: true
    };
    this.messages.push(assistantMessage);

    // Clear input
    this.queryControl.setValue('');
    this.isLoading = true;

    // Scroll to bottom
    this.scrollToBottom();

    // Process the query
    this.processNaturalLanguageQuery(query, assistantMessage);
  }

  private processNaturalLanguageQuery(query: string, assistantMessage: ChatMessage): void {
    // First get SQL preview
    this.queryService.getSqlPreview(query)
      .pipe(takeUntil(this.destroy$))
      .subscribe({
        next: (preview) => {
          assistantMessage.content = `I understand your query. Here's the SQL I generated:`;
          assistantMessage.sqlPreview = preview.sql;
          assistantMessage.explanation = preview.explanation;
          assistantMessage.isLoading = false;
          
          // Now execute the query
          this.executeQuery(query, assistantMessage);
        },
        error: (error) => {
          assistantMessage.content = 'I had trouble understanding your query. Could you try rephrasing it?';
          assistantMessage.error = error.message || 'Unknown error occurred';
          assistantMessage.isLoading = false;
          this.isLoading = false;
          this.scrollToBottom();
        }
      });
  }

  private executeQuery(query: string, assistantMessage: ChatMessage): void {
    this.queryService.executeNaturalLanguageQuery(query, this.catalogContext)
      .pipe(takeUntil(this.destroy$))
      .subscribe({
        next: (result) => {
          assistantMessage.queryResult = result;
          assistantMessage.content += '\n\nQuery executed successfully!';
          this.isLoading = false;
          this.scrollToBottom();
          
          // Add to query history
          this.queryService.addToHistory(result);
        },
        error: (error) => {
          assistantMessage.error = error.message || 'Query execution failed';
          assistantMessage.content = 'I generated the SQL but encountered an error during execution.';
          this.isLoading = false;
          this.scrollToBottom();
          
          this.snackBar.open('Query execution failed', 'Close', {
            duration: 5000,
            panelClass: ['error-snackbar']
          });
        }
      });
  }

  onSuggestionSelected(suggestion: string): void {
    this.queryControl.setValue(suggestion);
    this.queryInput.nativeElement.focus();
  }

  onKeyPress(event: KeyboardEvent): void {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      this.onSubmitQuery();
    }
  }

  copySQL(sql: string): void {
    navigator.clipboard.writeText(sql).then(() => {
      this.snackBar.open('SQL copied to clipboard', 'Close', {
        duration: 2000
      });
    }).catch(() => {
      this.snackBar.open('Failed to copy SQL', 'Close', {
        duration: 2000,
        panelClass: ['error-snackbar']
      });
    });
  }

  exportResults(result: QueryResult, format: 'csv' | 'excel' | 'json'): void {
    // This would typically use a query ID from the result
    // For now, we'll show a placeholder message
    this.snackBar.open(`Export to ${format.toUpperCase()} functionality coming soon`, 'Close', {
      duration: 3000
    });
  }

  clearConversation(): void {
    this.messages = [];
    this.addWelcomeMessage();
  }

  private scrollToBottom(): void {
    setTimeout(() => {
      if (this.messageContainer) {
        const element = this.messageContainer.nativeElement;
        element.scrollTop = element.scrollHeight;
      }
    }, 100);
  }

  private generateMessageId(): string {
    return `msg_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  }

  trackByMessageId(index: number, message: ChatMessage): string {
    return message.id;
  }

  formatMessageContent(content: string): string {
    // Convert line breaks to HTML
    return content.replace(/\n/g, '<br>');
  }

  formatCellValue(value: any): string {
    if (value === null || value === undefined) {
      return '';
    }
    if (typeof value === 'number') {
      return value.toLocaleString();
    }
    if (value instanceof Date) {
      return value.toLocaleDateString();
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

  getQuickSuggestions(): string[] {
    return [
      'Show me total sales by region',
      'What are the top 10 products by revenue?',
      'Compare this month to last month',
      'Show customer count by segment',
      'What is the average order value?'
    ];
  }

  executeQueryFromPreview(message: ChatMessage): void {
    if (!message.sqlPreview) return;
    
    message.isLoading = true;
    this.scrollToBottom();
    
    // Execute the query using the SQL preview
    this.queryService.executeNaturalLanguageQuery(message.sqlPreview, this.catalogContext)
      .pipe(takeUntil(this.destroy$))
      .subscribe({
        next: (result) => {
          message.queryResult = result;
          message.content += '\n\nQuery executed successfully!';
          message.isLoading = false;
          this.scrollToBottom();
          
          // Add to query history
          this.queryService.addToHistory(result);
        },
        error: (error) => {
          message.error = error.message || 'Query execution failed';
          message.content = 'I generated the SQL but encountered an error during execution.';
          message.isLoading = false;
          this.scrollToBottom();
          
          this.snackBar.open('Query execution failed', 'Close', {
            duration: 5000,
            panelClass: ['error-snackbar']
          });
        }
      });
  }

  onSQLCopied(): void {
    // SQL copy handled by the component itself
  }

  onQuerySaved(event: { name: string; description: string }, message: ChatMessage): void {
    if (!message.sqlPreview) return;
    
    // Create a query request for saving
    const queryRequest = {
      type: 'natural_language' as any,
      content: message.sqlPreview
    };
    
    this.queryService.saveQuery(event.name, event.description, queryRequest)
      .pipe(takeUntil(this.destroy$))
      .subscribe({
        next: (result) => {
          this.snackBar.open(`Query saved as "${event.name}"`, 'Close', {
            duration: 3000
          });
        },
        error: (error) => {
          this.snackBar.open('Failed to save query', 'Close', {
            duration: 3000,
            panelClass: ['error-snackbar']
          });
        }
      });
  }

  onSQLExported(event: { format: string; filename: string }): void {
    this.snackBar.open(`SQL exported as ${event.filename}`, 'Close', {
      duration: 3000
    });
  }

  onResultsExported(event: { format: string; data: any[] }): void {
    // Results export handled by the component itself
  }

  onResultsRefresh(message: ChatMessage): void {
    if (!message.sqlPreview) return;
    
    // Re-execute the query
    this.executeQueryFromPreview(message);
  }
}