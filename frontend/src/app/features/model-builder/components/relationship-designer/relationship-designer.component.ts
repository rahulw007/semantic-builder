import { Component, Input, OnInit, OnDestroy, ViewChild, ElementRef, AfterViewInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ReactiveFormsModule, FormBuilder, FormGroup, Validators } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { MatInputModule } from '@angular/material/input';
import { MatDialogModule, MatDialog } from '@angular/material/dialog';
import { MatSnackBarModule, MatSnackBar } from '@angular/material/snack-bar';
import { MatTooltipModule } from '@angular/material/tooltip';
import { DragDropModule, CdkDragDrop, moveItemInArray } from '@angular/cdk/drag-drop';
import { Subject, takeUntil } from 'rxjs';

import { SourceTable, Relationship, RelationshipType, JoinKey, ColumnDefinition } from '@app/shared/interfaces';

interface TableNode {
  id: string;
  table: SourceTable;
  position: { x: number; y: number };
  selected: boolean;
}

interface RelationshipEdge {
  id: string;
  relationship: Relationship;
  sourceNode: TableNode;
  targetNode: TableNode;
  selected: boolean;
}

@Component({
  selector: 'app-relationship-designer',
  standalone: true,
  imports: [
    CommonModule,
    ReactiveFormsModule,
    MatCardModule,
    MatButtonModule,
    MatIconModule,
    MatFormFieldModule,
    MatSelectModule,
    MatInputModule,
    MatDialogModule,
    MatSnackBarModule,
    MatTooltipModule,
    DragDropModule
  ],
  templateUrl: './relationship-designer.component.html',
  styleUrls: ['./relationship-designer.component.scss']
})
export class RelationshipDesignerComponent implements OnInit, OnDestroy, AfterViewInit {
  @Input() tables: SourceTable[] = [];
  
  @ViewChild('canvas', { static: true }) canvasRef!: ElementRef<HTMLCanvasElement>;
  @ViewChild('designerContainer', { static: true }) containerRef!: ElementRef<HTMLDivElement>;

  private destroy$ = new Subject<void>();
  private canvas!: HTMLCanvasElement;
  private ctx!: CanvasRenderingContext2D;
  
  // Designer state
  nodes: TableNode[] = [];
  edges: RelationshipEdge[] = [];
  selectedNode: TableNode | null = null;
  selectedEdge: RelationshipEdge | null = null;
  
  // Interaction state
  isDragging = false;
  dragOffset = { x: 0, y: 0 };
  isConnecting = false;
  connectionStart: TableNode | null = null;
  mousePosition = { x: 0, y: 0 };
  
  // Available tables for adding
  availableTables: SourceTable[] = [];
  
  // Relationship types
  relationshipTypes = Object.values(RelationshipType);

  constructor(
    private fb: FormBuilder,
    private dialog: MatDialog,
    private snackBar: MatSnackBar
  ) {}

  ngOnInit(): void {
    this.availableTables = [...this.tables];
    this.initializeCanvas();
  }

  ngAfterViewInit(): void {
    this.setupCanvas();
    this.setupEventListeners();
    this.render();
  }

  ngOnDestroy(): void {
    this.destroy$.next();
    this.destroy$.complete();
  }

  private initializeCanvas(): void {
    // Add some sample tables for demonstration
    if (this.tables.length > 0) {
      this.addTableToDesigner(this.tables[0], { x: 100, y: 100 });
      if (this.tables.length > 1) {
        this.addTableToDesigner(this.tables[1], { x: 400, y: 100 });
      }
    }
  }

  private setupCanvas(): void {
    this.canvas = this.canvasRef.nativeElement;
    this.ctx = this.canvas.getContext('2d')!;
    
    // Set canvas size
    this.resizeCanvas();
    
    // Setup high DPI support
    const dpr = window.devicePixelRatio || 1;
    const rect = this.canvas.getBoundingClientRect();
    this.canvas.width = rect.width * dpr;
    this.canvas.height = rect.height * dpr;
    this.ctx.scale(dpr, dpr);
    this.canvas.style.width = rect.width + 'px';
    this.canvas.style.height = rect.height + 'px';
  }

