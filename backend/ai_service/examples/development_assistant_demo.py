"""
Demo script showing AI development assistant capabilities.
This script demonstrates code generation and development assistance features.
"""

import os
import sys
import django
from unittest.mock import Mock, patch
import json

# Setup Django
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'semantic_platform.settings')
django.setup()

from ai_service.development_assistant import DevelopmentAssistant, JoinSuggestion, GeneratedCode, MetricSuggestion


def demo_relationship_analysis():
    """Demonstrate AI-powered relationship analysis."""
    print("\n" + "="*60)
    print("DEMO: AI-Powered Table Relationship Analysis")
    print("="*60)
    
    tables = ['customers', 'orders', 'products', 'order_items']
    
    print(f"Analyzing relationships between tables: {', '.join(tables)}")
    
    # Mock comprehensive relationship analysis
    mock_suggestions = [
        JoinSuggestion(
            source_table='customers',
            target_table='orders',
            join_keys=[{
                'source_column': 'id',
                'target_column': 'customer_id',
                'data_type_match': True,
                'nullable_considerations': 'Foreign key is not nullable, ensuring referential integrity'
            }],
            join_type='inner',
            confidence=0.95,
            reasoning='Strong foreign key relationship detected based on naming convention (id -> customer_id) and data type compatibility. Primary key to foreign key pattern is clear.',
            sql_example='SELECT c.email, COUNT(o.id) as order_count FROM customers c INNER JOIN orders o ON c.id = o.customer_id GROUP BY c.id, c.email'
        ),
        JoinSuggestion(
            source_table='orders',
            target_table='order_items',
            join_keys=[{
                'source_column': 'id',
                'target_column': 'order_id',
                'data_type_match': True,
                'nullable_considerations': 'Foreign key is not nullable'
            }],
            join_type='inner',
            confidence=0.92,
            reasoning='Clear one-to-many relationship where each order can have multiple items. Standard e-commerce pattern.',
            sql_example='SELECT o.order_date, SUM(oi.quantity * oi.unit_price) as total FROM orders o INNER JOIN order_items oi ON o.id = oi.order_id GROUP BY o.id, o.order_date'
        ),
        JoinSuggestion(
            source_table='products',
            target_table='order_items',
            join_keys=[{
                'source_column': 'id',
                'target_column': 'product_id',
                'data_type_match': True,
                'nullable_considerations': 'Foreign key is not nullable'
            }],
            join_type='inner',
            confidence=0.88,
            reasoning='Product catalog relationship where order items reference specific products. Essential for product analytics.',
            sql_example='SELECT p.name, SUM(oi.quantity) as total_sold FROM products p INNER JOIN order_items oi ON p.id = oi.product_id GROUP BY p.id, p.name'
        )
    ]
    
    print(f"\nFound {len(mock_suggestions)} relationship suggestions:")
    
    for i, suggestion in enumerate(mock_suggestions):
        print(f"\n--- Relationship {i+1} ---")
        print(f"Tables: {suggestion.source_table} -> {suggestion.target_table}")
        print(f"Join Type: {suggestion.join_type.upper()}")
        print(f"Confidence: {suggestion.confidence:.1%}")
        
        for join_key in suggestion.join_keys:
            print(f"Join Key: {join_key['source_column']} = {join_key['target_column']}")
            print(f"Data Types Match: {join_key['data_type_match']}")
        
        print(f"Reasoning: {suggestion.reasoning}")
        print(f"SQL Example:")
        print(f"  {suggestion.sql_example}")


