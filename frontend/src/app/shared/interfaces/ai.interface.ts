export interface AIQueryRequest {
  query: string;
  context: CatalogContext;
  conversationHistory?: ConversationMessage[];
}

export interface AIQueryResponse {
  interpretation: QueryInterpretation;
  generatedSQL: string;
  confidence: number;
  suggestions?: string[];
  errors?: string[];
}

export interface QueryInterpretation {
  intent: QueryIntent;
  entities: RecognizedEntity[];
  metrics: string[];
  dimensions: string[];
  filters: InterpretedFilter[];
}

export interface QueryIntent {
  type: IntentType;
  confidence: number;
  description: string;
}

export interface RecognizedEntity {
  text: string;
  type: EntityType;
  catalogReference?: string;
  confidence: number;
}

export interface InterpretedFilter {
  dimension: string;
  operator: string;
  value: any;
  confidence: number;
}

export interface CatalogContext {
  availableMetrics: string[];
  availableDimensions: string[];
  recentQueries?: string[];
  userPreferences?: UserPreferences;
}

export interface ConversationMessage {
  role: MessageRole;
  content: string;
  timestamp: Date;
  queryResult?: any;
}

export interface UserPreferences {
  preferredEngine?: string;
  defaultDateRange?: string;
  favoriteMetrics?: string[];
}

export interface JoinSuggestion {
  sourceTable: string;
  targetTable: string;
  suggestedJoin: SuggestedJoin;
  confidence: number;
  reasoning: string;
}

export interface SuggestedJoin {
  type: string;
  conditions: AIJoinCondition[];
}

export interface AIJoinCondition {
  sourceColumn: string;
  targetColumn: string;
  matchType: MatchType;
}

export interface MetricSuggestion {
  name: string;
  description: string;
  formula: string;
  dataType: string;
  confidence: number;
  reasoning: string;
}

export enum IntentType {
  METRIC_QUERY = 'metric_query',
  COMPARISON = 'comparison',
  TREND_ANALYSIS = 'trend_analysis',
  DRILL_DOWN = 'drill_down',
  FILTER_DATA = 'filter_data',
  AGGREGATE_DATA = 'aggregate_data'
}

export enum EntityType {
  METRIC = 'metric',
  DIMENSION = 'dimension',
  DATE_RANGE = 'date_range',
  FILTER_VALUE = 'filter_value',
  AGGREGATION = 'aggregation'
}

export enum MessageRole {
  USER = 'user',
  ASSISTANT = 'assistant',
  SYSTEM = 'system'
}

export enum MatchType {
  EXACT = 'exact',
  FUZZY = 'fuzzy',
  SEMANTIC = 'semantic'
}