  private setupEventListeners(): void {
    // Mouse events
    this.canvas.addEventListener('mousedown', this.onMouseDown.bind(this));
    this.canvas.addEventListener('mousemove', this.onMouseMove.bind(this));
    this.canvas.addEventListener('mouseup', this.onMouseUp.bind(this));
    this.canvas.addEventListener('click', this.onClick.bind(this));
    
    // Window resize
    window.addEventListener('resize', this.resizeCanvas.bind(this));
  }

  private resizeCanvas(): void {
    const container = this.containerRef.nativeElement;
    const rect = container.getBoundingClientRect();
    this.canvas.style.width = rect.width + 'px';
    this.canvas.style.height = '600px';
  }

  private onMouseDown(event: MouseEvent): void {
    const rect = this.canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    
    const clickedNode = this.getNodeAt(x, y);
    
    if (clickedNode) {
      this.selectedNode = clickedNode;
      this.isDragging = true;
      this.dragOffset = {
        x: x - clickedNode.position.x,
        y: y - clickedNode.position.y
      };
      
      // Clear other selections
      this.nodes.forEach(node => node.selected = false);
      this.edges.forEach(edge => edge.selected = false);
      clickedNode.selected = true;
      
      this.render();
    }
  }

  private onMouseMove(event: MouseEvent): void {
    const rect = this.canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    
    this.mousePosition = { x, y };
    
    if (this.isDragging && this.selectedNode) {
      this.selectedNode.position = {
        x: x - this.dragOffset.x,
        y: y - this.dragOffset.y
      };
      
      this.render();
    } else if (this.isConnecting) {
      this.render();
    }
  }

  private onMouseUp(event: MouseEvent): void {
    if (this.isConnecting) {
      const rect = this.canvas.getBoundingClientRect();
      const x = event.clientX - rect.left;
      const y = event.clientY - rect.top;
      
      const targetNode = this.getNodeAt(x, y);
      
      if (targetNode && this.connectionStart && targetNode.id !== this.connectionStart.id) {
        this.createConnectionBetweenNodes(this.connectionStart, targetNode);
      }
      
      this.isConnecting = false;
      this.connectionStart = null;
    }
    
    this.isDragging = false;
  }

  private createConnectionBetweenNodes(sourceNode: TableNode, targetNode: TableNode): void {
    // Check if relationship already exists
    const existingEdge = this.edges.find(edge => 
      (edge.sourceNode.id === sourceNode.id && edge.targetNode.id === targetNode.id) ||
      (edge.sourceNode.id === targetNode.id && edge.targetNode.id === sourceNode.id)
    );
    
    if (existingEdge) {
      this.snackBar.open('Relationship already exists between these tables', 'Close', { duration: 3000 });
      return;
    }
    
    const suggestedJoinKeys = this.suggestJoinKeys(sourceNode, targetNode);
    
    const newRelationship: Relationship = {
      id: `rel_${Date.now()}`,
      type: this.suggestRelationshipType(sourceNode, targetNode),
      sourceTable: sourceNode.table.name,
      targetTable: targetNode.table.name,
      joinKeys: suggestedJoinKeys
    };
    
    const newEdge: RelationshipEdge = {
      id: `edge_${Date.now()}`,
      relationship: newRelationship,
      sourceNode: sourceNode,
      targetNode: targetNode,
      selected: false
    };
    
    this.edges.push(newEdge);
    this.render();
    
    this.snackBar.open(`Relationship created: ${sourceNode.table.name} → ${targetNode.table.name}`, 'Close', { duration: 3000 });
  }

