import { Component, OnInit, OnDestroy, signal, computed } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule, ReactiveFormsModule, FormControl } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatTreeModule, MatTreeNestedDataSource } from '@angular/material/tree';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatInputModule } from '@angular/material/input';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { MatChipsModule } from '@angular/material/chips';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDividerModule } from '@angular/material/divider';
import { NestedTreeControl } from '@angular/cdk/tree';
import { Subject, combineLatest, debounceTime, distinctUntilChanged, takeUntil, startWith } from 'rxjs';
import { map } from 'rxjs/operators';

import { CatalogService } from '@app/core/services/catalog.service';
import { 
  MetricDefinition, 
  DimensionDefinition, 
  SourceTable, 
  Relationship,
  DataType,
  RelationshipType 
} from '@app/shared/interfaces';

interface TreeNode {
  id: string;
  name: string;
  type: 'database' | 'schema' | 'table' | 'metric' | 'dimension';
  children?: TreeNode[];
  data?: MetricDefinition | DimensionDefinition | SourceTable;
  expandable: boolean;
  level: number;
}

@Component({
  selector: 'app-model-explorer',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    ReactiveFormsModule,
    MatCardModule,
    MatTreeModule,
    MatIconModule,
    MatButtonModule,
    MatInputModule,
    MatFormFieldModule,
    MatSelectModule,
    MatChipsModule,
    MatExpansionModule,
    MatProgressSpinnerModule,
    MatTooltipModule,
    MatDividerModule
  ],
  templateUrl: './model-explorer.component.html',
  styleUrls: ['./model-explorer.component.scss']
})
export class ModelExplorerComponent implements OnInit, OnDestroy {
  private destroy$ = new Subject<void>();
  
  // Form controls
  searchControl = new FormControl('');
  typeFilterControl = new FormControl<string[]>([]);
  
  // Tree control
  treeControl = new NestedTreeControl<TreeNode>(node => node.children);
  dataSource = new MatTreeNestedDataSource<TreeNode>();
  
  // Signals for reactive state
  loading = signal(false);
  selectedNode = signal<TreeNode | null>(null);
  
  // Computed signals for selected item details
  selectedMetric = computed(() => {
    const node = this.selectedNode();
    return node?.type === 'metric' ? node.data as MetricDefinition : null;
  });
  
  selectedDimension = computed(() => {
    const node = this.selectedNode();
    return node?.type === 'dimension' ? node.data as DimensionDefinition : null;
  });
  
  selectedTable = computed(() => {
    const node = this.selectedNode();
    return node?.type === 'table' ? node.data as SourceTable : null;
  });
  
  // Raw data
  private allTreeData: TreeNode[] = [];
  filteredTreeData = signal<TreeNode[]>([]);

  constructor(private catalogService: CatalogService) {}

  ngOnInit(): void {
    this.loadCatalogData();
    this.setupFiltering();
  }

  ngOnDestroy(): void {
    this.destroy$.next();
    this.destroy$.complete();
  }

  private loadCatalogData(): void {
    this.loading.set(true);
    
    combineLatest([
      this.catalogService.metrics$,
      this.catalogService.dimensions$,
      this.catalogService.tables$
    ]).pipe(
      takeUntil(this.destroy$)
    ).subscribe({
      next: ([metrics, dimensions, tables]) => {
        this.buildTreeData(metrics, dimensions, tables);
        this.loading.set(false);
      },
      error: (error) => {
        console.error('Error loading catalog data:', error);
        this.loading.set(false);
      }
    });
  }

