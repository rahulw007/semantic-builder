"""
YAML/JSON specification parser and validator for semantic catalog.
"""

import yaml
import json
import jsonschema
from typing import Dict, Any, List, Optional
from django.core.exceptions import ValidationError


class SpecificationParser:
    """Parser for semantic catalog specifications."""
    
    # JSON Schema for catalog specification validation
    CATALOG_SCHEMA = {
        "type": "object",
        "properties": {
            "version": {"type": "string"},
            "metadata": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "author": {"type": "string"},
                    "created_at": {"type": "string", "format": "date-time"}
                },
                "required": ["name", "description"]
            },
            "sources": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "database": {"type": "string"},
                        "schema": {"type": "string"},
                        "description": {"type": "string"},
                        "columns": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string"},
                                    "data_type": {"type": "string"},
                                    "nullable": {"type": "boolean"},
                                    "description": {"type": "string"}
                                },
                                "required": ["name", "data_type", "nullable"]
                            }
                        }
                    },
                    "required": ["name", "database", "schema", "columns"]
                }
            },
            "dimensions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "description": {"type": "string"},
                        "data_type": {"type": "string"},
                        "source_table": {"type": "string"},
                        "source_column": {"type": "string"},
                        "hierarchy_level": {"type": "integer", "minimum": 0},
                        "tags": {"type": "array", "items": {"type": "string"}}
                    },
                    "required": ["name", "description", "data_type", "source_table", "source_column"]
                }
            },
            "metrics": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "description": {"type": "string"},
                        "formula": {"type": "string"},
                        "data_type": {"type": "string"},
                        "owner": {"type": "string"},
                        "dimensions": {"type": "array", "items": {"type": "string"}},
                        "tags": {"type": "array", "items": {"type": "string"}},
                        "business_context": {"type": "string"},
                        "calculation_notes": {"type": "string"}
                    },
                    "required": ["name", "description", "formula", "data_type", "owner"]
                }
            },
            "relationships": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "type": {"type": "string", "enum": ["one_to_one", "one_to_many", "many_to_many"]},
                        "source_table": {"type": "string"},
                        "target_table": {"type": "string"},
                        "join_keys": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "source_column": {"type": "string"},
                                    "target_column": {"type": "string"}
                                },
                                "required": ["source_column", "target_column"]
                            }
                        },
                        "description": {"type": "string"}
                    },
                    "required": ["type", "source_table", "target_table", "join_keys"]
                }
            }
        },
        "required": ["version", "metadata", "sources", "dimensions", "metrics"]
    }

    @classmethod
    def parse_yaml(cls, yaml_content: str) -> Dict[str, Any]:
        """Parse YAML content into a dictionary."""
        try:
            return yaml.safe_load(yaml_content)
        except yaml.YAMLError as e:
            raise ValidationError(f"Invalid YAML format: {str(e)}")

    @classmethod
    def parse_json(cls, json_content: str) -> Dict[str, Any]:
        """Parse JSON content into a dictionary."""
        try:
            return json.loads(json_content)
        except json.JSONDecodeError as e:
            raise ValidationError(f"Invalid JSON format: {str(e)}")

    @classmethod
    def validate_specification(cls, spec_dict: Dict[str, Any]) -> List[str]:
        """Validate specification against schema."""
        errors = []
        
        try:
            jsonschema.validate(spec_dict, cls.CATALOG_SCHEMA)
        except jsonschema.ValidationError as e:
            errors.append(f"Schema validation error: {e.message}")
        except jsonschema.SchemaError as e:
            errors.append(f"Schema error: {e.message}")
        
        # Additional business logic validation
        errors.extend(cls._validate_business_rules(spec_dict))
        
        return errors

    @classmethod
    def _validate_business_rules(cls, spec_dict: Dict[str, Any]) -> List[str]:
        """Validate business rules beyond schema validation."""
        errors = []
        
        # Check for unique names within each category
        source_names = [s['name'] for s in spec_dict.get('sources', [])]
        if len(source_names) != len(set(source_names)):
            errors.append("Source table names must be unique")
        
        dimension_names = [d['name'] for d in spec_dict.get('dimensions', [])]
        if len(dimension_names) != len(set(dimension_names)):
            errors.append("Dimension names must be unique")
        
        metric_names = [m['name'] for m in spec_dict.get('metrics', [])]
        if len(metric_names) != len(set(metric_names)):
            errors.append("Metric names must be unique")
        
        # Validate name formats
        import re
        name_pattern = r'^[a-zA-Z][a-zA-Z0-9_]*$'
        
        for source in spec_dict.get('sources', []):
            if not re.match(name_pattern, source['name']):
                errors.append(f"Invalid source table name format: '{source['name']}'")
        
        for dimension in spec_dict.get('dimensions', []):
            if not re.match(name_pattern, dimension['name']):
                errors.append(f"Invalid dimension name format: '{dimension['name']}'")
        
        for metric in spec_dict.get('metrics', []):
            if not re.match(name_pattern, metric['name']):
                errors.append(f"Invalid metric name format: '{metric['name']}'")
        
        # Validate references between entities
        source_table_refs = {f"{s['database']}.{s['schema']}.{s['name']}" for s in spec_dict.get('sources', [])}
        
        # Create a mapping of source tables to their columns
        source_columns = {}
        for source in spec_dict.get('sources', []):
            table_ref = f"{source['database']}.{source['schema']}.{source['name']}"
            columns = [col['name'] for col in source.get('columns', [])]
            source_columns[table_ref] = columns
            
            # Validate column names and uniqueness within table
            column_names = set()
            for col in source.get('columns', []):
                col_name = col['name']
                if not re.match(name_pattern, col_name):
                    errors.append(f"Invalid column name format in {table_ref}: '{col_name}'")
                if col_name in column_names:
                    errors.append(f"Duplicate column name in {table_ref}: '{col_name}'")
                column_names.add(col_name)
        
        # Check dimension source table and column references
        for dimension in spec_dict.get('dimensions', []):
            source_ref = dimension['source_table']
            if source_ref not in source_table_refs:
                errors.append(f"Dimension '{dimension['name']}' references unknown source table '{source_ref}'")
            elif dimension['source_column'] not in source_columns.get(source_ref, []):
                errors.append(f"Dimension '{dimension['name']}' references unknown column '{dimension['source_column']}' in table '{source_ref}'")
        
        # Check metric dimension references
        for metric in spec_dict.get('metrics', []):
            for dim_name in metric.get('dimensions', []):
                if dim_name not in dimension_names:
                    errors.append(f"Metric '{metric['name']}' references unknown dimension '{dim_name}'")
        
        # Check relationship table and column references
        for relationship in spec_dict.get('relationships', []):
            source_table = relationship['source_table']
            target_table = relationship['target_table']
            
            if source_table not in source_table_refs:
                errors.append(f"Relationship references unknown source table '{source_table}'")
            
            if target_table not in source_table_refs:
                errors.append(f"Relationship references unknown target table '{target_table}'")
            
            # Validate join keys
            for join_key in relationship.get('join_keys', []):
                source_col = join_key.get('source_column')
                target_col = join_key.get('target_column')
                
                if source_col and source_col not in source_columns.get(source_table, []):
                    errors.append(f"Relationship references unknown source column '{source_col}' in table '{source_table}'")
                
                if target_col and target_col not in source_columns.get(target_table, []):
                    errors.append(f"Relationship references unknown target column '{target_col}' in table '{target_table}'")
        
        return errors

    @classmethod
    def parse_and_validate(cls, content: str, format_type: str = 'yaml') -> Dict[str, Any]:
        """Parse and validate specification content."""
        # Parse content
        if format_type.lower() == 'yaml':
            spec_dict = cls.parse_yaml(content)
        elif format_type.lower() == 'json':
            spec_dict = cls.parse_json(content)
        else:
            raise ValidationError(f"Unsupported format: {format_type}")
        
        # Validate specification
        validation_errors = cls.validate_specification(spec_dict)
        if validation_errors:
            raise ValidationError("Specification validation failed: " + "; ".join(validation_errors))
        
        return spec_dict

    @classmethod
    def export_to_yaml(cls, spec_dict: Dict[str, Any]) -> str:
        """Export specification dictionary to YAML format."""
        return yaml.dump(spec_dict, default_flow_style=False, sort_keys=False)

    @classmethod
    def export_to_json(cls, spec_dict: Dict[str, Any]) -> str:
        """Export specification dictionary to JSON format."""
        return json.dumps(spec_dict, indent=2, sort_keys=False)