  private onClick(event: MouseEvent): void {
    if (this.isDragging) return;
    
    const rect = this.canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    
    const clickedNode = this.getNodeAt(x, y);
    const clickedEdge = this.getEdgeAt(x, y);
    
    if (clickedNode) {
      this.onNodeClick(clickedNode);
    } else if (clickedEdge) {
      this.selectedEdge = clickedEdge;
      
      // Clear other selections
      this.nodes.forEach(node => node.selected = false);
      this.edges.forEach(edge => edge.selected = false);
      clickedEdge.selected = true;
      
      this.render();
    }
  }

  private getNodeAt(x: number, y: number): TableNode | null {
    return this.nodes.find(node => {
      const nodeWidth = 200;
      const nodeHeight = 120;
      return x >= node.position.x && 
             x <= node.position.x + nodeWidth &&
             y >= node.position.y && 
             y <= node.position.y + nodeHeight;
    }) || null;
  }

  private getEdgeAt(x: number, y: number): RelationshipEdge | null {
    // Simplified edge detection - check if click is near edge line
    for (const edge of this.edges) {
      const sourceCenter = this.getNodeCenter(edge.sourceNode);
      const targetCenter = this.getNodeCenter(edge.targetNode);
      
      // Calculate distance from point to line
      const distance = this.distanceToLine(x, y, sourceCenter, targetCenter);
      if (distance < 10) { // 10px tolerance
        return edge;
      }
    }
    return null;
  }

  private distanceToLine(px: number, py: number, p1: {x: number, y: number}, p2: {x: number, y: number}): number {
    const A = px - p1.x;
    const B = py - p1.y;
    const C = p2.x - p1.x;
    const D = p2.y - p1.y;

    const dot = A * C + B * D;
    const lenSq = C * C + D * D;
    let param = -1;
    if (lenSq !== 0) {
      param = dot / lenSq;
    }

    let xx, yy;
    if (param < 0) {
      xx = p1.x;
      yy = p1.y;
    } else if (param > 1) {
      xx = p2.x;
      yy = p2.y;
    } else {
      xx = p1.x + param * C;
      yy = p1.y + param * D;
    }

    const dx = px - xx;
    const dy = py - yy;
    return Math.sqrt(dx * dx + dy * dy);
  }

  private getNodeCenter(node: TableNode): {x: number, y: number} {
    return {
      x: node.position.x + 100, // nodeWidth / 2
      y: node.position.y + 60   // nodeHeight / 2
    };
  }

  render(): void {
    // Clear canvas
    this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    
    // Draw grid background
    this.drawGrid();
    
    // Draw edges first (so they appear behind nodes)
    this.edges.forEach(edge => this.drawEdge(edge));
    
    // Draw connection line if connecting
    if (this.isConnecting && this.connectionStart) {
      this.drawConnectionLine();
    }
    
    // Draw nodes
    this.nodes.forEach(node => this.drawNode(node));
  }

  private drawGrid(): void {
    const gridSize = 20;
    const canvasWidth = this.canvas.width / (window.devicePixelRatio || 1);
    const canvasHeight = this.canvas.height / (window.devicePixelRatio || 1);
    
    this.ctx.strokeStyle = '#f0f0f0';
    this.ctx.lineWidth = 0.5;
    
    // Vertical lines
    for (let x = 0; x <= canvasWidth; x += gridSize) {
      this.ctx.beginPath();
      this.ctx.moveTo(x, 0);
      this.ctx.lineTo(x, canvasHeight);
      this.ctx.stroke();
    }
    
    // Horizontal lines
    for (let y = 0; y <= canvasHeight; y += gridSize) {
      this.ctx.beginPath();
      this.ctx.moveTo(0, y);
      this.ctx.lineTo(canvasWidth, y);
      this.ctx.stroke();
    }
  }

  private drawConnectionLine(): void {
    if (!this.connectionStart) return;
    
    const startCenter = this.getNodeCenter(this.connectionStart);
    
    this.ctx.strokeStyle = '#2196f3';
    this.ctx.lineWidth = 2;
    this.ctx.setLineDash([5, 5]);
    
    this.ctx.beginPath();
    this.ctx.moveTo(startCenter.x, startCenter.y);
    this.ctx.lineTo(this.mousePosition.x, this.mousePosition.y);
    this.ctx.stroke();
    
    this.ctx.setLineDash([]); // Reset line dash
  }

