"""
Unit tests for logical query planner.
"""
import pytest
from unittest.mock import Mock, patch
from query_engine.logical_planner import LogicalPlanner, LogicalPlan, Operation, Filter, Join, Aggregation
from catalog.models import MetricDefinition, DimensionDefinition, SourceTable


@pytest.mark.django_db
class TestLogicalPlanner:
    """Test cases for LogicalPlanner."""

    @pytest.fixture
    def planner(self):
        """Create a LogicalPlanner instance."""
        return LogicalPlanner()

    @pytest.fixture
    def sample_catalog_data(self, test_user):
        """Create sample catalog data for testing."""
        # Create source table
        source_table = SourceTable.objects.create(
            name='sales',
            schema='public',
            database='analytics',
            columns=[
                {'name': 'id', 'data_type': 'integer', 'primary_key': True},
                {'name': 'amount', 'data_type': 'decimal', 'primary_key': False},
                {'name': 'region', 'data_type': 'string', 'primary_key': False},
                {'name': 'date', 'data_type': 'date', 'primary_key': False}
            ],
            created_by=test_user
        )

        # Create metric
        metric = MetricDefinition.objects.create(
            name='total_revenue',
            description='Total revenue',
            formula='SUM(sales.amount)',
            data_type='number',
            dimensions=['region', 'date'],
            created_by=test_user
        )

        # Create dimension
        dimension = DimensionDefinition.objects.create(
            name='sales_region',
            description='Sales region',
            data_type='string',
            source_column='sales.region',
            hierarchy_level=1,
            created_by=test_user
        )

        return {
            'source_table': source_table,
            'metric': metric,
            'dimension': dimension
        }

    def test_create_logical_plan_simple_metric(self, planner, sample_catalog_data):
        """Test creating a logical plan for a simple metric query."""
        query_request = {
            'type': 'structured',
            'metrics': ['total_revenue'],
            'dimensions': ['sales_region'],
            'filters': []
        }

        plan = planner.create_logical_plan(query_request)

        assert isinstance(plan, LogicalPlan)
        assert len(plan.operations) > 0
        assert any(op.type == 'aggregate' for op in plan.operations)
        assert len(plan.data_sources) == 1
        assert plan.data_sources[0].name == 'sales'

    def test_create_logical_plan_with_filters(self, planner, sample_catalog_data):
        """Test creating a logical plan with filters."""
        query_request = {
            'type': 'structured',
            'metrics': ['total_revenue'],
            'dimensions': ['sales_region'],
            'filters': [
                {
                    'column': 'sales.region',
                    'operator': '=',
                    'value': 'North'
                }
            ]
        }

        plan = planner.create_logical_plan(query_request)

        assert len(plan.filters) == 1
        assert plan.filters[0].column == 'sales.region'
        assert plan.filters[0].operator == '='
        assert plan.filters[0].value == 'North'

    def test_create_logical_plan_multiple_metrics(self, planner, test_user, sample_catalog_data):
        """Test creating a logical plan with multiple metrics."""
        # Create another metric
        MetricDefinition.objects.create(
            name='avg_revenue',
            description='Average revenue',
            formula='AVG(sales.amount)',
            data_type='number',
            dimensions=['region'],
            created_by=test_user
        )

        query_request = {
            'type': 'structured',
            'metrics': ['total_revenue', 'avg_revenue'],
            'dimensions': ['sales_region'],
            'filters': []
        }

        plan = planner.create_logical_plan(query_request)

        assert len(plan.aggregations) == 2
        assert any(agg.function == 'SUM' for agg in plan.aggregations)
        assert any(agg.function == 'AVG' for agg in plan.aggregations)

    def test_optimize_plan_filter_pushdown(self, planner, sample_catalog_data):
        """Test query optimization with filter pushdown."""
        # Create a plan with filters that can be pushed down
        plan = LogicalPlan(
            operations=[
                Operation(type='scan', table='sales'),
                Operation(type='filter', condition='region = "North"'),
                Operation(type='aggregate', function='SUM', column='amount')
            ],
            data_sources=[sample_catalog_data['source_table']],
            filters=[Filter(column='sales.region', operator='=', value='North')],
            aggregations=[Aggregation(function='SUM', column='sales.amount', alias='total_revenue')]
        )

        optimized_plan = planner.optimize_plan(plan)

        # Check that filter operation comes before aggregate
        filter_index = next(i for i, op in enumerate(optimized_plan.operations) if op.type == 'filter')
        aggregate_index = next(i for i, op in enumerate(optimized_plan.operations) if op.type == 'aggregate')
        assert filter_index < aggregate_index

    def test_optimize_plan_join_optimization(self, planner, test_user, sample_catalog_data):
        """Test query optimization with join optimization."""
        # Create another source table for join
        customers_table = SourceTable.objects.create(
            name='customers',
            schema='public',
            database='analytics',
            columns=[
                {'name': 'id', 'data_type': 'integer', 'primary_key': True},
                {'name': 'name', 'data_type': 'string', 'primary_key': False}
            ],
            created_by=test_user
        )

        plan = LogicalPlan(
            operations=[
                Operation(type='scan', table='sales'),
                Operation(type='scan', table='customers'),
                Operation(type='join', condition='sales.customer_id = customers.id')
            ],
            data_sources=[sample_catalog_data['source_table'], customers_table],
            joins=[Join(
                type='inner',
                left_table='sales',
                right_table='customers',
                condition='sales.customer_id = customers.id'
            )]
        )

        optimized_plan = planner.optimize_plan(plan)

        # Verify join optimization was applied
        assert len(optimized_plan.joins) == 1
        assert optimized_plan.joins[0].type == 'inner'

    def test_validate_query_plan_valid(self, planner, sample_catalog_data):
        """Test validation of a valid query plan."""
        plan = LogicalPlan(
            operations=[
                Operation(type='scan', table='sales'),
                Operation(type='aggregate', function='SUM', column='amount')
            ],
            data_sources=[sample_catalog_data['source_table']],
            aggregations=[Aggregation(function='SUM', column='sales.amount', alias='total_revenue')]
        )

        validation_result = planner.validate_query_plan(plan)

        assert validation_result.is_valid is True
        assert len(validation_result.errors) == 0

    def test_validate_query_plan_invalid_column(self, planner, sample_catalog_data):
        """Test validation of a query plan with invalid column reference."""
        plan = LogicalPlan(
            operations=[
                Operation(type='scan', table='sales'),
                Operation(type='aggregate', function='SUM', column='nonexistent_column')
            ],
            data_sources=[sample_catalog_data['source_table']],
            aggregations=[Aggregation(function='SUM', column='sales.nonexistent_column', alias='invalid_metric')]
        )

        validation_result = planner.validate_query_plan(plan)

        assert validation_result.is_valid is False
        assert len(validation_result.errors) > 0
        assert 'nonexistent_column' in str(validation_result.errors[0])

    def test_validate_query_plan_invalid_table(self, planner):
        """Test validation of a query plan with invalid table reference."""
        plan = LogicalPlan(
            operations=[
                Operation(type='scan', table='nonexistent_table')
            ],
            data_sources=[],
            aggregations=[]
        )

        validation_result = planner.validate_query_plan(plan)

        assert validation_result.is_valid is False
        assert len(validation_result.errors) > 0

    def test_estimate_query_cost(self, planner, sample_catalog_data):
        """Test query cost estimation."""
        plan = LogicalPlan(
            operations=[
                Operation(type='scan', table='sales'),
                Operation(type='filter', condition='region = "North"'),
                Operation(type='aggregate', function='SUM', column='amount')
            ],
            data_sources=[sample_catalog_data['source_table']],
            filters=[Filter(column='sales.region', operator='=', value='North')],
            aggregations=[Aggregation(function='SUM', column='sales.amount', alias='total_revenue')]
        )

        cost_estimate = planner.estimate_cost(plan)

        assert cost_estimate.estimated_rows > 0
        assert cost_estimate.estimated_execution_time > 0
        assert cost_estimate.complexity_score >= 1

    def test_resolve_metric_dependencies(self, planner, test_user, sample_catalog_data):
        """Test resolving metric dependencies."""
        # Create a metric that depends on another metric
        base_metric = MetricDefinition.objects.create(
            name='base_revenue',
            description='Base revenue calculation',
            formula='SUM(sales.amount)',
            data_type='number',
            created_by=test_user
        )

        derived_metric = MetricDefinition.objects.create(
            name='revenue_growth',
            description='Revenue growth calculation',
            formula='(current_revenue - base_revenue) / base_revenue * 100',
            data_type='number',
            created_by=test_user
        )

        dependencies = planner.resolve_metric_dependencies('revenue_growth')

        assert 'base_revenue' in dependencies
        assert len(dependencies) >= 1

    def test_apply_security_filters(self, planner, test_user, sample_catalog_data):
        """Test applying security filters to query plan."""
        plan = LogicalPlan(
            operations=[
                Operation(type='scan', table='sales')
            ],
            data_sources=[sample_catalog_data['source_table']]
        )

        # Mock user with row-level security
        user_with_rls = Mock()
        user_with_rls.get_row_level_filters.return_value = [
            Filter(column='sales.region', operator='IN', value=['North', 'South'])
        ]

        secured_plan = planner.apply_security_filters(plan, user_with_rls)

        assert len(secured_plan.filters) == 1
        assert secured_plan.filters[0].column == 'sales.region'
        assert secured_plan.filters[0].operator == 'IN'

    def test_handle_complex_aggregations(self, planner, test_user, sample_catalog_data):
        """Test handling complex aggregation scenarios."""
        # Create metric with complex formula
        complex_metric = MetricDefinition.objects.create(
            name='weighted_avg_revenue',
            description='Weighted average revenue',
            formula='SUM(sales.amount * sales.weight) / SUM(sales.weight)',
            data_type='number',
            created_by=test_user
        )

        query_request = {
            'type': 'structured',
            'metrics': ['weighted_avg_revenue'],
            'dimensions': ['sales_region'],
            'filters': []
        }

        plan = planner.create_logical_plan(query_request)

        # Should handle complex aggregation formula
        assert len(plan.aggregations) >= 1
        assert any('weight' in str(agg.column) for agg in plan.aggregations)

    def test_plan_serialization(self, planner, sample_catalog_data):
        """Test logical plan serialization and deserialization."""
        plan = LogicalPlan(
            operations=[
                Operation(type='scan', table='sales'),
                Operation(type='aggregate', function='SUM', column='amount')
            ],
            data_sources=[sample_catalog_data['source_table']],
            aggregations=[Aggregation(function='SUM', column='sales.amount', alias='total_revenue')]
        )

        # Serialize plan
        serialized = planner.serialize_plan(plan)
        assert isinstance(serialized, dict)
        assert 'operations' in serialized
        assert 'data_sources' in serialized

        # Deserialize plan
        deserialized_plan = planner.deserialize_plan(serialized)
        assert isinstance(deserialized_plan, LogicalPlan)
        assert len(deserialized_plan.operations) == len(plan.operations)
        assert len(deserialized_plan.aggregations) == len(plan.aggregations)