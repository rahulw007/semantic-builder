# AI Service Layer

The AI Service Layer provides natural language processing capabilities for the semantic data platform, enabling users to interact with data using plain English queries and receive AI-powered assistance for development tasks.

## Features

### 1. Natural Language Query Interpretation
- Converts natural language queries into structured query intents
- Recognizes entities (metrics, dimensions, tables, filters)
- Generates SQL previews
- Provides clarification when queries are ambiguous
- Maintains conversation context for follow-up questions

### 2. Join Relationship Suggestions
- Analyzes table schemas to suggest appropriate join relationships
- Uses AI to identify foreign key patterns and naming conventions
- Provides confidence scores and reasoning for each suggestion
- Stores suggestions for learning and improvement

### 3. AI-Powered Metric Generation
- Generates metric definitions from natural language descriptions
- Creates appropriate SQL formulas and YAML specifications
- Suggests relevant dimensions and business context
- Validates generated metrics against catalog constraints

### 4. Conversation Management
- Maintains conversation sessions with context
- Tracks entity recognition results for learning
- Provides conversational follow-up capabilities
- Stores conversation history for analysis

## Architecture

### Core Components

#### AIService
Main service class that handles AI operations:
- `interpret_natural_language()` - Query interpretation
- `suggest_joins()` - Join relationship suggestions  
- `generate_metric_definition()` - Metric generation
- `get_catalog_context()` - Semantic catalog context retrieval

#### ConversationManager
Manages conversation sessions and context:
- `start_conversation()` - Initialize new conversation
- `process_message()` - Handle user messages with AI interpretation
- `add_message()` - Add messages to conversation history
- `get_conversation_history()` - Retrieve conversation context

#### EntityRecognizer
Recognizes and resolves entities in natural language:
- Pattern-based entity recognition
- Catalog-aware entity resolution
- Confidence scoring for matches
- Overlap detection and resolution

### Data Models

#### ConversationSession
Tracks conversation sessions for context management.

#### ConversationMessage
Individual messages within conversations with AI processing results.

#### AIModelUsage
Logs AI model usage for monitoring and billing.

#### EntityRecognitionResult
Stores entity recognition results for learning.

#### JoinSuggestionHistory
Tracks join suggestions for improvement.

#### MetricGenerationHistory
Records AI-generated metrics for validation.

## Configuration

### Environment Variables

```bash
# Required
OPENAI_API_KEY=your_openai_api_key

# Optional
OPENAI_MODEL=gpt-4                    # Default: gpt-4
OPENAI_MAX_TOKENS=2000               # Default: 2000
OPENAI_TEMPERATURE=0.1               # Default: 0.1
REDIS_URL=redis://localhost:6379/0   # For caching
```

### Django Settings

```python
# AI Service Configuration
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')
OPENAI_MODEL = os.environ.get('OPENAI_MODEL', 'gpt-4')
OPENAI_MAX_TOKENS = int(os.environ.get('OPENAI_MAX_TOKENS', '2000'))
OPENAI_TEMPERATURE = float(os.environ.get('OPENAI_TEMPERATURE', '0.1'))

# Cache Configuration (for catalog context caching)
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': REDIS_URL,
        'TIMEOUT': 300,  # 5 minutes
    }
}
```

## API Endpoints

### POST /api/v1/ai/interpret_query/
Interpret natural language queries.

**Request:**
```json
{
    "query": "show me total revenue by month",
    "context": {},
    "conversation_history": []
}
```

**Response:**
```json
{
    "interpreted_query": "Query type: metric_query",
    "confidence_score": 0.92,
    "recognized_entities": [
        {
            "entity_type": "metric",
            "entity_name": "total_revenue",
            "confidence_score": 0.95,
            "start_position": 8,
            "end_position": 21,
            "resolved_reference": "metrics.total_revenue"
        }
    ],
    "suggested_metrics": ["total_revenue"],
    "suggested_dimensions": ["order_date"],
    "sql_preview": "SELECT DATE_TRUNC('month', order_date) as month, SUM(total_amount) FROM orders GROUP BY month",
    "clarification_needed": false,
    "clarification_questions": []
}
```

### POST /api/v1/ai/suggest_joins/
Get AI-powered join suggestions.

**Request:**
```json
{
    "tables": ["customers", "orders"],
    "context": {}
}
```