  private drawNode(node: TableNode): void {
    const { x, y } = node.position;
    const width = 200;
    const height = 120;
    
    // Draw node background
    this.ctx.fillStyle = node.selected ? '#e3f2fd' : '#ffffff';
    this.ctx.strokeStyle = node.selected ? '#2196f3' : '#cccccc';
    this.ctx.lineWidth = node.selected ? 2 : 1;
    
    this.ctx.fillRect(x, y, width, height);
    this.ctx.strokeRect(x, y, width, height);
    
    // Draw table name
    this.ctx.fillStyle = '#333333';
    this.ctx.font = 'bold 14px Arial';
    this.ctx.fillText(node.table.name, x + 8, y + 20);
    
    // Draw schema info
    this.ctx.font = '12px Arial';
    this.ctx.fillStyle = '#666666';
    this.ctx.fillText(`${node.table.schema}.${node.table.database}`, x + 8, y + 38);
    
    // Draw columns (first few)
    this.ctx.font = '11px Arial';
    const maxColumns = 6;
    const visibleColumns = node.table.columns.slice(0, maxColumns);
    
    visibleColumns.forEach((column, index) => {
      const columnY = y + 55 + (index * 12);
      
      // Column type icon (simplified)
      this.ctx.fillStyle = this.getColumnColor(column);
      this.ctx.fillRect(x + 8, columnY - 8, 8, 8);
      
      // Column name
      this.ctx.fillStyle = '#333333';
      this.ctx.fillText(column.name, x + 20, columnY);
      
      // Column type
      this.ctx.fillStyle = '#888888';
      this.ctx.fillText(column.dataType, x + 120, columnY);
    });
    
    // Show "..." if there are more columns
    if (node.table.columns.length > maxColumns) {
      this.ctx.fillStyle = '#888888';
      this.ctx.fillText(`... ${node.table.columns.length - maxColumns} more`, x + 8, y + 55 + (maxColumns * 12));
    }
  }

  private drawEdge(edge: RelationshipEdge): void {
    const sourceCenter = this.getNodeCenter(edge.sourceNode);
    const targetCenter = this.getNodeCenter(edge.targetNode);
    
    // Draw line
    this.ctx.strokeStyle = edge.selected ? '#2196f3' : '#666666';
    this.ctx.lineWidth = edge.selected ? 3 : 2;
    this.ctx.beginPath();
    this.ctx.moveTo(sourceCenter.x, sourceCenter.y);
    this.ctx.lineTo(targetCenter.x, targetCenter.y);
    this.ctx.stroke();
    
    // Draw relationship type indicator
    const midX = (sourceCenter.x + targetCenter.x) / 2;
    const midY = (sourceCenter.y + targetCenter.y) / 2;
    
    this.ctx.fillStyle = edge.selected ? '#2196f3' : '#666666';
    this.ctx.font = '10px Arial';
    this.ctx.fillText(edge.relationship.type.replace('_', '-'), midX - 20, midY - 5);
  }

  private getColumnColor(column: ColumnDefinition): string {
    switch (column.dataType) {
      case 'string': return '#4caf50';
      case 'integer':
      case 'float': return '#ff9800';
      case 'boolean': return '#9c27b0';
      case 'date':
      case 'datetime':
      case 'timestamp': return '#2196f3';
      default: return '#757575';
    }
  }

  // Public methods for component interaction
  addTableToDesigner(table: SourceTable, position?: {x: number, y: number}): void {
    const newNode: TableNode = {
      id: `node_${Date.now()}`,
      table: table,
      position: position || { x: Math.random() * 300 + 50, y: Math.random() * 200 + 50 },
      selected: false
    };
    
    this.nodes.push(newNode);
    this.availableTables = this.availableTables.filter(t => t.id !== table.id);
    this.render();
  }

