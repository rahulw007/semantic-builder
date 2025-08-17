"""
AI-powered development assistance for semantic data platform.
Provides code generation, join suggestions, and metric definition assistance.
"""

import json
import re
import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

import openai
from django.conf import settings
from django.core.cache import cache

from catalog.models import MetricDefinition, DimensionDefinition, SourceTable, Relationship
from .services import AIService, CatalogContext, AIServiceError


@dataclass
class JoinSuggestion:
    """Represents an AI-suggested join relationship."""
    source_table: str
    target_table: str
    join_keys: List[Dict[str, str]]
    join_type: str
    confidence: float
    reasoning: str
    sql_example: str


@dataclass
class GeneratedCode:
    """Represents AI-generated code with metadata."""
    code: str
    code_type: str  # 'sql', 'dbt_model', 'python_transformation'
    explanation: str
    dependencies: List[str]
    test_cases: List[Dict[str, Any]]
    confidence: float
    best_practices: List[str]


@dataclass
class MetricSuggestion:
    """Represents an AI-suggested metric definition."""
    name: str
    description: str
    formula: str
    data_type: str
    dimensions: List[str]
    business_context: str
    yaml_spec: str
    validation_notes: List[str]
    confidence: float


class DevelopmentAssistant:
    """AI-powered development assistance for semantic data platform."""
    
    def __init__(self, ai_service: AIService = None):
        self.ai_service = ai_service or AIService()
        self.client = self.ai_service.client
        self.model_name = self.ai_service.model_name
    
    def analyze_table_relationships(self, tables: List[str], user) -> List[JoinSuggestion]:
        """
        Analyze table schemas and suggest join relationships using AI.
        Enhanced version with detailed analysis and SQL examples.
        """
        start_time = time.time()
        
        try:
            # Get table schemas and existing relationships
            table_schemas = self._get_table_schemas(tables)
            existing_relationships = self._get_existing_relationships(tables)
            
            # Build comprehensive analysis prompt
            prompt = self._build_relationship_analysis_prompt(
                table_schemas, existing_relationships
            )
            
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": prompt["system"]},
                    {"role": "user", "content": prompt["user"]}
                ],
                temperature=0.1,
                max_tokens=3000
            )
            
            processing_time = int((time.time() - start_time) * 1000)
            
            # Parse AI response into structured suggestions
            suggestions = self._parse_join_analysis(response.choices[0].message.content)
            
            # Log usage
            self.ai_service._log_ai_usage(
                user=user,
                operation_type='join_suggestion',
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
                processing_time_ms=processing_time
            )
            
            return suggestions
            
        except Exception as e:
            raise AIServiceError(f"Failed to analyze table relationships: {str(e)}")
    
    def generate_sql_code(self, description: str, target_engine: str, user, 
                         context: Dict[str, Any] = None) -> GeneratedCode:
        """Generate SQL code from natural language description."""
        start_time = time.time()
        
        try:
            catalog_context = self.ai_service.get_catalog_context()
            
            # Build SQL generation prompt
            prompt = self._build_sql_generation_prompt(
                description, target_engine, catalog_context, context
            )
            
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": prompt["system"]},
                    {"role": "user", "content": prompt["user"]}
                ],
                temperature=0.1,
                max_tokens=2500
            )
            
            processing_time = int((time.time() - start_time) * 1000)
            
            # Parse generated code
            generated_code = self._parse_generated_code(
                response.choices[0].message.content, 'sql'
            )
            
            # Log usage
            self.ai_service._log_ai_usage(
                user=user,
                operation_type='code_generation',
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
                processing_time_ms=processing_time,
                confidence_score=generated_code.confidence
            )
            
            return generated_code
            
        except Exception as e:
            raise AIServiceError(f"Failed to generate SQL code: {str(e)}")
    
    def generate_dbt_model(self, description: str, user, 
                          source_tables: List[str] = None) -> GeneratedCode:
        """Generate dbt model from natural language description."""
        start_time = time.time()
        
        try:
            catalog_context = self.ai_service.get_catalog_context()
            
            # Build dbt model generation prompt
            prompt = self._build_dbt_generation_prompt(
                description, catalog_context, source_tables
            )
            
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": prompt["system"]},
                    {"role": "user", "content": prompt["user"]}
                ],
                temperature=0.1,
                max_tokens=3000
            )
            
            processing_time = int((time.time() - start_time) * 1000)
            
            # Parse generated dbt model
            generated_code = self._parse_generated_code(
                response.choices[0].message.content, 'dbt_model'
            )
            
            # Log usage
            self.ai_service._log_ai_usage(
                user=user,
                operation_type='code_generation',
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
                processing_time_ms=processing_time,
                confidence_score=generated_code.confidence
            )
            
            return generated_code
            
        except Exception as e:
            raise AIServiceError(f"Failed to generate dbt model: {str(e)}")
    
    def suggest_metric_improvements(self, metric_name: str, user) -> List[str]:
        """Suggest improvements for existing metrics."""
        try:
            # Get existing metric
            try:
                metric = MetricDefinition.objects.get(name=metric_name)
            except MetricDefinition.DoesNotExist:
                raise AIServiceError(f"Metric '{metric_name}' not found")
            
            catalog_context = self.ai_service.get_catalog_context()
            
            # Build improvement suggestion prompt
            prompt = self._build_improvement_prompt(metric, catalog_context)
            
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": prompt["system"]},
                    {"role": "user", "content": prompt["user"]}
                ],
                temperature=0.2,
                max_tokens=1500
            )
            
            # Parse suggestions
            suggestions = self._parse_improvement_suggestions(
                response.choices[0].message.content
            )
            
            return suggestions
            
        except Exception as e:
            raise AIServiceError(f"Failed to suggest metric improvements: {str(e)}")
    
    def generate_comprehensive_metric(self, description: str, business_context: str, 
                                    user, requirements: Dict[str, Any] = None) -> MetricSuggestion:
        """Generate comprehensive metric definition with validation."""
        start_time = time.time()
        
        try:
            catalog_context = self.ai_service.get_catalog_context()
            
            # Build comprehensive metric generation prompt
            prompt = self._build_comprehensive_metric_prompt(
                description, business_context, catalog_context, requirements
            )
            
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": prompt["system"]},
                    {"role": "user", "content": prompt["user"]}
                ],
                temperature=0.1,
                max_tokens=2500
            )
            
            processing_time = int((time.time() - start_time) * 1000)
            
            # Parse comprehensive metric suggestion
            metric_suggestion = self._parse_comprehensive_metric(
                response.choices[0].message.content
            )
            
            # Log usage
            self.ai_service._log_ai_usage(
                user=user,
                operation_type='metric_generation',
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
                processing_time_ms=processing_time,
                confidence_score=metric_suggestion.confidence
            )
            
            return metric_suggestion
            
        except Exception as e:
            raise AIServiceError(f"Failed to generate comprehensive metric: {str(e)}")
    
    def _get_table_schemas(self, table_names: List[str]) -> Dict[str, Dict]:
        """Get detailed schemas for specified tables."""
        schemas = {}
        
        for table_name in table_names:
            # Try to find table by name (flexible matching)
            tables = SourceTable.objects.filter(
                name__icontains=table_name.split('.')[-1]
            )
            
            if tables.exists():
                table = tables.first()
                schemas[table_name] = {
                    'full_name': str(table),
                    'description': table.description,
                    'columns': table.columns_spec.get('columns', []),
                    'column_names': table.get_column_names()
                }
        
        return schemas
    
    def _get_existing_relationships(self, table_names: List[str]) -> List[Dict]:
        """Get existing relationships between specified tables."""
        relationships = []
        
        for rel in Relationship.objects.all():
            source_name = str(rel.source_table)
            target_name = str(rel.target_table)
            
            # Check if relationship involves any of the specified tables
            if any(table in source_name or table in target_name for table in table_names):
                relationships.append({
                    'source_table': source_name,
                    'target_table': target_name,
                    'type': rel.type,
                    'join_keys': rel.join_keys,
                    'description': rel.description
                })
        
        return relationships 
   
    def _build_relationship_analysis_prompt(self, table_schemas: Dict, 
                                          existing_relationships: List[Dict]) -> Dict[str, str]:
        """Build prompt for comprehensive relationship analysis."""
        
        # Build table schema context
        schema_context = ""
        for table_name, schema in table_schemas.items():
            columns_info = []
            for col in schema['columns']:
                col_info = f"{col['name']} ({col['data_type']}"
                if not col.get('nullable', True):
                    col_info += ", NOT NULL"
                if col.get('primary_key'):
                    col_info += ", PRIMARY KEY"
                col_info += ")"
                columns_info.append(col_info)
            
            schema_context += f"\nTable: {table_name}\n"
            schema_context += f"Description: {schema['description']}\n"
            schema_context += f"Columns: {', '.join(columns_info)}\n"
        
        # Build existing relationships context
        existing_context = ""
        if existing_relationships:
            existing_context = "\nExisting Relationships:\n"
            for rel in existing_relationships:
                join_info = ", ".join([
                    f"{jk['source_column']}={jk['target_column']}" 
                    for jk in rel['join_keys']
                ])
                existing_context += f"- {rel['source_table']} -> {rel['target_table']} ({rel['type']}) on {join_info}\n"
        
        system_prompt = f"""You are an expert database architect analyzing table relationships for a semantic data platform.

Table Schemas:
{schema_context}
{existing_context}

Your task is to analyze these tables and suggest optimal join relationships. Consider:

1. **Primary Key to Foreign Key Relationships**
   - Look for id columns that match with *_id patterns
   - Consider data type compatibility
   - Analyze naming conventions

2. **Business Logic Relationships**
   - Understand the business domain from table and column names
   - Consider typical data warehouse patterns
   - Think about fact and dimension table relationships

3. **Join Performance**
   - Prefer indexed columns for joins
   - Consider cardinality implications
   - Suggest appropriate join types (INNER, LEFT, etc.)

4. **Data Quality Considerations**
   - Check for nullable foreign keys
   - Consider referential integrity
   - Identify potential data quality issues

Return a JSON array with this structure:
[
    {{
        "source_table": "table_name",
        "target_table": "table_name",
        "join_keys": [
            {{
                "source_column": "column_name",
                "target_column": "column_name",
                "data_type_match": true,
                "nullable_considerations": "notes"
            }}
        ],
        "join_type": "inner|left|right|full",
        "confidence": 0.0-1.0,
        "reasoning": "detailed explanation",
        "sql_example": "SELECT ... FROM table1 t1 JOIN table2 t2 ON ...",
        "performance_notes": "indexing and performance considerations",
        "business_logic": "business relationship explanation",
        "potential_issues": ["list of potential data quality issues"]
    }}
]

Focus on:
- High-confidence relationships first
- Clear business logic explanations
- Practical SQL examples
- Performance and data quality considerations
"""
        
        user_prompt = "Analyze the provided table schemas and suggest optimal join relationships."
        
        return {"system": system_prompt, "user": user_prompt}
    
    def _build_sql_generation_prompt(self, description: str, target_engine: str, 
                                   context: CatalogContext, additional_context: Dict = None) -> Dict[str, str]:
        """Build prompt for SQL code generation."""
        
        # Build available resources context
        metrics_context = "\n".join([
            f"- {m['name']}: {m['description']} = {m['formula']}"
            for m in context.metrics[:15]
        ])
        
        tables_context = "\n".join([
            f"- {t['name']}: {t['description']} (columns: {', '.join(t['columns'][:10])})"
            for t in context.tables[:10]
        ])
        
        # Engine-specific considerations
        engine_notes = {
            'snowflake': "Use Snowflake SQL syntax. Leverage VARIANT for JSON, use QUALIFY for window functions.",
            'duckdb': "Use DuckDB syntax. Optimize for analytical workloads, use columnar operations.",
            'bigquery': "Use BigQuery Standard SQL. Use STRUCT/ARRAY for nested data, leverage partitioning.",
            'postgresql': "Use PostgreSQL syntax. Leverage advanced features like CTEs, window functions."
        }
        
        engine_note = engine_notes.get(target_engine.lower(), "Use standard SQL syntax.")
        
        system_prompt = f"""You are an expert SQL developer creating optimized queries for a semantic data platform.

Target Engine: {target_engine}
Engine Notes: {engine_note}

Available Metrics:
{metrics_context}

Available Tables:
{tables_context}

Generate SQL code that follows these principles:

1. **Correctness**
   - Syntactically correct for the target engine
   - Proper join conditions and WHERE clauses
   - Appropriate data type handling

2. **Performance**
   - Efficient query structure
   - Proper use of indexes (suggest in comments)
   - Minimize data movement and processing

3. **Readability**
   - Clear table aliases
   - Logical formatting and indentation
   - Meaningful column names

4. **Best Practices**
   - Use CTEs for complex logic
   - Proper aggregation and grouping
   - Handle NULL values appropriately

Return a JSON response with this structure:
{{
    "code": "SQL query code",
    "explanation": "detailed explanation of the query logic",
    "dependencies": ["list of required tables/views"],
    "test_cases": [
        {{
            "description": "test case description",
            "sample_input": "sample data description",
            "expected_output": "expected result description"
        }}
    ],
    "confidence": 0.0-1.0,
    "best_practices": ["list of best practices applied"],
    "performance_notes": "performance optimization suggestions",
    "potential_improvements": ["list of potential enhancements"]
}}
"""
        
        user_prompt = f"Generate SQL code for: {description}"
        if additional_context:
            user_prompt += f"\nAdditional context: {json.dumps(additional_context, indent=2)}"
        
        return {"system": system_prompt, "user": user_prompt}
    
    def _build_dbt_generation_prompt(self, description: str, context: CatalogContext, 
                                   source_tables: List[str] = None) -> Dict[str, str]:
        """Build prompt for dbt model generation."""
        
        # Build dbt-specific context
        tables_context = "\n".join([
            f"- {t['name']}: {t['description']}"
            for t in context.tables[:10]
        ])
        
        source_context = ""
        if source_tables:
            source_context = f"\nFocus on these source tables: {', '.join(source_tables)}"
        
        system_prompt = f"""You are an expert dbt developer creating models for a semantic data platform.

Available Tables:
{tables_context}
{source_context}

Generate a dbt model that follows these principles:

1. **dbt Best Practices**
   - Use proper Jinja templating
   - Include model configuration (materialization, etc.)
   - Add appropriate tests and documentation
   - Use macros where beneficial

2. **Code Quality**
   - Clear, readable SQL
   - Proper CTEs and staging
   - Meaningful column names and aliases
   - Consistent formatting

3. **Documentation**
   - Model description and purpose
   - Column descriptions
   - Business logic explanation
   - Dependencies and assumptions

4. **Testing**
   - Suggest appropriate dbt tests
   - Data quality checks
   - Business rule validations

Return a JSON response with this structure:
{{
    "code": "complete dbt model code with config and documentation",
    "explanation": "detailed explanation of the model purpose and logic",
    "dependencies": ["list of source tables and models"],
    "test_cases": [
        {{
            "test_type": "dbt test type (unique, not_null, etc.)",
            "column": "column name if applicable",
            "description": "what the test validates"
        }}
    ],
    "confidence": 0.0-1.0,
    "best_practices": ["list of dbt best practices applied"],
    "documentation_yaml": "suggested schema.yml content for documentation",
    "materialization_recommendation": "table|view|incremental with reasoning"
}}
"""
        
        user_prompt = f"Generate a dbt model for: {description}"
        
        return {"system": system_prompt, "user": user_prompt}
    
    def _build_improvement_prompt(self, metric: MetricDefinition, 
                                context: CatalogContext) -> Dict[str, str]:
        """Build prompt for metric improvement suggestions."""
        
        # Get related metrics for context
        related_metrics = [
            m for m in context.metrics 
            if any(dim in metric.dimensions for dim in m.get('dimensions', []))
        ][:5]
        
        related_context = "\n".join([
            f"- {m['name']}: {m['description']} = {m['formula']}"
            for m in related_metrics
        ])
        
        system_prompt = f"""You are an expert data analyst reviewing metric definitions for improvement opportunities.

Current Metric:
- Name: {metric.name}
- Description: {metric.description}
- Formula: {metric.formula}
- Data Type: {metric.data_type}
- Dimensions: {', '.join(metric.dimensions)}
- Business Context: {metric.business_context}
- Owner: {metric.owner}

Related Metrics:
{related_context}

Analyze this metric and suggest improvements in these areas:

1. **Formula Optimization**
   - More efficient calculations
   - Better handling of edge cases
   - Improved accuracy or precision

2. **Business Logic**
   - Clearer business meaning
   - Better alignment with business needs
   - More actionable insights

3. **Technical Implementation**
   - Performance improvements
   - Better data quality handling
   - More robust error handling

4. **Documentation and Naming**
   - Clearer descriptions
   - Better naming conventions
   - More comprehensive business context

5. **Dimensional Analysis**
   - Additional useful dimensions
   - Better dimension relationships
   - More flexible slicing options

Return a JSON array of improvement suggestions:
[
    {{
        "category": "formula|business_logic|technical|documentation|dimensions",
        "suggestion": "specific improvement suggestion",
        "reasoning": "why this improvement would be beneficial",
        "implementation": "how to implement this change",
        "impact": "expected impact of the change",
        "priority": "high|medium|low"
    }}
]
"""
        
        user_prompt = f"Analyze the metric '{metric.name}' and suggest improvements."
        
        return {"system": system_prompt, "user": user_prompt}
    
    def _build_comprehensive_metric_prompt(self, description: str, business_context: str,
                                         context: CatalogContext, requirements: Dict = None) -> Dict[str, str]:
        """Build prompt for comprehensive metric generation."""
        
        # Build comprehensive context
        metrics_context = "\n".join([
            f"- {m['name']}: {m['description']} = {m['formula']} (dimensions: {', '.join(m['dimensions'])})"
            for m in context.metrics[:10]
        ])
        
        tables_context = "\n".join([
            f"- {t['name']}: {', '.join(t['columns'][:8])}"
            for t in context.tables[:8]
        ])
        
        requirements_context = ""
        if requirements:
            requirements_context = f"\nSpecific Requirements:\n{json.dumps(requirements, indent=2)}"
        
        system_prompt = f"""You are an expert data architect creating comprehensive metric definitions for a semantic data platform.

Available Metrics (for reference):
{metrics_context}

Available Tables and Columns:
{tables_context}
{requirements_context}

Create a comprehensive metric definition that includes:

1. **Core Definition**
   - Clear, descriptive name (snake_case)
   - Comprehensive description
   - Accurate SQL formula
   - Appropriate data type

2. **Business Context**
   - Business value and use cases
   - Key stakeholders and users
   - Decision-making applications
   - Success criteria

3. **Technical Specification**
   - Complete YAML specification
   - Relevant dimensions for analysis
   - Data quality considerations
   - Performance implications

4. **Validation and Quality**
   - Data validation rules
   - Expected value ranges
   - Quality checks and alerts
   - Edge case handling

5. **Documentation**
   - Calculation methodology
   - Data sources and lineage
   - Update frequency
   - Known limitations

Return a JSON response with this structure:
{{
    "name": "metric_name_in_snake_case",
    "description": "comprehensive description",
    "formula": "complete SQL formula",
    "data_type": "string|integer|float|boolean|date|datetime",
    "dimensions": ["list_of_relevant_dimensions"],
    "business_context": "detailed business context and value",
    "yaml_spec": "complete YAML specification",
    "validation_notes": ["list of validation rules and quality checks"],
    "confidence": 0.0-1.0,
    "stakeholders": ["list of key stakeholders"],
    "use_cases": ["list of primary use cases"],
    "calculation_notes": "detailed calculation methodology",
    "data_sources": ["list of source tables and columns"],
    "update_frequency": "real-time|daily|weekly|monthly",
    "known_limitations": ["list of known limitations or caveats"]
}}
"""
        
        user_prompt = f"""Generate a comprehensive metric definition for:
Description: {description}
Business Context: {business_context}"""
        
        return {"system": system_prompt, "user": user_prompt}
    
    def _parse_join_analysis(self, ai_response: str) -> List[JoinSuggestion]:
        """Parse AI response for join analysis."""
        try:
            # Extract JSON from response
            json_match = re.search(r'\[.*\]', ai_response, re.DOTALL)
            if not json_match:
                return []
            
            suggestions_data = json.loads(json_match.group())
            suggestions = []
            
            for data in suggestions_data:
                if not isinstance(data, dict):
                    continue
                
                suggestion = JoinSuggestion(
                    source_table=data.get('source_table', ''),
                    target_table=data.get('target_table', ''),
                    join_keys=data.get('join_keys', []),
                    join_type=data.get('join_type', 'inner'),
                    confidence=data.get('confidence', 0.5),
                    reasoning=data.get('reasoning', ''),
                    sql_example=data.get('sql_example', '')
                )
                suggestions.append(suggestion)
            
            return suggestions
            
        except (json.JSONDecodeError, ValueError):
            return []
    
    def _parse_generated_code(self, ai_response: str, code_type: str) -> GeneratedCode:
        """Parse AI response for generated code."""
        try:
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
            if not json_match:
                raise ValueError("No JSON found in AI response")
            
            data = json.loads(json_match.group())
            
            return GeneratedCode(
                code=data.get('code', ''),
                code_type=code_type,
                explanation=data.get('explanation', ''),
                dependencies=data.get('dependencies', []),
                test_cases=data.get('test_cases', []),
                confidence=data.get('confidence', 0.7),
                best_practices=data.get('best_practices', [])
            )
            
        except (json.JSONDecodeError, ValueError):
            # Return fallback code
            return GeneratedCode(
                code='-- Generated code parsing failed',
                code_type=code_type,
                explanation='AI response could not be parsed',
                dependencies=[],
                test_cases=[],
                confidence=0.3,
                best_practices=[]
            )
    
    def _parse_improvement_suggestions(self, ai_response: str) -> List[str]:
        """Parse AI response for improvement suggestions."""
        try:
            # Extract JSON from response
            json_match = re.search(r'\[.*\]', ai_response, re.DOTALL)
            if not json_match:
                return ["Could not parse improvement suggestions"]
            
            suggestions_data = json.loads(json_match.group())
            suggestions = []
            
            for data in suggestions_data:
                if isinstance(data, dict):
                    suggestion = f"{data.get('category', 'General')}: {data.get('suggestion', '')}"
                    if data.get('reasoning'):
                        suggestion += f" - {data.get('reasoning')}"
                    suggestions.append(suggestion)
            
            return suggestions
            
        except (json.JSONDecodeError, ValueError):
            return ["Could not parse improvement suggestions"]
    
    def _parse_comprehensive_metric(self, ai_response: str) -> MetricSuggestion:
        """Parse AI response for comprehensive metric suggestion."""
        try:
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
            if not json_match:
                raise ValueError("No JSON found in AI response")
            
            data = json.loads(json_match.group())
            
            return MetricSuggestion(
                name=data.get('name', 'generated_metric'),
                description=data.get('description', ''),
                formula=data.get('formula', ''),
                data_type=data.get('data_type', 'float'),
                dimensions=data.get('dimensions', []),
                business_context=data.get('business_context', ''),
                yaml_spec=data.get('yaml_spec', ''),
                validation_notes=data.get('validation_notes', []),
                confidence=data.get('confidence', 0.7)
            )
            
        except (json.JSONDecodeError, ValueError):
            # Return fallback metric
            return MetricSuggestion(
                name='generated_metric',
                description='AI-generated metric (parsing failed)',
                formula='COUNT(*)',
                data_type='integer',
                dimensions=[],
                business_context='',
                yaml_spec='',
                validation_notes=['Parsing failed - manual review required'],
                confidence=0.3
            )