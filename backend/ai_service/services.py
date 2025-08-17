"""
AI service layer implementation for natural language processing and development assistance.
"""

import json
import re
import time
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from datetime import datetime

import openai
from django.conf import settings
from django.core.cache import cache
from django.db import transaction

from catalog.models import (
    MetricDefinition, DimensionDefinition, SourceTable, 
    Relationship, CatalogVersion
)
from .models import (
    ConversationSession, ConversationMessage, AIModelUsage,
    EntityRecognitionResult, JoinSuggestionHistory, MetricGenerationHistory
)


@dataclass
class QueryIntent:
    """Represents the interpreted intent of a natural language query."""
    query_type: str  # 'metric_query', 'exploration', 'definition_request'
    confidence: float
    entities: List[Dict[str, Any]]
    metrics: List[str]
    dimensions: List[str]
    filters: List[Dict[str, Any]]
    time_range: Optional[Dict[str, Any]]
    sql_preview: str
    clarification_needed: bool
    clarification_questions: List[str]


@dataclass
class CatalogContext:
    """Context information about the semantic catalog for AI processing."""
    metrics: List[Dict[str, Any]]
    dimensions: List[Dict[str, Any]]
    tables: List[Dict[str, Any]]
    relationships: List[Dict[str, Any]]
    common_patterns: List[str]


class AIServiceError(Exception):
    """Base exception for AI service errors."""
    pass