  removeSelectedNode(): void {
    if (this.selectedNode) {
      // Remove associated edges
      this.edges = this.edges.filter(edge => 
        edge.sourceNode.id !== this.selectedNode!.id && 
        edge.targetNode.id !== this.selectedNode!.id
      );
      
      // Add table back to available list
      this.availableTables.push(this.selectedNode.table);
      
      // Remove node
      this.nodes = this.nodes.filter(node => node.id !== this.selectedNode!.id);
      this.selectedNode = null;
      
      this.render();
    }
  }

  createRelationship(): void {
    if (this.nodes.length < 2) {
      this.snackBar.open('Need at least 2 tables to create a relationship', 'Close', { duration: 3000 });
      return;
    }
    
    this.openRelationshipDialog();
  }

  private openRelationshipDialog(): void {
    // Create a simple inline relationship creator
    const sourceNode = this.selectedNode || this.nodes[0];
    const availableTargets = this.nodes.filter(node => node.id !== sourceNode.id);
    
    if (availableTargets.length === 0) {
      this.snackBar.open('Need at least 2 tables to create a relationship', 'Close', { duration: 3000 });
      return;
    }

    // For now, create relationship with smart defaults
    const targetNode = availableTargets[0];
    const suggestedJoinKeys = this.suggestJoinKeys(sourceNode, targetNode);
    
    const newRelationship: Relationship = {
      id: `rel_${Date.now()}`,
      type: this.suggestRelationshipType(sourceNode, targetNode),
      sourceTable: sourceNode.table.name,
      targetTable: targetNode.table.name,
      joinKeys: suggestedJoinKeys
    };
    
    const newEdge: RelationshipEdge = {
      id: `edge_${Date.now()}`,
      relationship: newRelationship,
      sourceNode: sourceNode,
      targetNode: targetNode,
      selected: false
    };
    
    this.edges.push(newEdge);
    this.render();
    
    this.snackBar.open(`Relationship created: ${sourceNode.table.name} → ${targetNode.table.name}`, 'Close', { duration: 3000 });
  }

  private suggestJoinKeys(sourceNode: TableNode, targetNode: TableNode): JoinKey[] {
    const joinKeys: JoinKey[] = [];
    
    // Look for common column patterns
    const sourceColumns = sourceNode.table.columns;
    const targetColumns = targetNode.table.columns;
    
    // Try to find matching column names
    for (const sourceCol of sourceColumns) {
      for (const targetCol of targetColumns) {
        // Direct name match
        if (sourceCol.name === targetCol.name) {
          joinKeys.push({
            sourceColumn: sourceCol.name,
            targetColumn: targetCol.name
          });
          break;
        }
        
        // Foreign key pattern (e.g., customer_id matches id in customers table)
        if (sourceCol.name === `${targetNode.table.name.toLowerCase()}_id` && targetCol.name === 'id') {
          joinKeys.push({
            sourceColumn: sourceCol.name,
            targetColumn: targetCol.name
          });
          break;
        }
        
        // Reverse foreign key pattern
        if (targetCol.name === `${sourceNode.table.name.toLowerCase()}_id` && sourceCol.name === 'id') {
          joinKeys.push({
            sourceColumn: sourceCol.name,
            targetColumn: targetCol.name
          });
          break;
        }
      }
    }
    
    // Default to first columns if no matches found
    if (joinKeys.length === 0 && sourceColumns.length > 0 && targetColumns.length > 0) {
      joinKeys.push({
        sourceColumn: sourceColumns[0].name,
        targetColumn: targetColumns[0].name
      });
    }
    
    return joinKeys;
  }

