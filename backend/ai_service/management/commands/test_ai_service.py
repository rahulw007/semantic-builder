"""
Management command to test AI service functionality.
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.conf import settings

from ai_service.services import AIService, AIServiceError


class Command(BaseCommand):
    help = 'Test AI service functionality'

    def add_arguments(self, parser):
        parser.add_argument(
            '--query',
            type=str,
            default='show me total revenue by date',
            help='Natural language query to test'
        )
        parser.add_argument(
            '--tables',
            nargs='+',
            default=['users', 'orders'],
            help='Tables for join suggestion test'
        )
        parser.add_argument(
            '--metric-description',
            type=str,
            default='Calculate the average order value for customers',
            help='Description for metric generation test'
        )

    def handle(self, *args, **options):
        if not settings.OPENAI_API_KEY:
            self.stdout.write(
                self.style.ERROR('OPENAI_API_KEY not configured. Set environment variable to test AI service.')
            )
            return

        # Get or create test user
        user, created = User.objects.get_or_create(
            username='ai_test_user',
            defaults={
                'email': 'ai_test@example.com',
                'first_name': 'AI',
                'last_name': 'Test'
            }
        )

        ai_service = AIService()

        self.stdout.write(self.style.SUCCESS('Testing AI Service...'))
        self.stdout.write('=' * 50)

        # Test 1: Natural Language Query Interpretation
        self.stdout.write('\n1. Testing Natural Language Query Interpretation')
        self.stdout.write(f'Query: "{options["query"]}"')
        
        try:
            intent = ai_service.interpret_natural_language(
                query=options['query'],
                user=user
            )
            
            self.stdout.write(self.style.SUCCESS('✓ Query interpretation successful'))
            self.stdout.write(f'  Query Type: {intent.query_type}')
            self.stdout.write(f'  Confidence: {intent.confidence:.2f}')
            self.stdout.write(f'  Metrics: {intent.metrics}')
            self.stdout.write(f'  Dimensions: {intent.dimensions}')
            self.stdout.write(f'  SQL Preview: {intent.sql_preview[:100]}...' if intent.sql_preview else '  SQL Preview: None')
            
            if intent.clarification_needed:
                self.stdout.write(f'  Clarification needed: {intent.clarification_questions}')
                
        except AIServiceError as e:
            self.stdout.write(self.style.ERROR(f'✗ Query interpretation failed: {e}'))

        # Test 2: Join Suggestions
        self.stdout.write('\n2. Testing Join Suggestions')
        self.stdout.write(f'Tables: {options["tables"]}')
        
        try:
            suggestions = ai_service.suggest_joins(
                tables=options['tables'],
                user=user
            )
            
            self.stdout.write(self.style.SUCCESS(f'✓ Join suggestions successful ({len(suggestions)} suggestions)'))
            for i, suggestion in enumerate(suggestions[:3]):  # Show first 3
                self.stdout.write(f'  Suggestion {i+1}:')
                self.stdout.write(f'    {suggestion["source_table"]} -> {suggestion["target_table"]}')
                self.stdout.write(f'    Confidence: {suggestion["confidence_score"]:.2f}')
                self.stdout.write(f'    Reasoning: {suggestion["reasoning"][:80]}...')
                
        except AIServiceError as e:
            self.stdout.write(self.style.ERROR(f'✗ Join suggestions failed: {e}'))

        # Test 3: Metric Generation
        self.stdout.write('\n3. Testing Metric Generation')
        self.stdout.write(f'Description: "{options["metric_description"]}"')
        
        try:
            metric_def = ai_service.generate_metric_definition(
                description=options['metric_description'],
                business_context='Testing AI metric generation',
                user=user
            )
            
            self.stdout.write(self.style.SUCCESS('✓ Metric generation successful'))
            self.stdout.write(f'  Name: {metric_def["name"]}')
            self.stdout.write(f'  Description: {metric_def["description"]}')
            self.stdout.write(f'  Formula: {metric_def["formula"]}')
            self.stdout.write(f'  Data Type: {metric_def["data_type"]}')
            self.stdout.write(f'  Confidence: {metric_def["confidence_score"]:.2f}')
            self.stdout.write(f'  Suggested Dimensions: {metric_def["suggested_dimensions"]}')
            
        except AIServiceError as e:
            self.stdout.write(self.style.ERROR(f'✗ Metric generation failed: {e}'))

        # Test 4: Catalog Context
        self.stdout.write('\n4. Testing Catalog Context')
        
        try:
            context = ai_service.get_catalog_context()
            
            self.stdout.write(self.style.SUCCESS('✓ Catalog context retrieval successful'))
            self.stdout.write(f'  Metrics: {len(context.metrics)}')
            self.stdout.write(f'  Dimensions: {len(context.dimensions)}')
            self.stdout.write(f'  Tables: {len(context.tables)}')
            self.stdout.write(f'  Relationships: {len(context.relationships)}')
            
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'✗ Catalog context failed: {e}'))

        self.stdout.write('\n' + '=' * 50)
        self.stdout.write(self.style.SUCCESS('AI Service testing completed!'))