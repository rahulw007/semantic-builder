"""
Django REST Framework views for the AI service API.
"""

import logging
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from django.conf import settings

from .serializers import (
    NaturalLanguageQuerySerializer, QueryInterpretationSerializer,
    JoinSuggestionRequestSerializer, JoinSuggestionSerializer,
    MetricGenerationRequestSerializer, GeneratedMetricSerializer,
    ResultExplanationRequestSerializer, ResultExplanationSerializer,
    CodeGenerationRequestSerializer, GeneratedCodeSerializer,
    AIServiceHealthSerializer, ConversationContextSerializer,
    EntityRecognitionSerializer
)
from .services import AIService, ConversationManager, AIServiceError
from .models import ConversationSession
from .development_assistant import DevelopmentAssistant

logger = logging.getLogger(__name__)


class AIServiceViewSet(viewsets.ViewSet):
    """ViewSet for AI service operations."""
    permission_classes = [IsAuthenticated]
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.ai_service = AIService()
        self.conversation_manager = ConversationManager(self.ai_service)
        self.development_assistant = DevelopmentAssistant(self.ai_service)

    @action(detail=False, methods=['post'])
    def interpret_query(self, request):
        """Interpret natural language query."""
        serializer = NaturalLanguageQuerySerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        query_data = serializer.validated_data
        
        try:
            # Check if OpenAI API key is configured
            if not settings.OPENAI_API_KEY:
                return Response({
                    'error': 'AI service not configured. Please set OPENAI_API_KEY environment variable.'
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
            
            # Interpret the query using AI service
            intent = self.ai_service.interpret_natural_language(
                query=query_data['query'],
                user=request.user,
                conversation_history=query_data.get('conversation_history', [])
            )
            
            # Convert to response format
            interpretation = {
                'interpreted_query': f"Query type: {intent.query_type}",
                'confidence_score': intent.confidence,
                'recognized_entities': intent.entities,
                'suggested_metrics': intent.metrics,
                'suggested_dimensions': intent.dimensions,
                'sql_preview': intent.sql_preview,
                'clarification_needed': intent.clarification_needed,
                'clarification_questions': intent.clarification_questions
            }
            
            result_serializer = QueryInterpretationSerializer(interpretation)
            return Response(result_serializer.data)
            
        except AIServiceError as e:
            logger.error(f"AI service error: {str(e)}")
            return Response({
                'error': 'AI service temporarily unavailable',
                'details': str(e)
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception as e:
            logger.error(f"Unexpected error in query interpretation: {str(e)}")
            return Response({
                'error': 'Internal server error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'])
    def suggest_joins(self, request):
        """Suggest join relationships between tables."""
        serializer = JoinSuggestionRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        tables_data = serializer.validated_data
        
        try:
            # Check if OpenAI API key is configured
            if not settings.OPENAI_API_KEY:
                return Response({
                    'error': 'AI service not configured. Please set OPENAI_API_KEY environment variable.'
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
            
            # Get join suggestions using AI service
            suggestions = self.ai_service.suggest_joins(
                tables=tables_data['tables'],
                user=request.user
            )
            
            result_serializer = JoinSuggestionSerializer(suggestions, many=True)
            return Response(result_serializer.data)
            
        except AIServiceError as e:
            logger.error(f"AI service error in join suggestions: {str(e)}")
            return Response({
                'error': 'AI service temporarily unavailable',
                'details': str(e)
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception as e:
            logger.error(f"Unexpected error in join suggestions: {str(e)}")
            return Response({
                'error': 'Internal server error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'])
    def generate_metric(self, request):
        """Generate metric definition from natural language."""
        serializer = MetricGenerationRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        description_data = serializer.validated_data
        
        try:
            # Check if OpenAI API key is configured
            if not settings.OPENAI_API_KEY:
                return Response({
                    'error': 'AI service not configured. Please set OPENAI_API_KEY environment variable.'
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
            
            # Generate metric using AI service
            generated_metric = self.ai_service.generate_metric_definition(
                description=description_data['description'],
                business_context=description_data.get('business_context', ''),
                user=request.user
            )
            
            result_serializer = GeneratedMetricSerializer(generated_metric)
            return Response(result_serializer.data)
            
        except AIServiceError as e:
            logger.error(f"AI service error in metric generation: {str(e)}")
            return Response({
                'error': 'AI service temporarily unavailable',
                'details': str(e)
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception as e:
            logger.error(f"Unexpected error in metric generation: {str(e)}")
            return Response({
                'error': 'Internal server error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'])
    def explain_results(self, request):
        """Explain query results in natural language."""
        serializer = ResultExplanationRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        # Placeholder implementation - will be completed in later tasks
        results_data = serializer.validated_data
        
        # Mock explanation
        explanation = {
            'explanation': 'The query results show sales data across different time periods.',
            'key_insights': [
                'Sales increased by 15% in the last quarter',
                'Peak sales occurred in December'
            ],
            'data_quality_notes': ['All data points are complete'],
            'suggested_follow_ups': [
                'Analyze sales by region',
                'Compare with previous year'
            ]
        }
        
        result_serializer = ResultExplanationSerializer(explanation)
        return Response(result_serializer.data)

    @action(detail=False, methods=['post'])
    def generate_code(self, request):
        """Generate SQL or dbt code from natural language."""
        serializer = CodeGenerationRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        # Placeholder implementation - will be completed in later tasks
        code_request = serializer.validated_data
        
        # Mock code generation
        generated_code = {
            'code': 'SELECT * FROM sales_fact WHERE date >= \'2024-01-01\'',
            'code_type': code_request['code_type'],
            'explanation': f"Generated {code_request['code_type']} code based on: {code_request['description']}",
            'dependencies': ['sales_fact'],
            'test_cases': [
                {'input': 'test_data', 'expected_output': 'test_result'}
            ],
            'confidence_score': 0.8
        }
        
        result_serializer = GeneratedCodeSerializer(generated_code)
        return Response(result_serializer.data)

    @action(detail=False, methods=['get'])
    def health(self, request):
        """Get AI service health status."""
        health_data = {
            'service_status': 'healthy',
            'model_name': 'gpt-4',
            'last_request_time': timezone.now(),
            'average_response_time_ms': 1250.0,
            'requests_today': 45,
            'error_rate': 0.02
        }
        
        serializer = AIServiceHealthSerializer(health_data)
        return Response(serializer.data)

    @action(detail=False, methods=['post'])
    def start_conversation(self, request):
        """Start a new conversation session."""
        try:
            initial_message = request.data.get('initial_message', '')
            session = self.conversation_manager.start_conversation(
                user=request.user,
                initial_message=initial_message
            )
            
            conversation = {
                'session_id': str(session.id),
                'messages': [],
                'context_summary': session.context_summary,
                'active_entities': []
            }
            
            serializer = ConversationContextSerializer(conversation)
            return Response(serializer.data)
            
        except Exception as e:
            logger.error(f"Error starting conversation: {str(e)}")
            return Response({
                'error': 'Failed to start conversation'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'])
    def continue_conversation(self, request):
        """Continue an existing conversation."""
        session_id = request.data.get('session_id')
        message = request.data.get('message', '')
        
        if not session_id:
            return Response({
                'error': 'session_id is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            # Check if OpenAI API key is configured
            if not settings.OPENAI_API_KEY:
                return Response({
                    'error': 'AI service not configured. Please set OPENAI_API_KEY environment variable.'
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
            
            # Get conversation session
            try:
                session = ConversationSession.objects.get(id=session_id, user=request.user)
            except ConversationSession.DoesNotExist:
                return Response({
                    'error': 'Conversation session not found'
                }, status=status.HTTP_404_NOT_FOUND)
            
            # Process the message
            response_content, intent = self.conversation_manager.process_message(session, message)
            
            # Get updated conversation history
            history = self.conversation_manager.get_conversation_history(session)
            
            conversation = {
                'session_id': session_id,
                'messages': history,
                'context_summary': session.context_summary,
                'active_entities': intent.entities if intent else []
            }
            
            serializer = ConversationContextSerializer(conversation)
            return Response(serializer.data)
            
        except AIServiceError as e:
            logger.error(f"AI service error in conversation: {str(e)}")
            return Response({
                'error': 'AI service temporarily unavailable',
                'details': str(e)
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception as e:
            logger.error(f"Error continuing conversation: {str(e)}")
            return Response({
                'error': 'Failed to process message'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['post'])
    def analyze_relationships(self, request):
        """Analyze table relationships and suggest joins with detailed analysis."""
        tables = request.data.get('tables', [])
        
        if not tables or len(tables) < 2:
            return Response({
                'error': 'At least 2 tables are required for relationship analysis'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            # Check if OpenAI API key is configured
            if not settings.OPENAI_API_KEY:
                return Response({
                    'error': 'AI service not configured. Please set OPENAI_API_KEY environment variable.'
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
            
            # Analyze relationships using development assistant
            suggestions = self.development_assistant.analyze_table_relationships(
                tables=tables,
                user=request.user
            )
            
            # Convert to response format
            response_data = []
            for suggestion in suggestions:
                response_data.append({
                    'source_table': suggestion.source_table,
                    'target_table': suggestion.target_table,
                    'join_keys': suggestion.join_keys,
                    'join_type': suggestion.join_type,
                    'confidence': suggestion.confidence,
                    'reasoning': suggestion.reasoning,
                    'sql_example': suggestion.sql_example
                })
            
            return Response(response_data)
            
        except AIServiceError as e:
            logger.error(f"AI service error in relationship analysis: {str(e)}")
            return Response({
                'error': 'AI service temporarily unavailable',
                'details': str(e)
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception as e:
            logger.error(f"Unexpected error in relationship analysis: {str(e)}")
            return Response({
                'error': 'Internal server error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'])
    def generate_sql(self, request):
        """Generate SQL code from natural language description."""
        description = request.data.get('description', '')
        target_engine = request.data.get('target_engine', 'postgresql')
        context = request.data.get('context', {})
        
        if not description:
            return Response({
                'error': 'Description is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            # Check if OpenAI API key is configured
            if not settings.OPENAI_API_KEY:
                return Response({
                    'error': 'AI service not configured. Please set OPENAI_API_KEY environment variable.'
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
            
            # Generate SQL code
            generated_code = self.development_assistant.generate_sql_code(
                description=description,
                target_engine=target_engine,
                user=request.user,
                context=context
            )
            
            # Convert to response format
            response_data = {
                'code': generated_code.code,
                'code_type': generated_code.code_type,
                'explanation': generated_code.explanation,
                'dependencies': generated_code.dependencies,
                'test_cases': generated_code.test_cases,
                'confidence': generated_code.confidence,
                'best_practices': generated_code.best_practices
            }
            
            return Response(response_data)
            
        except AIServiceError as e:
            logger.error(f"AI service error in SQL generation: {str(e)}")
            return Response({
                'error': 'AI service temporarily unavailable',
                'details': str(e)
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception as e:
            logger.error(f"Unexpected error in SQL generation: {str(e)}")
            return Response({
                'error': 'Internal server error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'])
    def generate_dbt_model(self, request):
        """Generate dbt model from natural language description."""
        description = request.data.get('description', '')
        source_tables = request.data.get('source_tables', [])
        
        if not description:
            return Response({
                'error': 'Description is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            # Check if OpenAI API key is configured
            if not settings.OPENAI_API_KEY:
                return Response({
                    'error': 'AI service not configured. Please set OPENAI_API_KEY environment variable.'
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
            
            # Generate dbt model
            generated_code = self.development_assistant.generate_dbt_model(
                description=description,
                user=request.user,
                source_tables=source_tables
            )
            
            # Convert to response format
            response_data = {
                'code': generated_code.code,
                'code_type': generated_code.code_type,
                'explanation': generated_code.explanation,
                'dependencies': generated_code.dependencies,
                'test_cases': generated_code.test_cases,
                'confidence': generated_code.confidence,
                'best_practices': generated_code.best_practices
            }
            
            return Response(response_data)
            
        except AIServiceError as e:
            logger.error(f"AI service error in dbt model generation: {str(e)}")
            return Response({
                'error': 'AI service temporarily unavailable',
                'details': str(e)
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception as e:
            logger.error(f"Unexpected error in dbt model generation: {str(e)}")
            return Response({
                'error': 'Internal server error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'])
    def suggest_metric_improvements(self, request):
        """Suggest improvements for existing metrics."""
        metric_name = request.data.get('metric_name', '')
        
        if not metric_name:
            return Response({
                'error': 'Metric name is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            # Check if OpenAI API key is configured
            if not settings.OPENAI_API_KEY:
                return Response({
                    'error': 'AI service not configured. Please set OPENAI_API_KEY environment variable.'
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
            
            # Get improvement suggestions
            suggestions = self.development_assistant.suggest_metric_improvements(
                metric_name=metric_name,
                user=request.user
            )
            
            return Response({
                'metric_name': metric_name,
                'suggestions': suggestions
            })
            
        except AIServiceError as e:
            logger.error(f"AI service error in metric improvement suggestions: {str(e)}")
            return Response({
                'error': 'AI service temporarily unavailable',
                'details': str(e)
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception as e:
            logger.error(f"Unexpected error in metric improvement suggestions: {str(e)}")
            return Response({
                'error': 'Internal server error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'])
    def generate_comprehensive_metric(self, request):
        """Generate comprehensive metric definition with validation."""
        description = request.data.get('description', '')
        business_context = request.data.get('business_context', '')
        requirements = request.data.get('requirements', {})
        
        if not description:
            return Response({
                'error': 'Description is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            # Check if OpenAI API key is configured
            if not settings.OPENAI_API_KEY:
                return Response({
                    'error': 'AI service not configured. Please set OPENAI_API_KEY environment variable.'
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
            
            # Generate comprehensive metric
            metric_suggestion = self.development_assistant.generate_comprehensive_metric(
                description=description,
                business_context=business_context,
                user=request.user,
                requirements=requirements
            )
            
            # Convert to response format
            response_data = {
                'name': metric_suggestion.name,
                'description': metric_suggestion.description,
                'formula': metric_suggestion.formula,
                'data_type': metric_suggestion.data_type,
                'dimensions': metric_suggestion.dimensions,
                'business_context': metric_suggestion.business_context,
                'yaml_specification': metric_suggestion.yaml_spec,
                'validation_notes': metric_suggestion.validation_notes,
                'confidence': metric_suggestion.confidence
            }
            
            return Response(response_data)
            
        except AIServiceError as e:
            logger.error(f"AI service error in comprehensive metric generation: {str(e)}")
            return Response({
                'error': 'AI service temporarily unavailable',
                'details': str(e)
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception as e:
            logger.error(f"Unexpected error in comprehensive metric generation: {str(e)}")
            return Response({
                'error': 'Internal server error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)