**Response:**
```json
[
    {
        "source_table": "customers",
        "target_table": "orders",
        "suggested_joins": [
            {
                "source_column": "id",
                "target_column": "customer_id",
                "join_type": "inner",
                "confidence": 0.95
            }
        ],
        "confidence_score": 0.95,
        "reasoning": "Strong foreign key relationship detected"
    }
]
```

### POST /api/v1/ai/generate_metric/
Generate metric definitions from descriptions.

**Request:**
```json
{
    "description": "Calculate average order value",
    "business_context": "For customer analysis",
    "data_sources": ["orders"],
    "expected_data_type": "float"
}
```

**Response:**
```json
{
    "name": "average_order_value",
    "description": "Average value per order",
    "formula": "AVG(orders.total_amount)",
    "data_type": "float",
    "suggested_dimensions": ["order_date", "customer_segment"],
    "business_context": "Measures customer spending behavior",
    "confidence_score": 0.85,
    "yaml_specification": "metrics:\n  - name: average_order_value\n    description: Average value per order"
}
```

## Usage Examples

### Basic Query Interpretation

```python
from ai_service.services import AIService

ai_service = AIService()
intent = ai_service.interpret_natural_language(
    query="show me sales by region",
    user=request.user
)

print(f"Query type: {intent.query_type}")
print(f"Confidence: {intent.confidence}")
print(f"Metrics: {intent.metrics}")
print(f"SQL: {intent.sql_preview}")
```

### Conversation Management

```python
from ai_service.services import ConversationManager, AIService

ai_service = AIService()
conversation_manager = ConversationManager(ai_service)

# Start conversation
session = conversation_manager.start_conversation(user=request.user)

# Process messages
response, intent = conversation_manager.process_message(
    session=session,
    message="What's our revenue this quarter?"
)

print(f"AI Response: {response}")
```

### Join Suggestions

```python
suggestions = ai_service.suggest_joins(
    tables=['customers', 'orders', 'products'],
    user=request.user
)

for suggestion in suggestions:
    print(f"{suggestion['source_table']} -> {suggestion['target_table']}")
    print(f"Confidence: {suggestion['confidence_score']}")
    print(f"Reasoning: {suggestion['reasoning']}")
```

## Testing

### Run Tests
```bash
# Run all AI service tests
python manage.py test ai_service

# Run specific test
python manage.py test ai_service.tests.AIServiceTestCase.test_interpret_natural_language_success

# Run basic functionality tests
python test_ai_basic.py
```

### Test AI Service (requires OpenAI API key)
```bash
# Test with default queries
python manage.py test_ai_service

# Test with custom query
python manage.py test_ai_service --query "show me customer growth by month"

# Test join suggestions
python manage.py test_ai_service --tables users orders products
```

### Demo
```bash
# Run interactive demo
python ai_service/examples/ai_service_demo.py
```

## Performance Considerations

### Caching
- Catalog context is cached for 5 minutes to reduce database queries
- Cache invalidation occurs when catalog changes are detected
- Redis is used for distributed caching in production

### Rate Limiting
- AI model usage is logged for monitoring and billing
- Consider implementing rate limiting for production use
- Token usage is tracked and estimated costs are calculated

### Error Handling
- Graceful degradation when AI service is unavailable
- Fallback responses for unparseable AI outputs
- Comprehensive error logging for debugging

## Security

### API Key Management
- OpenAI API key should be stored securely as environment variable
- Never commit API keys to version control
- Use different keys for development and production

### Input Validation
- All user inputs are validated before sending to AI service
- SQL injection protection in generated queries
- Content filtering for inappropriate requests

### Audit Logging
- All AI interactions are logged for audit purposes
- User actions and AI responses are tracked
- Performance metrics are collected for monitoring

## Monitoring

### Metrics Tracked
- Query interpretation accuracy and confidence scores
- AI model usage and costs
- Response times and error rates
- User satisfaction feedback

### Health Checks
- AI service availability monitoring
- Model performance tracking
- Cache hit rates and performance
- Database query performance

## Future Enhancements

### Planned Features
- Multi-language support for queries
- Advanced entity linking and disambiguation
- Query optimization suggestions
- Automated metric validation
- Learning from user feedback

### Integration Opportunities
- Integration with business intelligence tools
- Slack/Teams bot for natural language queries
- Voice interface for hands-free interaction
- Advanced analytics and insights generation