class AIService:
    """Main AI service for natural language processing and development assistance."""
    
    def __init__(self):
        self.client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)
        self.model_name = getattr(settings, 'OPENAI_MODEL', 'gpt-4')
        self.max_tokens = getattr(settings, 'OPENAI_MAX_TOKENS', 2000)
        self.temperature = getattr(settings, 'OPENAI_TEMPERATURE', 0.1)
    
    def get_catalog_context(self) -> CatalogContext:
        """Get current semantic catalog context for AI processing."""
        cache_key = "ai_catalog_context"
        context = cache.get(cache_key)
        
        if context is None:
            # Build catalog context
            metrics = []
            for metric in MetricDefinition.objects.all():
                metrics.append({
                    'name': metric.name,
                    'description': metric.description,
                    'formula': metric.formula,
                    'data_type': metric.data_type,
                    'dimensions': metric.dimensions,
                    'tags': metric.tags,
                    'business_context': metric.business_context
                })
            
            dimensions = []
            for dim in DimensionDefinition.objects.all():
                dimensions.append({
                    'name': dim.name,
                    'description': dim.description,
                    'data_type': dim.data_type,
                    'source_table': str(dim.source_table),
                    'source_column': dim.source_column,
                    'tags': dim.tags
                })
            
            tables = []
            for table in SourceTable.objects.all():
                tables.append({
                    'name': str(table),
                    'description': table.description,
                    'columns': table.get_column_names(),
                    'full_spec': table.columns_spec
                })
            
            relationships = []
            for rel in Relationship.objects.all():
                relationships.append({
                    'type': rel.type,
                    'source_table': str(rel.source_table),
                    'target_table': str(rel.target_table),
                    'join_keys': rel.join_keys,
                    'description': rel.description
                })
            
            # Common query patterns (could be learned over time)
            common_patterns = [
                "show me total revenue",
                "what is the user count",
                "revenue by date",
                "top customers by orders"
            ]
            
            context = CatalogContext(
                metrics=metrics,
                dimensions=dimensions,
                tables=tables,
                relationships=relationships,
                common_patterns=common_patterns
            )
            
            # Cache for 5 minutes
            cache.set(cache_key, context, 300)
        
        return context
    
    def interpret_natural_language(self, query: str, user, conversation_history: List[Dict] = None) -> QueryIntent:
        """Interpret natural language query using AI with semantic catalog context."""
        start_time = time.time()
        
        try:
            catalog_context = self.get_catalog_context()
            
            # Build context-aware prompt
            prompt = self._build_interpretation_prompt(query, catalog_context, conversation_history)
            
            # Call OpenAI API
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": prompt["system"]},
                    {"role": "user", "content": prompt["user"]}
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            
            processing_time = int((time.time() - start_time) * 1000)
            
            # Parse AI response
            ai_response = response.choices[0].message.content
            intent = self._parse_interpretation_response(ai_response)
            
            # Log usage
            self._log_ai_usage(
                user=user,
                operation_type='query_interpretation',
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
                processing_time_ms=processing_time,
                confidence_score=intent.confidence
            )
            
            return intent
            
        except Exception as e:
            raise AIServiceError(f"Failed to interpret query: {str(e)}")
    
    def suggest_joins(self, tables: List[str], user) -> List[Dict[str, Any]]:
        """Suggest join relationships between tables using AI analysis."""
        start_time = time.time()
        
        try:
            catalog_context = self.get_catalog_context()
            
            # Get table schemas
            table_schemas = {}
            for table_name in tables:
                try:
                    table = SourceTable.objects.get(name__icontains=table_name.split('.')[-1])
                    table_schemas[table_name] = table.columns_spec
                except SourceTable.DoesNotExist:
                    continue
            
            # Build prompt for join suggestions
            prompt = self._build_join_suggestion_prompt(tables, table_schemas, catalog_context)
            
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": prompt["system"]},
                    {"role": "user", "content": prompt["user"]}
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            
            processing_time = int((time.time() - start_time) * 1000)
            
            # Parse suggestions
            ai_response = response.choices[0].message.content
            suggestions = self._parse_join_suggestions(ai_response, tables)
            
            # Store suggestions for learning
            for suggestion in suggestions:
                JoinSuggestionHistory.objects.create(
                    user=user,
                    source_table=suggestion['source_table'],
                    target_table=suggestion['target_table'],
                    suggested_join_keys=suggestion['suggested_joins'],
                    join_type=suggestion.get('join_type', 'inner'),
                    confidence_score=suggestion['confidence_score'],
                    reasoning=suggestion['reasoning']
                )
            
            # Log usage
            self._log_ai_usage(
                user=user,
                operation_type='join_suggestion',
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
                processing_time_ms=processing_time
            )
            
            return suggestions
            
        except Exception as e:
            raise AIServiceError(f"Failed to suggest joins: {str(e)}")
    
    def generate_metric_definition(self, description: str, business_context: str, user) -> Dict[str, Any]:
        """Generate metric definition from natural language description."""
        start_time = time.time()
        
        try:
            catalog_context = self.get_catalog_context()
            
            # Build prompt for metric generation
            prompt = self._build_metric_generation_prompt(description, business_context, catalog_context)
            
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": prompt["system"]},
                    {"role": "user", "content": prompt["user"]}
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            
            processing_time = int((time.time() - start_time) * 1000)
            
            # Parse generated metric
            ai_response = response.choices[0].message.content
            metric_def = self._parse_metric_generation(ai_response)
            
            # Store generation history
            MetricGenerationHistory.objects.create(
                user=user,
                user_description=description,
                business_context=business_context,
                generated_name=metric_def['name'],
                generated_description=metric_def['description'],
                generated_formula=metric_def['formula'],
                generated_data_type=metric_def['data_type'],
                suggested_dimensions=metric_def['suggested_dimensions'],
                confidence_score=metric_def['confidence_score'],
                model_used=self.model_name
            )
            
            # Log usage
            self._log_ai_usage(
                user=user,
                operation_type='metric_generation',
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
                processing_time_ms=processing_time,
                confidence_score=metric_def['confidence_score']
            )
            
            return metric_def
            
        except Exception as e:
            raise AIServiceError(f"Failed to generate metric: {str(e)}")
    
    def _build_interpretation_prompt(self, query: str, context: CatalogContext, history: List[Dict] = None) -> Dict[str, str]:
        """Build context-aware prompt for query interpretation."""
        
        # Build catalog context string
        metrics_context = "\n".join([
            f"- {m['name']}: {m['description']} (formula: {m['formula']}, dimensions: {', '.join(m['dimensions'])})"
            for m in context.metrics[:20]  # Limit to avoid token limits
        ])
        
        dimensions_context = "\n".join([
            f"- {d['name']}: {d['description']} (type: {d['data_type']}, source: {d['source_table']}.{d['source_column']})"
            for d in context.dimensions[:20]
        ])
        
        tables_context = "\n".join([
            f"- {t['name']}: {t['description']} (columns: {', '.join(t['columns'][:10])})"
            for t in context.tables[:10]
        ])
        
        conversation_context = ""
        if history:
            recent_messages = history[-3:]  # Last 3 messages for context
            conversation_context = "\n".join([
                f"{msg.get('role', 'user')}: {msg.get('content', '')}"
                for msg in recent_messages
            ])
        
        system_prompt = f"""You are an AI assistant that interprets natural language queries for a semantic data platform.

Available Metrics:
{metrics_context}

Available Dimensions:
{dimensions_context}

Available Tables:
{tables_context}

Your task is to interpret the user's query and return a JSON response with the following structure:
{{
    "query_type": "metric_query|exploration|definition_request",
    "confidence": 0.0-1.0,
    "entities": [
        {{
            "entity_type": "metric|dimension|table|filter|aggregation|time_period",
            "entity_name": "name",
            "confidence_score": 0.0-1.0,
            "start_position": 0,
            "end_position": 10,
            "resolved_reference": "catalog_reference"
        }}
    ],
    "metrics": ["list_of_metric_names"],
    "dimensions": ["list_of_dimension_names"],
    "filters": [
        {{
            "column": "column_name",
            "operator": "=|>|<|>=|<=|!=|LIKE|IN",
            "value": "filter_value"
        }}
    ],
    "time_range": {{"start": "date", "end": "date", "period": "day|week|month|year"}},
    "sql_preview": "SELECT statement preview",
    "clarification_needed": true|false,
    "clarification_questions": ["list of questions if clarification needed"]
}}

Focus on:
1. Identifying metrics and dimensions mentioned in the query
2. Understanding the intent (show data, define new metric, explore relationships)
3. Extracting filters and time ranges
4. Generating appropriate SQL preview
5. Asking for clarification when the query is ambiguous

Conversation Context:
{conversation_context}
"""
        
        user_prompt = f"Interpret this query: {query}"
        
        return {"system": system_prompt, "user": user_prompt}   
 
    def _build_join_suggestion_prompt(self, tables: List[str], table_schemas: Dict, context: CatalogContext) -> Dict[str, str]:
        """Build prompt for join relationship suggestions."""
        
        # Build table schema context
        schema_context = ""
        for table_name, schema in table_schemas.items():
            columns = schema.get('columns', [])
            column_info = ", ".join([
                f"{col['name']} ({col['data_type']})"
                for col in columns[:15]  # Limit columns to avoid token limits
            ])
            schema_context += f"Table {table_name}:\n  Columns: {column_info}\n\n"
        
        # Build existing relationships context
        relationships_context = "\n".join([
            f"- {r['source_table']} -> {r['target_table']} ({r['type']}) on " + 
            ', '.join([f"{jk['source_column']}={jk['target_column']}" for jk in r['join_keys']])
            for r in context.relationships[:10]
        ])
        
        system_prompt = f"""You are an AI assistant that suggests join relationships between database tables.

Table Schemas:
{schema_context}

Existing Relationships:
{relationships_context}

Analyze the table schemas and suggest appropriate join relationships. Consider:
1. Column name similarities (id, user_id, customer_id, etc.)
2. Data type compatibility
3. Foreign key patterns
4. Business logic relationships

Return a JSON array with this structure:
[
    {{
        "source_table": "table_name",
        "target_table": "table_name", 
        "suggested_joins": [
            {{
                "source_column": "column_name",
                "target_column": "column_name",
                "join_type": "inner|left|right|full",
                "confidence": 0.0-1.0
            }}
        ],
        "confidence_score": 0.0-1.0,
        "reasoning": "explanation of why this join makes sense"
    }}
]

Focus on:
1. Primary key to foreign key relationships
2. Column name patterns that suggest relationships
3. Data type compatibility
4. Avoiding many-to-many joins unless clearly indicated
5. Providing clear reasoning for each suggestion
"""
        
        user_prompt = f"Suggest join relationships between these tables: {', '.join(tables)}"
        
        return {"system": system_prompt, "user": user_prompt}
    
    def _build_metric_generation_prompt(self, description: str, business_context: str, context: CatalogContext) -> Dict[str, str]:
        """Build prompt for metric definition generation."""
        
        # Build existing metrics context for reference
        metrics_context = "\n".join([
            f"- {m['name']}: {m['description']} = {m['formula']}"
            for m in context.metrics[:15]
        ])
        
        # Build available tables and columns
        tables_context = "\n".join([
            f"- {t['name']}: {', '.join(t['columns'][:10])}"
            for t in context.tables[:10]
        ])
        
        system_prompt = f"""You are an AI assistant that generates metric definitions for a semantic data platform.

Existing Metrics (for reference):
{metrics_context}

Available Tables and Columns:
{tables_context}

Generate a metric definition based on the user's description. Return JSON with this structure:
{{
    "name": "metric_name_in_snake_case",
    "description": "Clear description of what this metric measures",
    "formula": "SQL formula using available tables and columns",
    "data_type": "string|integer|float|boolean|date|datetime|timestamp",
    "suggested_dimensions": ["list_of_relevant_dimension_names"],
    "business_context": "explanation of business value and use cases",
    "confidence_score": 0.0-1.0,
    "yaml_specification": "YAML format specification"
}}

Guidelines:
1. Use clear, descriptive names in snake_case
2. Write SQL formulas that reference actual table columns
3. Choose appropriate data types based on the calculation
4. Suggest relevant dimensions for slicing the metric
5. Provide business context explaining the metric's value
6. Include proper YAML specification format
7. Ensure formulas are syntactically correct SQL
8. Consider aggregation functions (SUM, COUNT, AVG, etc.)
"""
        
        user_prompt = f"""Generate a metric definition for:
Description: {description}
Business Context: {business_context}"""
        
        return {"system": system_prompt, "user": user_prompt}
    
    def _parse_interpretation_response(self, ai_response: str) -> QueryIntent:
        """Parse AI response for query interpretation."""
        try:
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
            if not json_match:
                raise ValueError("No JSON found in AI response")
            
            data = json.loads(json_match.group())
            
            return QueryIntent(
                query_type=data.get('query_type', 'exploration'),
                confidence=data.get('confidence', 0.5),
                entities=data.get('entities', []),
                metrics=data.get('metrics', []),
                dimensions=data.get('dimensions', []),
                filters=data.get('filters', []),
                time_range=data.get('time_range'),
                sql_preview=data.get('sql_preview', ''),
                clarification_needed=data.get('clarification_needed', False),
                clarification_questions=data.get('clarification_questions', [])
            )
        except (json.JSONDecodeError, ValueError) as e:
            # Fallback for unparseable responses
            return QueryIntent(
                query_type='exploration',
                confidence=0.3,
                entities=[],
                metrics=[],
                dimensions=[],
                filters=[],
                time_range=None,
                sql_preview='',
                clarification_needed=True,
                clarification_questions=['Could you please rephrase your question?']
            )
    
    def _parse_join_suggestions(self, ai_response: str, tables: List[str]) -> List[Dict[str, Any]]:
        """Parse AI response for join suggestions."""
        try:
            # Extract JSON from response
            json_match = re.search(r'\[.*\]', ai_response, re.DOTALL)
            if not json_match:
                return []
            
            suggestions = json.loads(json_match.group())
            
            # Validate and clean suggestions
            valid_suggestions = []
            for suggestion in suggestions:
                if (isinstance(suggestion, dict) and 
                    'source_table' in suggestion and 
                    'target_table' in suggestion and
                    'suggested_joins' in suggestion):
                    valid_suggestions.append(suggestion)
            
            return valid_suggestions
            
        except (json.JSONDecodeError, ValueError):
            return []
    
    def _parse_metric_generation(self, ai_response: str) -> Dict[str, Any]:
        """Parse AI response for metric generation."""
        try:
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
            if not json_match:
                raise ValueError("No JSON found in AI response")
            
            data = json.loads(json_match.group())
            
            # Validate required fields
            required_fields = ['name', 'description', 'formula', 'data_type']
            for field in required_fields:
                if field not in data:
                    raise ValueError(f"Missing required field: {field}")
            
            return {
                'name': data['name'],
                'description': data['description'],
                'formula': data['formula'],
                'data_type': data['data_type'],
                'suggested_dimensions': data.get('suggested_dimensions', []),
                'business_context': data.get('business_context', ''),
                'confidence_score': data.get('confidence_score', 0.7),
                'yaml_specification': data.get('yaml_specification', '')
            }
            
        except (json.JSONDecodeError, ValueError) as e:
            # Return a basic fallback metric
            return {
                'name': 'generated_metric',
                'description': 'AI-generated metric (parsing failed)',
                'formula': 'COUNT(*)',
                'data_type': 'integer',
                'suggested_dimensions': [],
                'business_context': '',
                'confidence_score': 0.3,
                'yaml_specification': ''
            }
    
    def _log_ai_usage(self, user, operation_type: str, input_tokens: int, 
                     output_tokens: int, processing_time_ms: int, 
                     confidence_score: float = None):
        """Log AI model usage for monitoring and billing."""
        try:
            # Estimate cost (rough approximation for GPT-4)
            input_cost_per_token = 0.00003  # $0.03 per 1K tokens
            output_cost_per_token = 0.00006  # $0.06 per 1K tokens
            estimated_cost = (input_tokens * input_cost_per_token + 
                            output_tokens * output_cost_per_token)
            
            AIModelUsage.objects.create(
                user=user,
                model_name=self.model_name,
                operation_type=operation_type,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                processing_time_ms=processing_time_ms,
                estimated_cost=estimated_cost,
                confidence_score=confidence_score
            )
        except Exception:
            # Don't fail the main operation if logging fails
            pass