def demo_sql_generation():
    """Demonstrate AI-powered SQL code generation."""
    print("\n" + "="*60)
    print("DEMO: AI-Powered SQL Code Generation")
    print("="*60)
    
    requests = [
        {
            'description': 'Calculate monthly revenue trends with year-over-year comparison',
            'engine': 'postgresql'
        },
        {
            'description': 'Find top 10 customers by lifetime value with their order statistics',
            'engine': 'snowflake'
        },
        {
            'description': 'Create a cohort analysis showing customer retention by signup month',
            'engine': 'duckdb'
        }
    ]
    
    mock_responses = [
        GeneratedCode(
            code='''-- Monthly revenue trends with year-over-year comparison
WITH monthly_revenue AS (
    SELECT 
        DATE_TRUNC('month', order_date) as month,
        EXTRACT(year FROM order_date) as year,
        SUM(total_amount) as revenue
    FROM orders 
    WHERE order_date >= CURRENT_DATE - INTERVAL '2 years'
    GROUP BY DATE_TRUNC('month', order_date), EXTRACT(year FROM order_date)
),
revenue_with_yoy AS (
    SELECT 
        month,
        year,
        revenue,
        LAG(revenue, 12) OVER (ORDER BY month) as prev_year_revenue,
        ROUND(
            ((revenue - LAG(revenue, 12) OVER (ORDER BY month)) / 
             NULLIF(LAG(revenue, 12) OVER (ORDER BY month), 0)) * 100, 2
        ) as yoy_growth_pct
    FROM monthly_revenue
)
SELECT 
    month,
    year,
    revenue,
    prev_year_revenue,
    yoy_growth_pct
FROM revenue_with_yoy
ORDER BY month DESC;''',
            code_type='sql',
            explanation='This query calculates monthly revenue trends and compares them year-over-year. It uses CTEs for clarity, window functions for the YoY comparison, and handles edge cases like division by zero.',
            dependencies=['orders'],
            test_cases=[
                {
                    'description': 'Test with 2+ years of data',
                    'sample_input': 'Orders table with dates spanning multiple years',
                    'expected_output': 'Monthly revenue with YoY growth percentages'
                }
            ],
            confidence=0.92,
            best_practices=[
                'Use CTEs for complex logic breakdown',
                'Handle division by zero with NULLIF',
                'Use window functions for time-based comparisons',
                'Include proper date filtering for performance'
            ]
        ),
        GeneratedCode(
            code='''-- Top 10 customers by lifetime value with order statistics (Snowflake)
WITH customer_metrics AS (
    SELECT 
        c.id as customer_id,
        c.email,
        c.segment,
        c.created_at as signup_date,
        COUNT(o.id) as total_orders,
        SUM(o.total_amount) as lifetime_value,
        AVG(o.total_amount) as avg_order_value,
        MIN(o.order_date) as first_order_date,
        MAX(o.order_date) as last_order_date,
        DATEDIFF('day', MIN(o.order_date), MAX(o.order_date)) as customer_lifespan_days
    FROM customers c
    INNER JOIN orders o ON c.id = o.customer_id
    GROUP BY c.id, c.email, c.segment, c.created_at
),
ranked_customers AS (
    SELECT 
        *,
        ROW_NUMBER() OVER (ORDER BY lifetime_value DESC) as ltv_rank,
        ROUND(lifetime_value / NULLIF(customer_lifespan_days, 0), 2) as daily_value
    FROM customer_metrics
)
SELECT 
    customer_id,
    email,
    segment,
    signup_date,
    total_orders,
    lifetime_value,
    avg_order_value,
    first_order_date,
    last_order_date,
    customer_lifespan_days,
    daily_value,
    ltv_rank
FROM ranked_customers
WHERE ltv_rank <= 10
ORDER BY lifetime_value DESC;''',
            code_type='sql',
            explanation='Snowflake-optimized query to find top customers by lifetime value. Uses Snowflake-specific functions like DATEDIFF and includes comprehensive customer metrics for analysis.',
            dependencies=['customers', 'orders'],
            test_cases=[
                {
                    'description': 'Test with various customer segments',
                    'sample_input': 'Customers and orders with different segments and date ranges',
                    'expected_output': 'Top 10 customers ranked by lifetime value with detailed metrics'
                }
            ],
            confidence=0.89,
            best_practices=[
                'Use Snowflake-specific date functions',
                'Include comprehensive customer metrics',
                'Use window functions for ranking',
                'Handle edge cases in calculations'
            ]
        )
    ]
    
    for i, (request, mock_response) in enumerate(zip(requests[:2], mock_responses)):
        print(f"\n--- SQL Generation {i+1} ---")
        print(f"Request: {request['description']}")
        print(f"Target Engine: {request['engine']}")
        print(f"Confidence: {mock_response.confidence:.1%}")
        
        print(f"\nGenerated SQL:")
        print(mock_response.code)
        
        print(f"\nExplanation:")
        print(mock_response.explanation)
        
        print(f"\nBest Practices Applied:")
        for practice in mock_response.best_practices:
            print(f"  • {practice}")
        
        print(f"\nDependencies: {', '.join(mock_response.dependencies)}")


