#!/usr/bin/env python
"""
Demonstration script for enhanced semantic catalog models.
This script shows the key features implemented in task 2.2.
"""

import os
import sys
import django

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'semantic_platform.settings')
django.setup()

from django.contrib.auth.models import User
from catalog.models import (
    SourceTable, DimensionDefinition, MetricDefinition, 
    Relationship, CatalogVersion, DataType, RelationshipType
)
from catalog.spec_parser import SpecificationParser
from catalog.utils import CatalogImporter, CatalogExporter, CatalogValidator


def demo_enhanced_models():
    """Demonstrate the enhanced semantic catalog models."""
    
    print("=== Enhanced Semantic Catalog Models Demo ===\n")
    
    # Create a demo user
    user, created = User.objects.get_or_create(
        username='demo_user',
        defaults={'email': 'demo@example.com'}
    )
    if created:
        user.set_password('demo_password')
        user.save()
    
    print("1. Creating Source Tables with Enhanced Validation")
    print("-" * 50)
    
    # Create source tables with column specifications
    users_table = SourceTable(
        name='users',
        database='analytics',
        schema='public',
        description='User information and profiles',
        columns_spec={
            'columns': [
                {'name': 'id', 'data_type': 'integer', 'nullable': False, 'description': 'Unique user ID'},
                {'name': 'email', 'data_type': 'string', 'nullable': False, 'description': 'User email'},
                {'name': 'created_at', 'data_type': 'timestamp', 'nullable': False, 'description': 'Account creation time'},
                {'name': 'status', 'data_type': 'string', 'nullable': True, 'description': 'Account status'}
            ]
        },
        created_by=user,
        updated_by=user
    )
    
    try:
        users_table.full_clean()  # This validates the model
        users_table.save()
        print(f"✓ Created source table: {users_table}")
        print(f"  Columns: {users_table.get_column_names()}")
    except Exception as e:
        print(f"✗ Error creating users table: {e}")
    
    orders_table = SourceTable(
        name='orders',
        database='analytics',
        schema='public',
        description='Order transactions',
        columns_spec={
            'columns': [
                {'name': 'id', 'data_type': 'integer', 'nullable': False},
                {'name': 'user_id', 'data_type': 'integer', 'nullable': False},
                {'name': 'total_amount', 'data_type': 'float', 'nullable': False},
                {'name': 'order_date', 'data_type': 'date', 'nullable': False}
            ]
        },
        created_by=user,
        updated_by=user
    )
    
    try:
        orders_table.full_clean()
        orders_table.save()
        print(f"✓ Created source table: {orders_table}")
    except Exception as e:
        print(f"✗ Error creating orders table: {e}")
    
    print("\n2. Creating Dimensions with Column Reference Validation")
    print("-" * 55)
    
    # Create dimensions with validation
    user_id_dim = DimensionDefinition(
        name='user_id',
        description='User identifier dimension',
        data_type=DataType.INTEGER,
        source_table=users_table,
        source_column='id',
        hierarchy_level=0,
        tags=['user', 'identifier'],
        created_by=user,
        updated_by=user
    )
    
    try:
        user_id_dim.full_clean()
        user_id_dim.save()
        print(f"✓ Created dimension: {user_id_dim}")
        print(f"  Full reference: {user_id_dim.get_full_column_reference()}")
    except Exception as e:
        print(f"✗ Error creating user_id dimension: {e}")
    
    order_date_dim = DimensionDefinition(
        name='order_date',
        description='Order date dimension',
        data_type=DataType.DATE,
        source_table=orders_table,
        source_column='order_date',
        hierarchy_level=0,
        tags=['time', 'date'],
        created_by=user,
        updated_by=user
    )
    
    try:
        order_date_dim.full_clean()
        order_date_dim.save()
        print(f"✓ Created dimension: {order_date_dim}")
    except Exception as e:
        print(f"✗ Error creating order_date dimension: {e}")
    
    print("\n3. Creating Metrics with Dimension Reference Validation")
    print("-" * 55)
    
    # Create metrics with validation
    total_revenue = MetricDefinition(
        name='total_revenue',
        description='Total revenue from all orders',
        formula='SUM(orders.total_amount)',
        data_type=DataType.FLOAT,
        owner='Finance Team',
        dimensions=['order_date', 'user_id'],
        tags=['revenue', 'financial'],
        business_context='Key metric for tracking business performance',
        calculation_notes='Includes all completed orders',
        created_by=user,
        updated_by=user
    )
    
    try:
        total_revenue.full_clean()
        total_revenue.save()
        print(f"✓ Created metric: {total_revenue}")
        print(f"  Referenced tables: {total_revenue.get_referenced_tables()}")
    except Exception as e:
        print(f"✗ Error creating total_revenue metric: {e}")
    
    print("\n4. Creating Relationships with Join Key Validation")
    print("-" * 52)
    
    # Create relationship with validation
    user_orders_rel = Relationship(
        type=RelationshipType.ONE_TO_MANY,
        source_table=users_table,
        target_table=orders_table,
        join_keys=[
            {'source_column': 'id', 'target_column': 'user_id'}
        ],
        description='Users can have multiple orders',
        created_by=user,
        updated_by=user
    )
    
    try:
        user_orders_rel.full_clean()
        user_orders_rel.save()
        print(f"✓ Created relationship: {user_orders_rel}")
        print(f"  Join condition: {user_orders_rel.get_join_condition_sql()}")
    except Exception as e:
        print(f"✗ Error creating relationship: {e}")
    
    print("\n5. Demonstrating YAML/JSON Specification Parsing")
    print("-" * 50)
    
    # Test specification parsing
    sample_yaml = """
version: "1.0.0"
metadata:
  name: "Demo Catalog"
  description: "Demonstration catalog"
sources:
  - name: "products"
    database: "analytics"
    schema: "public"
    description: "Product information"
    columns:
      - name: "id"
        data_type: "integer"
        nullable: false
      - name: "name"
        data_type: "string"
        nullable: false
dimensions:
  - name: "product_id"
    description: "Product identifier"
    data_type: "integer"
    source_table: "analytics.public.products"
    source_column: "id"
metrics:
  - name: "product_count"
    description: "Total number of products"
    formula: "COUNT(DISTINCT products.id)"
    data_type: "integer"
    owner: "Product Team"
    dimensions: ["product_id"]
relationships: []
"""
    
    try:
        spec_dict = SpecificationParser.parse_yaml(sample_yaml)
        validation_errors = SpecificationParser.validate_specification(spec_dict)
        
        if validation_errors:
            print(f"✗ Specification validation failed:")
            for error in validation_errors:
                print(f"  - {error}")
        else:
            print("✓ YAML specification parsed and validated successfully")
            print(f"  Version: {spec_dict['version']}")
            print(f"  Sources: {len(spec_dict['sources'])}")
            print(f"  Dimensions: {len(spec_dict['dimensions'])}")
            print(f"  Metrics: {len(spec_dict['metrics'])}")
    except Exception as e:
        print(f"✗ Error parsing YAML: {e}")
    
    print("\n6. Creating Catalog Version for Audit Trail")
    print("-" * 45)
    
    # Export current catalog and create version
    try:
        current_catalog = CatalogExporter.export_current_catalog()
        
        version = CatalogVersion(
            version='1.0.0',
            description='Initial catalog version with demo data',
            specification=current_catalog,
            is_active=True,
            created_by=user,
            updated_by=user
        )
        version.full_clean()
        version.save()
        
        print(f"✓ Created catalog version: {version}")
        summary = version.get_summary()
        print(f"  Summary: {summary}")
    except Exception as e:
        print(f"✗ Error creating catalog version: {e}")
    
    print("\n7. Validating Catalog Integrity")
    print("-" * 35)
    
    # Validate catalog integrity
    try:
        validation_result = CatalogValidator.validate_catalog_integrity()
        
        if validation_result['is_valid']:
            print("✓ Catalog integrity check passed")
        else:
            print("✗ Catalog integrity check failed")
            for error in validation_result['errors']:
                print(f"  Error: {error}")
        
        for warning in validation_result['warnings']:
            print(f"  Warning: {warning}")
        
        print(f"  Summary: {validation_result['summary']}")
    except Exception as e:
        print(f"✗ Error validating catalog: {e}")
    
    print("\n8. Demonstrating Error Handling")
    print("-" * 35)
    
    # Try to create invalid models to show validation
    print("Testing validation errors...")
    
    # Invalid table name
    try:
        invalid_table = SourceTable(
            name='123invalid',  # Starts with number
            database='test',
            schema='public',
            columns_spec={'columns': []},
            created_by=user,
            updated_by=user
        )
        invalid_table.full_clean()
        print("✗ Should have failed validation")
    except Exception as e:
        print(f"✓ Correctly caught invalid table name: {type(e).__name__}")
    
    # Invalid dimension reference
    try:
        invalid_dim = DimensionDefinition(
            name='invalid_dim',
            description='Invalid dimension',
            data_type=DataType.STRING,
            source_table=users_table,
            source_column='nonexistent_column',  # Invalid column
            created_by=user,
            updated_by=user
        )
        invalid_dim.full_clean()
        print("✗ Should have failed validation")
    except Exception as e:
        print(f"✓ Correctly caught invalid column reference: {type(e).__name__}")
    
    print("\n=== Demo Complete ===")
    print("\nKey features demonstrated:")
    print("• Enhanced model validation with business rules")
    print("• YAML/JSON specification parsing and validation")
    print("• Audit trail with version control")
    print("• Comprehensive error handling and validation")
    print("• Catalog integrity checking")
    print("• Import/export functionality")


if __name__ == '__main__':
    demo_enhanced_models()