class ConversationManager:
    """Manages conversation sessions and context for natural language interactions."""
    
    def __init__(self, ai_service: AIService):
        self.ai_service = ai_service
    
    def start_conversation(self, user, initial_message: str = None) -> ConversationSession:
        """Start a new conversation session."""
        session = ConversationSession.objects.create(
            user=user,
            session_name=f"Conversation {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        )
        
        if initial_message:
            self.add_message(session, 'user', initial_message)
        
        return session
    
    def add_message(self, session: ConversationSession, role: str, content: str, 
                   interpretation_result: QueryIntent = None) -> ConversationMessage:
        """Add a message to the conversation."""
        message = ConversationMessage.objects.create(
            session=session,
            role=role,
            content=content
        )
        
        if interpretation_result:
            message.interpretation_confidence = interpretation_result.confidence
            message.recognized_entities = interpretation_result.entities
            message.generated_sql = interpretation_result.sql_preview
            message.save()
            
            # Store entity recognition results
            for entity in interpretation_result.entities:
                EntityRecognitionResult.objects.create(
                    message=message,
                    entity_text=entity.get('entity_name', ''),
                    entity_type=entity.get('entity_type', 'unknown'),
                    start_position=entity.get('start_position', 0),
                    end_position=entity.get('end_position', 0),
                    confidence_score=entity.get('confidence_score', 0.5),
                    resolved_reference=entity.get('resolved_reference', ''),
                    catalog_match=bool(entity.get('resolved_reference'))
                )
        
        # Update session timestamp
        session.last_interaction = datetime.now()
        session.save()
        
        return message
    
    def get_conversation_history(self, session: ConversationSession, limit: int = 10) -> List[Dict]:
        """Get conversation history for context."""
        messages = session.messages.order_by('-created_at')[:limit]
        return [
            {
                'role': msg.role,
                'content': msg.content,
                'timestamp': msg.created_at.isoformat(),
                'entities': msg.recognized_entities
            }
            for msg in reversed(messages)
        ]
    
    def process_message(self, session: ConversationSession, message: str) -> Tuple[str, QueryIntent]:
        """Process a user message and generate AI response."""
        # Add user message
        user_message = self.add_message(session, 'user', message)
        
        # Get conversation history for context
        history = self.get_conversation_history(session)
        
        # Interpret the message
        intent = self.ai_service.interpret_natural_language(
            query=message,
            user=session.user,
            conversation_history=history
        )
        
        # Generate response based on intent
        if intent.clarification_needed:
            response_content = "I need some clarification:\n" + "\n".join(intent.clarification_questions)
        else:
            response_content = self._generate_response_from_intent(intent)
        
        # Add assistant response
        assistant_message = self.add_message(
            session, 'assistant', response_content, intent
        )
        
        return response_content, intent
    
    def _generate_response_from_intent(self, intent: QueryIntent) -> str:
        """Generate a response message based on the interpreted intent."""
        if intent.query_type == 'metric_query':
            response = f"I understand you want to see data for: {', '.join(intent.metrics)}"
            if intent.dimensions:
                response += f" broken down by: {', '.join(intent.dimensions)}"
            if intent.sql_preview:
                response += f"\n\nHere's the SQL I would generate:\n```sql\n{intent.sql_preview}\n```"
        elif intent.query_type == 'exploration':
            response = "I can help you explore the data. "
            if intent.entities:
                entities = [e.get('entity_name', '') for e in intent.entities]
                response += f"I found these relevant items: {', '.join(entities)}"
        else:
            response = "I'm here to help with your data questions."
        
        return response


class EntityRecognizer:
    """Recognizes and resolves entities in natural language queries."""
    
    def __init__(self, catalog_context: CatalogContext):
        self.catalog_context = catalog_context
        self._build_entity_patterns()
    
    def _build_entity_patterns(self):
        """Build regex patterns for entity recognition."""
        self.metric_patterns = {}
        self.dimension_patterns = {}
        
        # Build patterns for metrics
        for metric in self.catalog_context.metrics:
            name = metric['name']
            # Create variations: snake_case, space separated, etc.
            variations = [
                name,
                name.replace('_', ' '),
                name.replace('_', ''),
            ]
            for variation in variations:
                self.metric_patterns[variation.lower()] = name
        
        # Build patterns for dimensions
        for dimension in self.catalog_context.dimensions:
            name = dimension['name']
            variations = [
                name,
                name.replace('_', ' '),
                name.replace('_', ''),
            ]
            for variation in variations:
                self.dimension_patterns[variation.lower()] = name
    
    def recognize_entities(self, text: str) -> List[Dict[str, Any]]:
        """Recognize entities in the given text."""
        entities = []
        text_lower = text.lower()
        
        # Find metric entities
        for pattern, metric_name in self.metric_patterns.items():
            if pattern in text_lower:
                start_pos = text_lower.find(pattern)
                end_pos = start_pos + len(pattern)
                entities.append({
                    'entity_type': 'metric',
                    'entity_name': metric_name,
                    'confidence_score': 0.9,
                    'start_position': start_pos,
                    'end_position': end_pos,
                    'resolved_reference': f'metrics.{metric_name}'
                })
        
        # Find dimension entities
        for pattern, dimension_name in self.dimension_patterns.items():
            if pattern in text_lower:
                start_pos = text_lower.find(pattern)
                end_pos = start_pos + len(pattern)
                entities.append({
                    'entity_type': 'dimension',
                    'entity_name': dimension_name,
                    'confidence_score': 0.9,
                    'start_position': start_pos,
                    'end_position': end_pos,
                    'resolved_reference': f'dimensions.{dimension_name}'
                })
        
        # Sort by position and remove overlaps
        entities.sort(key=lambda x: x['start_position'])
        return self._remove_overlapping_entities(entities)
    
    def _remove_overlapping_entities(self, entities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Remove overlapping entity matches, keeping the highest confidence ones."""
        if not entities:
            return entities
        
        non_overlapping = [entities[0]]
        
        for entity in entities[1:]:
            last_entity = non_overlapping[-1]
            
            # Check for overlap
            if entity['start_position'] < last_entity['end_position']:
                # Keep the one with higher confidence
                if entity['confidence_score'] > last_entity['confidence_score']:
                    non_overlapping[-1] = entity
            else:
                non_overlapping.append(entity)
        
        return non_overlapping