import { Injectable } from '@angular/core';
import { BehaviorSubject, Observable } from 'rxjs';
import { 
  MetricDefinition, 
  DimensionDefinition, 
  SourceTable, 
  DataType, 
  RelationshipType,
  ColumnDefinition,
  Relationship
} from '@app/shared/interfaces';

@Injectable({
  providedIn: 'root'
})
export class MockCatalogService {
  private mockMetrics: MetricDefinition[] = [
    {
      id: '1',
      name: 'total_revenue',
      description: 'Total revenue from all orders',
      formula: 'SUM(orders.total_amount)',
      dataType: DataType.FLOAT,
      owner: 'Finance Team',
      dimensions: ['order_date', 'user_id'],
      tags: ['revenue', 'financial'],
      createdAt: new Date('2024-01-15'),
      updatedAt: new Date('2024-08-15')
    },
    {
      id: '2',
      name: 'user_count',
      description: 'Total number of users',
      formula: 'COUNT(DISTINCT users.id)',
      dataType: DataType.INTEGER,
      owner: 'Growth Team',
      dimensions: ['user_email'],
      tags: ['users', 'growth'],
      createdAt: new Date('2024-01-20'),
      updatedAt: new Date('2024-08-10')
    },
    {
      id: '3',
      name: 'average_order_value',
      description: 'Average value per order',
      formula: 'AVG(orders.total_amount)',
      dataType: DataType.FLOAT,
      owner: 'Analytics Team',
      dimensions: ['order_date', 'user_id'],
      tags: ['revenue', 'orders'],
      createdAt: new Date('2024-02-01'),
      updatedAt: new Date('2024-08-12')
    }
  ];

  private mockDimensions: DimensionDefinition[] = [
    {
      id: '1',
      name: 'user_id',
      description: 'User identifier dimension',
      dataType: DataType.INTEGER,
      sourceColumn: {
        table: 'users',
        column: 'id',
        schema: 'public',
        database: 'analytics'
      },
      hierarchyLevel: 0,
      createdAt: new Date('2024-01-10'),
      updatedAt: new Date('2024-08-05')
    },
    {
      id: '2',
      name: 'user_email',
      description: 'User email dimension',
      dataType: DataType.STRING,
      sourceColumn: {
        table: 'users',
        column: 'email',
        schema: 'public',
        database: 'analytics'
      },
      hierarchyLevel: 1,
      createdAt: new Date('2024-01-10'),
      updatedAt: new Date('2024-08-05')
    },
    {
      id: '3',
      name: 'order_date',
      description: 'Order date dimension',
      dataType: DataType.DATE,
      sourceColumn: {
        table: 'orders',
        column: 'order_date',
        schema: 'public',
        database: 'analytics'
      },
      hierarchyLevel: 0,
      createdAt: new Date('2024-01-12'),
      updatedAt: new Date('2024-08-08')
    }
  ];