def demo_dbt_model_generation():
    """Demonstrate AI-powered dbt model generation."""
    print("\n" + "="*60)
    print("DEMO: AI-Powered dbt Model Generation")
    print("="*60)
    
    description = "Create a customer segmentation model based on RFM analysis (Recency, Frequency, Monetary)"
    
    mock_dbt_model = GeneratedCode(
        code='''{{ config(
    materialized='table',
    indexes=[
        {'columns': ['customer_id'], 'unique': true},
        {'columns': ['rfm_segment']},
        {'columns': ['last_order_date']}
    ]
) }}

{%- set analysis_date = var('analysis_date', 'current_date') -%}

with customer_orders as (
    select 
        customer_id,
        order_date,
        total_amount,
        row_number() over (partition by customer_id order by order_date desc) as order_recency_rank
    from {{ ref('orders') }}
    where order_date <= {{ analysis_date }}
),

rfm_metrics as (
    select 
        customer_id,
        -- Recency: days since last order
        {{ analysis_date }} - max(order_date) as recency_days,
        -- Frequency: total number of orders
        count(*) as frequency,
        -- Monetary: total amount spent
        sum(total_amount) as monetary_value,
        max(order_date) as last_order_date,
        min(order_date) as first_order_date
    from customer_orders
    group by customer_id
),

rfm_scores as (
    select 
        *,
        -- Calculate RFM scores (1-5 scale)
        ntile(5) over (order by recency_days) as recency_score,
        ntile(5) over (order by frequency desc) as frequency_score,
        ntile(5) over (order by monetary_value desc) as monetary_score
    from rfm_metrics
),

rfm_segments as (
    select 
        *,
        -- Create RFM segment string
        concat(recency_score, frequency_score, monetary_score) as rfm_string,
        -- Assign business-friendly segment names
        case 
            when recency_score >= 4 and frequency_score >= 4 and monetary_score >= 4 then 'Champions'
            when recency_score >= 3 and frequency_score >= 3 and monetary_score >= 3 then 'Loyal Customers'
            when recency_score >= 4 and frequency_score <= 2 then 'New Customers'
            when recency_score <= 2 and frequency_score >= 3 then 'At Risk'
            when recency_score <= 2 and frequency_score <= 2 and monetary_score >= 3 then 'Cannot Lose Them'
            when recency_score <= 2 and frequency_score <= 2 and monetary_score <= 2 then 'Lost'
            else 'Others'
        end as rfm_segment
    from rfm_scores
)

select 
    customer_id,
    recency_days,
    frequency,
    monetary_value,
    last_order_date,
    first_order_date,
    recency_score,
    frequency_score,
    monetary_score,
    rfm_string,
    rfm_segment,
    -- Additional calculated fields
    round(monetary_value / frequency, 2) as avg_order_value,
    {{ analysis_date }} as analysis_date
from rfm_segments''',
        code_type='dbt_model',
        explanation='Comprehensive dbt model for RFM (Recency, Frequency, Monetary) customer segmentation. Uses dbt best practices including proper configuration, variables, and business logic for customer classification.',
        dependencies=['orders'],
        test_cases=[
            {
                'test_type': 'unique',
                'column': 'customer_id',
                'description': 'Ensure each customer appears only once'
            },
            {
                'test_type': 'not_null',
                'column': 'customer_id',
                'description': 'Ensure customer_id is never null'
            },
            {
                'test_type': 'accepted_values',
                'column': 'rfm_segment',
                'description': 'Ensure only valid segment names are used'
            }
        ],
        confidence=0.94,
        best_practices=[
            'Use dbt configuration for materialization and indexes',
            'Implement variables for flexible analysis dates',
            'Use CTEs for clear logic separation',
            'Include business-friendly segment names',
            'Add comprehensive documentation',
            'Include calculated fields for additional insights'
        ]
    )
    
    print(f"Request: {description}")
    print(f"Confidence: {mock_dbt_model.confidence:.1%}")
    
    print(f"\nGenerated dbt Model:")
    print(mock_dbt_model.code)
    
    print(f"\nExplanation:")
    print(mock_dbt_model.explanation)
    
    print(f"\nSuggested Tests:")
    for test in mock_dbt_model.test_cases:
        print(f"  • {test['test_type']}: {test['column']} - {test['description']}")
    
    print(f"\nBest Practices Applied:")
    for practice in mock_dbt_model.best_practices:
        print(f"  • {practice}")