  private suggestRelationshipType(sourceNode: TableNode, targetNode: TableNode): RelationshipType {
    // Simple heuristics for relationship type suggestion
    const sourceName = sourceNode.table.name.toLowerCase();
    const targetName = targetNode.table.name.toLowerCase();
    
    // Many-to-many patterns
    if (sourceName.includes('_') && targetName.includes('_')) {
      return RelationshipType.MANY_TO_MANY;
    }
    
    // One-to-one patterns (less common)
    if (sourceName.includes('profile') || targetName.includes('profile') ||
        sourceName.includes('detail') || targetName.includes('detail')) {
      return RelationshipType.ONE_TO_ONE;
    }
    
    // Default to one-to-many
    return RelationshipType.ONE_TO_MANY;
  }

  removeSelectedEdge(): void {
    if (this.selectedEdge) {
      this.edges = this.edges.filter(edge => edge.id !== this.selectedEdge!.id);
      this.selectedEdge = null;
      this.render();
    }
  }

  clearDesigner(): void {
    this.nodes = [];
    this.edges = [];
    this.selectedNode = null;
    this.selectedEdge = null;
    this.availableTables = [...this.tables];
    this.render();
  }

  selectEdge(edge: RelationshipEdge): void {
    this.selectedEdge = edge;
    this.edges.forEach(e => e.selected = false);
    edge.selected = true;
    this.render();
  }

  autoLayout(): void {
    if (this.nodes.length === 0) return;
    
    // Simple circular layout for small number of nodes, grid for larger
    if (this.nodes.length <= 6) {
      this.circularLayout();
    } else {
      this.gridLayout();
    }
    
    this.render();
  }

  private circularLayout(): void {
    const centerX = 300;
    const centerY = 200;
    const radius = 150;
    
    this.nodes.forEach((node, index) => {
      const angle = (index / this.nodes.length) * 2 * Math.PI;
      node.position = {
        x: centerX + Math.cos(angle) * radius - 100,
        y: centerY + Math.sin(angle) * radius - 60
      };
    });
  }

  private gridLayout(): void {
    const cols = Math.ceil(Math.sqrt(this.nodes.length));
    const nodeWidth = 220;
    const nodeHeight = 140;
    const padding = 50;
    
    this.nodes.forEach((node, index) => {
      const row = Math.floor(index / cols);
      const col = index % cols;
      
      node.position = {
        x: col * (nodeWidth + padding) + padding,
        y: row * (nodeHeight + padding) + padding
      };
    });
  }

  startConnectionMode(): void {
    if (this.nodes.length < 2) {
      this.snackBar.open('Need at least 2 tables to create connections', 'Close', { duration: 3000 });
      return;
    }
    
    this.isConnecting = true;
    this.snackBar.open('Click on a table to start connection, then click on target table', 'Close', { duration: 5000 });
  }

  cancelConnectionMode(): void {
    this.isConnecting = false;
    this.connectionStart = null;
    this.render();
  }

  // Enhanced node interaction
  private onNodeClick(node: TableNode): void {
    if (this.isConnecting) {
      if (!this.connectionStart) {
        this.connectionStart = node;
        this.snackBar.open(`Starting connection from ${node.table.name}. Click target table.`, 'Close', { duration: 3000 });
      } else if (this.connectionStart.id !== node.id) {
        this.createConnectionBetweenNodes(this.connectionStart, node);
        this.isConnecting = false;
        this.connectionStart = null;
      }
    } else {
      // Regular selection
      this.selectedNode = node;
      this.nodes.forEach(n => n.selected = false);
      this.edges.forEach(e => e.selected = false);
      node.selected = true;
    }
    
    this.render();
  }

  // Snap to grid functionality
  snapToGrid(position: {x: number, y: number}): {x: number, y: number} {
    const gridSize = 20;
    return {
      x: Math.round(position.x / gridSize) * gridSize,
      y: Math.round(position.y / gridSize) * gridSize
    };
  }

  toggleSnapToGrid(): void {
    // This would be implemented with a property to enable/disable snapping
    this.snackBar.open('Snap to grid toggled', 'Close', { duration: 2000 });
  }
}