  private mockTables: SourceTable[] = [
    {
      id: '1',
      name: 'users',
      schema: 'public',
      database: 'analytics',
      columns: [
        {
          name: 'id',
          dataType: DataType.INTEGER,
          nullable: false,
          description: 'Unique user identifier',
          isPrimaryKey: true,
          isForeignKey: false
        },
        {
          name: 'email',
          dataType: DataType.STRING,
          nullable: false,
          description: 'User email address',
          isPrimaryKey: false,
          isForeignKey: false
        },
        {
          name: 'created_at',
          dataType: DataType.TIMESTAMP,
          nullable: false,
          description: 'Account creation timestamp',
          isPrimaryKey: false,
          isForeignKey: false
        },
        {
          name: 'status',
          dataType: DataType.STRING,
          nullable: true,
          description: 'User account status',
          isPrimaryKey: false,
          isForeignKey: false
        }
      ],
      relationships: [
        {
          id: '1',
          type: RelationshipType.ONE_TO_MANY,
          sourceTable: 'users',
          targetTable: 'orders',
          joinKeys: [
            {
              sourceColumn: 'id',
              targetColumn: 'user_id'
            }
          ]
        }
      ],
      createdAt: new Date('2024-01-05'),
      updatedAt: new Date('2024-08-01')
    },
    {
      id: '2',
      name: 'orders',
      schema: 'public',
      database: 'analytics',
      columns: [
        {
          name: 'id',
          dataType: DataType.INTEGER,
          nullable: false,
          description: 'Unique order identifier',
          isPrimaryKey: true,
          isForeignKey: false
        },
        {
          name: 'user_id',
          dataType: DataType.INTEGER,
          nullable: false,
          description: 'Reference to user',
          isPrimaryKey: false,
          isForeignKey: true
        },
        {
          name: 'total_amount',
          dataType: DataType.FLOAT,
          nullable: false,
          description: 'Order total amount',
          isPrimaryKey: false,
          isForeignKey: false
        },
        {
          name: 'order_date',
          dataType: DataType.DATE,
          nullable: false,
          description: 'Date order was placed',
          isPrimaryKey: false,
          isForeignKey: false
        },
        {
          name: 'status',
          dataType: DataType.STRING,
          nullable: false,
          description: 'Order status',
          isPrimaryKey: false,
          isForeignKey: false
        }
      ],
      relationships: [
        {
          id: '2',
          type: RelationshipType.MANY_TO_MANY,
          sourceTable: 'orders',
          targetTable: 'users',
          joinKeys: [
            {
              sourceColumn: 'user_id',
              targetColumn: 'id'
            }
          ]
        }
      ],
      createdAt: new Date('2024-01-08'),
      updatedAt: new Date('2024-08-03')
    },
    {
      id: '3',
      name: 'products',
      schema: 'inventory',
      database: 'analytics',
      columns: [
        {
          name: 'id',
          dataType: DataType.INTEGER,
          nullable: false,
          description: 'Unique product identifier',
          isPrimaryKey: true,
          isForeignKey: false
        },
        {
          name: 'name',
          dataType: DataType.STRING,
          nullable: false,
          description: 'Product name',
          isPrimaryKey: false,
          isForeignKey: false
        },
        {
          name: 'price',
          dataType: DataType.FLOAT,
          nullable: false,
          description: 'Product price',
          isPrimaryKey: false,
          isForeignKey: false
        },
        {
          name: 'category_id',
          dataType: DataType.INTEGER,
          nullable: true,
          description: 'Product category reference',
          isPrimaryKey: false,
          isForeignKey: true
        }
      ],
      relationships: [],
      createdAt: new Date('2024-01-10'),
      updatedAt: new Date('2024-08-05')
    },
    {
      id: '4',
      name: 'categories',
      schema: 'inventory',
      database: 'analytics',
      columns: [
        {
          name: 'id',
          dataType: DataType.INTEGER,
          nullable: false,
          description: 'Unique category identifier',
          isPrimaryKey: true,
          isForeignKey: false
        },
        {
          name: 'name',
          dataType: DataType.STRING,
          nullable: false,
          description: 'Category name',
          isPrimaryKey: false,
          isForeignKey: false
        },
        {
          name: 'parent_id',
          dataType: DataType.INTEGER,
          nullable: true,
          description: 'Parent category reference',
          isPrimaryKey: false,
          isForeignKey: true
        }
      ],
      relationships: [
        {
          id: '3',
          type: RelationshipType.ONE_TO_MANY,
          sourceTable: 'categories',
          targetTable: 'products',
          joinKeys: [
            {
              sourceColumn: 'id',
              targetColumn: 'category_id'
            }
          ]
        }
      ],
      createdAt: new Date('2024-01-08'),
      updatedAt: new Date('2024-08-02')
    }
  ];

  private metricsSubject = new BehaviorSubject<MetricDefinition[]>(this.mockMetrics);
  private dimensionsSubject = new BehaviorSubject<DimensionDefinition[]>(this.mockDimensions);
  private tablesSubject = new BehaviorSubject<SourceTable[]>(this.mockTables);

  public metrics$ = this.metricsSubject.asObservable();
  public dimensions$ = this.dimensionsSubject.asObservable();
  public tables$ = this.tablesSubject.asObservable();

  getMetrics(): Observable<MetricDefinition[]> {
    return this.metrics$;
  }

  getDimensions(): Observable<DimensionDefinition[]> {
    return this.dimensions$;
  }

  getTables(): Observable<SourceTable[]> {
    return this.tables$;
  }

  refreshCatalog(): void {
    // Simulate refresh by re-emitting current data
    this.metricsSubject.next([...this.mockMetrics]);
    this.dimensionsSubject.next([...this.mockDimensions]);
    this.tablesSubject.next([...this.mockTables]);
  }
}