def demo_comprehensive_metric_generation():
    """Demonstrate comprehensive metric generation."""
    print("\n" + "="*60)
    print("DEMO: Comprehensive AI Metric Generation")
    print("="*60)
    
    description = "Create a customer health score that combines engagement, purchase behavior, and support interactions"
    business_context = "Need a single metric to identify at-risk customers for proactive retention efforts"
    
    mock_metric = MetricSuggestion(
        name='customer_health_score',
        description='Composite score measuring customer engagement, purchase behavior, and support satisfaction to identify customer health and retention risk',
        formula='''
CASE 
    WHEN recent_orders.order_count = 0 THEN 0
    ELSE LEAST(100, GREATEST(0,
        -- Engagement component (40% weight)
        (COALESCE(engagement.login_frequency, 0) * 0.4) +
        -- Purchase behavior component (40% weight)  
        (LEAST(100, recent_orders.order_count * 10 + recent_orders.avg_order_value / 10) * 0.4) +
        -- Support satisfaction component (20% weight)
        (COALESCE(support.avg_satisfaction, 50) * 0.2)
    ))
END''',
        data_type='float',
        dimensions=['customer_segment', 'signup_date', 'last_order_date', 'support_tier'],
        business_context='This metric enables proactive customer retention by identifying at-risk customers before they churn. Scores below 30 indicate high churn risk, 30-70 moderate risk, and above 70 healthy customers. Used by Customer Success teams for prioritizing outreach and by Marketing for targeted retention campaigns.',
        yaml_spec='''metrics:
  - name: customer_health_score
    description: Composite score measuring customer engagement, purchase behavior, and support satisfaction
    formula: |
      CASE 
        WHEN recent_orders.order_count = 0 THEN 0
        ELSE LEAST(100, GREATEST(0,
          (COALESCE(engagement.login_frequency, 0) * 0.4) +
          (LEAST(100, recent_orders.order_count * 10 + recent_orders.avg_order_value / 10) * 0.4) +
          (COALESCE(support.avg_satisfaction, 50) * 0.2)
        ))
      END
    data_type: float
    dimensions: 
      - customer_segment
      - signup_date  
      - last_order_date
      - support_tier
    owner: Customer Success Team
    tags: [customer_health, retention, engagement]
    business_context: Identifies at-risk customers for proactive retention efforts
    update_frequency: daily
    thresholds:
      critical: 30
      warning: 70
      healthy: 100''',
        validation_notes=[
            'Score should be between 0 and 100',
            'Customers with no orders should have score of 0',
            'Missing engagement data should not cause null scores',
            'Support satisfaction should default to neutral (50) if no interactions',
            'Alert if more than 5% of customers have score below 30'
        ],
        confidence=0.91
    )
    
    print(f"Request: {description}")
    print(f"Business Context: {business_context}")
    print(f"Confidence: {mock_metric.confidence:.1%}")
    
    print(f"\nGenerated Metric:")
    print(f"Name: {mock_metric.name}")
    print(f"Description: {mock_metric.description}")
    print(f"Data Type: {mock_metric.data_type}")
    
    print(f"\nFormula:")
    print(mock_metric.formula)
    
    print(f"\nDimensions: {', '.join(mock_metric.dimensions)}")
    
    print(f"\nBusiness Context:")
    print(mock_metric.business_context)
    
    print(f"\nValidation Notes:")
    for note in mock_metric.validation_notes:
        print(f"  • {note}")
    
    print(f"\nYAML Specification:")
    print(mock_metric.yaml_spec)


def main():
    """Run the development assistant demonstration."""
    print("AI-Powered Development Assistant")
    print("Code Generation and Development Support Demo")
    print("=" * 60)
    
    print("\nThis demo showcases the development assistant capabilities:")
    print("1. Table Relationship Analysis")
    print("2. SQL Code Generation")
    print("3. dbt Model Generation")
    print("4. Comprehensive Metric Generation")
    
    print("\nNote: This demo uses mock responses to show expected functionality.")
    print("In production, these would be powered by OpenAI's language models.")
    
    try:
        demo_relationship_analysis()
        demo_sql_generation()
        demo_dbt_model_generation()
        demo_comprehensive_metric_generation()
        
        print("\n" + "="*60)
        print("Development Assistant Demo completed successfully!")
        print("The AI development assistant is ready to help with:")
        print("• Advanced relationship analysis")
        print("• Multi-engine SQL generation")
        print("• dbt model creation")
        print("• Comprehensive metric development")
        print("="*60)
        
    except Exception as e:
        print(f"\nDemo failed: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()