  private buildTreeData(
    metrics: MetricDefinition[], 
    dimensions: DimensionDefinition[], 
    tables: SourceTable[]
  ): void {
    const treeData: TreeNode[] = [];
    
    // Group tables by database and schema
    const databaseMap = new Map<string, Map<string, SourceTable[]>>();
    
    tables.forEach(table => {
      if (!databaseMap.has(table.database)) {
        databaseMap.set(table.database, new Map());
      }
      const schemaMap = databaseMap.get(table.database)!;
      if (!schemaMap.has(table.schema)) {
        schemaMap.set(table.schema, []);
      }
      schemaMap.get(table.schema)!.push(table);
    });
    
    // Build database/schema/table hierarchy
    databaseMap.forEach((schemaMap, database) => {
      const databaseNode: TreeNode = {
        id: `db_${database}`,
        name: database,
        type: 'database',
        expandable: true,
        level: 0,
        children: []
      };
      
      schemaMap.forEach((schemaTables, schema) => {
        const schemaNode: TreeNode = {
          id: `schema_${database}_${schema}`,
          name: schema,
          type: 'schema',
          expandable: true,
          level: 1,
          children: []
        };
        
        schemaTables.forEach(table => {
          const tableNode: TreeNode = {
            id: `table_${table.id || table.name}`,
            name: table.name,
            type: 'table',
            data: table,
            expandable: false,
            level: 2
          };
          schemaNode.children!.push(tableNode);
        });
        
        databaseNode.children!.push(schemaNode);
      });
      
      treeData.push(databaseNode);
    });
    
    // Add metrics section
    if (metrics.length > 0) {
      const metricsNode: TreeNode = {
        id: 'metrics_root',
        name: 'Metrics',
        type: 'database',
        expandable: true,
        level: 0,
        children: metrics.map(metric => ({
          id: `metric_${metric.id || metric.name}`,
          name: metric.name,
          type: 'metric' as const,
          data: metric,
          expandable: false,
          level: 1
        }))
      };
      treeData.push(metricsNode);
    }
    
    // Add dimensions section
    if (dimensions.length > 0) {
      const dimensionsNode: TreeNode = {
        id: 'dimensions_root',
        name: 'Dimensions',
        type: 'database',
        expandable: true,
        level: 0,
        children: dimensions.map(dimension => ({
          id: `dimension_${dimension.id || dimension.name}`,
          name: dimension.name,
          type: 'dimension' as const,
          data: dimension,
          expandable: false,
          level: 1
        }))
      };
      treeData.push(dimensionsNode);
    }
    
    this.allTreeData = treeData;
    this.applyFilters();
  }

  private setupFiltering(): void {
    combineLatest([
      this.searchControl.valueChanges.pipe(
        startWith(''),
        debounceTime(300),
        distinctUntilChanged()
      ),
      this.typeFilterControl.valueChanges.pipe(
        startWith([])
      )
    ]).pipe(
      takeUntil(this.destroy$)
    ).subscribe(() => {
      this.applyFilters();
    });
  }

  private applyFilters(): void {
    const searchTerm = (this.searchControl.value || '').toLowerCase();
    const typeFilters = this.typeFilterControl.value || [];
    
    let filteredData = [...this.allTreeData];
    
    if (searchTerm || typeFilters.length > 0) {
      filteredData = this.filterTreeNodes(filteredData, searchTerm, typeFilters);
    }
    
    this.filteredTreeData.set(filteredData);
    this.dataSource.data = filteredData;
  }

  private filterTreeNodes(nodes: TreeNode[], searchTerm: string, typeFilters: string[]): TreeNode[] {
    const filteredNodes: TreeNode[] = [];
    
    for (const node of nodes) {
      const matchesSearch = !searchTerm || 
        node.name.toLowerCase().includes(searchTerm) ||
        (node.data && 'description' in node.data && 
         node.data.description?.toLowerCase().includes(searchTerm));
      
      const matchesType = typeFilters.length === 0 || 
        typeFilters.includes(node.type) ||
        node.type === 'database' || 
        node.type === 'schema';
      
      let filteredChildren: TreeNode[] = [];
      if (node.children) {
        filteredChildren = this.filterTreeNodes(node.children, searchTerm, typeFilters);
      }
      
      const hasMatchingChildren = filteredChildren.length > 0;
      const shouldInclude = (matchesSearch && matchesType) || hasMatchingChildren;
      
      if (shouldInclude) {
        filteredNodes.push({
          ...node,
          children: filteredChildren
        });
      }
    }
    
    return filteredNodes;
  }

  hasChild = (_: number, node: TreeNode) => !!node.children && node.children.length > 0;

  selectNode(node: TreeNode): void {
    this.selectedNode.set(node);
  }

  getNodeIcon(type: string): string {
    switch (type) {
      case 'database': return 'storage';
      case 'schema': return 'folder';
      case 'table': return 'table_view';
      case 'metric': return 'analytics';
      case 'dimension': return 'category';
      default: return 'help';
    }
  }

  getNodeIconClass(type: string): string {
    return `${type}-icon`;
  }

  getRelationshipIcon(type: RelationshipType): string {
    switch (type) {
      case RelationshipType.ONE_TO_ONE: return 'looks_one';
      case RelationshipType.ONE_TO_MANY: return 'call_split';
      case RelationshipType.MANY_TO_MANY: return 'device_hub';
      default: return 'link';
    }
  }

  refreshCatalog(): void {
    this.catalogService.refreshCatalog();
    this.loadCatalogData();
  }

  // Template helper methods
  hasNodeTags(node: TreeNode): boolean {
    return !!(node.data && 'tags' in node.data && node.data.tags && node.data.tags.length > 0);
  }

  getNodeTags(node: TreeNode): string[] {
    if (node.data && 'tags' in node.data && node.data.tags) {
      return node.data.tags;
    }
    return [];
  }
}