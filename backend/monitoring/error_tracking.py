"""
Advanced error tracking and automated alerting system.
Provides error aggregation, pattern detection, and alert generation.
"""

import logging
import time
import threading
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from collections import defaultdict, deque
from datetime import datetime, timedelta
import json
import hashlib

logger = logging.getLogger(__name__)


@dataclass
class ErrorPattern:
    """Represents a detected error pattern."""
    error_type: str
    message_pattern: str
    count: int
    first_seen: float
    last_seen: float
    affected_endpoints: List[str] = field(default_factory=list)
    affected_users: List[str] = field(default_factory=list)
    severity: str = 'medium'
    fingerprint: str = ''
    
    def __post_init__(self):
        if not self.fingerprint:
            self.fingerprint = self._generate_fingerprint()
    
    def _generate_fingerprint(self) -> str:
        """Generate a unique fingerprint for this error pattern."""
        content = f"{self.error_type}:{self.message_pattern}"
        return hashlib.md5(content.encode()).hexdigest()[:12]


@dataclass
class ErrorEvent:
    """Represents a single error occurrence."""
    timestamp: float
    error_type: str
    message: str
    traceback: Optional[str]
    endpoint: Optional[str]
    user_id: Optional[str]
    trace_id: Optional[str]
    extra_data: Dict[str, Any] = field(default_factory=dict)


class ErrorPatternDetector:
    """Detects patterns in error occurrences for intelligent alerting."""
    
    def __init__(self, window_size: int = 300, min_occurrences: int = 5):
        self.window_size = window_size  # Time window in seconds
        self.min_occurrences = min_occurrences
        self.error_events = deque()
        self.detected_patterns = {}
        self.lock = threading.Lock()
    
    def add_error_event(self, event: ErrorEvent):
        """Add a new error event and detect patterns."""
        with self.lock:
            self.error_events.append(event)
            self._cleanup_old_events()
            self._detect_patterns()
    
    def _cleanup_old_events(self):
        """Remove events outside the time window."""
        cutoff_time = time.time() - self.window_size
        while self.error_events and self.error_events[0].timestamp < cutoff_time:
            self.error_events.popleft()
    
    def _detect_patterns(self):
        """Detect error patterns in recent events."""
        # Group errors by type and message similarity
        error_groups = defaultdict(list)
        
        for event in self.error_events:
            # Create a simplified message pattern
            pattern_key = self._create_pattern_key(event.error_type, event.message)
            error_groups[pattern_key].append(event)
        
        # Identify patterns that exceed threshold
        current_time = time.time()
        for pattern_key, events in error_groups.items():
            if len(events) >= self.min_occurrences:
                if pattern_key not in self.detected_patterns:
                    # New pattern detected
                    pattern = self._create_error_pattern(events)
                    self.detected_patterns[pattern_key] = pattern
                    logger.warning(f"New error pattern detected: {pattern.fingerprint}")
                else:
                    # Update existing pattern
                    pattern = self.detected_patterns[pattern_key]
                    pattern.count = len(events)
                    pattern.last_seen = current_time
                    
                    # Update affected resources
                    endpoints = {e.endpoint for e in events if e.endpoint}
                    users = {e.user_id for e in events if e.user_id}
                    pattern.affected_endpoints = list(endpoints)
                    pattern.affected_users = list(users)
    
    def _create_pattern_key(self, error_type: str, message: str) -> str:
        """Create a key for grouping similar errors."""
        # Simplify message by removing variable parts
        simplified = message.lower()
        
        # Remove common variable patterns
        import re
        patterns_to_remove = [
            r'\d+',  # Numbers
            r'[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}',  # UUIDs
            r'\b\w+@\w+\.\w+\b',  # Email addresses
            r'/\w+/\d+/',  # URL paths with IDs
        ]
        
        for pattern in patterns_to_remove:
            simplified = re.sub(pattern, '<VAR>', simplified)
        
        return f"{error_type}:{simplified}"
    
    def _create_error_pattern(self, events: List[ErrorEvent]) -> ErrorPattern:
        """Create an ErrorPattern from a list of events."""
        first_event = events[0]
        last_event = events[-1]
        
        # Determine severity based on frequency and error type
        severity = self._calculate_severity(events)
        
        # Extract affected resources
        endpoints = {e.endpoint for e in events if e.endpoint}
        users = {e.user_id for e in events if e.user_id}
        
        return ErrorPattern(
            error_type=first_event.error_type,
            message_pattern=self._create_pattern_key(first_event.error_type, first_event.message),
            count=len(events),
            first_seen=first_event.timestamp,
            last_seen=last_event.timestamp,
            affected_endpoints=list(endpoints),
            affected_users=list(users),
            severity=severity
        )
    
    def _calculate_severity(self, events: List[ErrorEvent]) -> str:
        """Calculate severity based on error characteristics."""
        count = len(events)
        time_span = events[-1].timestamp - events[0].timestamp
        frequency = count / max(time_span, 1)  # errors per second
        
        # Check for critical error types
        critical_types = {'DatabaseError', 'ConnectionError', 'SecurityError'}
        has_critical_type = any(e.error_type in critical_types for e in events)
        
        # Check for user impact
        affected_users = len({e.user_id for e in events if e.user_id})
        
        if has_critical_type or frequency > 1.0 or affected_users > 10:
            return 'critical'
        elif frequency > 0.1 or affected_users > 3:
            return 'high'
        elif count > 10:
            return 'medium'
        else:
            return 'low'
    
    def get_active_patterns(self) -> List[ErrorPattern]:
        """Get currently active error patterns."""
        with self.lock:
            return list(self.detected_patterns.values())
    
    def clear_pattern(self, fingerprint: str):
        """Clear a specific error pattern."""
        with self.lock:
            to_remove = None
            for key, pattern in self.detected_patterns.items():
                if pattern.fingerprint == fingerprint:
                    to_remove = key
                    break
            
            if to_remove:
                del self.detected_patterns[to_remove]


class AutomatedAlerting:
    """Automated alerting system for error patterns and system issues."""
    
    def __init__(self):
        self.alert_handlers: List[Callable[[Dict[str, Any]], None]] = []
        self.alert_history = deque(maxlen=1000)
        self.alert_cooldowns = {}  # fingerprint -> last_alert_time
        self.cooldown_period = 300  # 5 minutes default cooldown
    
    def add_alert_handler(self, handler: Callable[[Dict[str, Any]], None]):
        """Add an alert handler function."""
        self.alert_handlers.append(handler)
    
    def check_error_patterns(self, patterns: List[ErrorPattern]):
        """Check error patterns and trigger alerts if needed."""
        current_time = time.time()
        
        for pattern in patterns:
            # Check if we should alert for this pattern
            if self._should_alert(pattern, current_time):
                alert_data = self._create_pattern_alert(pattern)
                self._send_alert(alert_data)
                self.alert_cooldowns[pattern.fingerprint] = current_time
    
    def check_system_metrics(self, metrics: Dict[str, float]):
        """Check system metrics and trigger alerts if needed."""
        current_time = time.time()
        
        # Define metric thresholds
        thresholds = {
            'error_rate': {'critical': 0.1, 'warning': 0.05},
            'response_time_p95': {'critical': 10.0, 'warning': 5.0},
            'memory_usage': {'critical': 0.9, 'warning': 0.8},
            'cpu_usage': {'critical': 0.9, 'warning': 0.8},
        }
        
        for metric_name, value in metrics.items():
            if metric_name in thresholds:
                threshold = thresholds[metric_name]
                
                if value >= threshold['critical']:
                    severity = 'critical'
                elif value >= threshold['warning']:
                    severity = 'warning'
                else:
                    continue
                
                alert_key = f"metric_{metric_name}_{severity}"
                if self._should_alert_metric(alert_key, current_time):
                    alert_data = self._create_metric_alert(metric_name, value, severity)
                    self._send_alert(alert_data)
                    self.alert_cooldowns[alert_key] = current_time
    
    def _should_alert(self, pattern: ErrorPattern, current_time: float) -> bool:
        """Determine if we should send an alert for this pattern."""
        # Check cooldown
        last_alert = self.alert_cooldowns.get(pattern.fingerprint, 0)
        if current_time - last_alert < self.cooldown_period:
            return False
        
        # Check severity thresholds
        if pattern.severity == 'critical':
            return True
        elif pattern.severity == 'high' and pattern.count >= 10:
            return True
        elif pattern.severity == 'medium' and pattern.count >= 20:
            return True
        
        return False
    
    def _should_alert_metric(self, alert_key: str, current_time: float) -> bool:
        """Determine if we should send a metric alert."""
        last_alert = self.alert_cooldowns.get(alert_key, 0)
        return current_time - last_alert >= self.cooldown_period
    
    def _create_pattern_alert(self, pattern: ErrorPattern) -> Dict[str, Any]:
        """Create alert data for an error pattern."""
        return {
            'type': 'error_pattern',
            'severity': pattern.severity,
            'title': f"Error Pattern Detected: {pattern.error_type}",
            'description': f"Pattern {pattern.fingerprint} has occurred {pattern.count} times",
            'fingerprint': pattern.fingerprint,
            'error_type': pattern.error_type,
            'count': pattern.count,
            'affected_endpoints': pattern.affected_endpoints,
            'affected_users': len(pattern.affected_users),
            'first_seen': datetime.fromtimestamp(pattern.first_seen).isoformat(),
            'last_seen': datetime.fromtimestamp(pattern.last_seen).isoformat(),
            'timestamp': datetime.utcnow().isoformat()
        }
    
    def _create_metric_alert(self, metric_name: str, value: float, severity: str) -> Dict[str, Any]:
        """Create alert data for a metric threshold breach."""
        return {
            'type': 'metric_threshold',
            'severity': severity,
            'title': f"Metric Threshold Exceeded: {metric_name}",
            'description': f"{metric_name} is {value:.2f}",
            'metric_name': metric_name,
            'metric_value': value,
            'timestamp': datetime.utcnow().isoformat()
        }
    
    def _send_alert(self, alert_data: Dict[str, Any]):
        """Send alert to all configured handlers."""
        self.alert_history.append(alert_data)
        
        for handler in self.alert_handlers:
            try:
                handler(alert_data)
            except Exception as e:
                logger.error(f"Failed to send alert: {e}")
    
    def get_alert_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get recent alert history."""
        return list(self.alert_history)[-limit:]


# Global instances
error_pattern_detector = ErrorPatternDetector()
automated_alerting = AutomatedAlerting()


def log_alert_handler(alert_data: Dict[str, Any]):
    """Default alert handler that logs alerts."""
    severity = alert_data.get('severity', 'info').upper()
    title = alert_data.get('title', 'Unknown Alert')
    description = alert_data.get('description', '')
    
    logger.warning(f"ALERT [{severity}]: {title} - {description}")


def webhook_alert_handler(webhook_url: str):
    """Create a webhook alert handler."""
    def handler(alert_data: Dict[str, Any]):
        try:
            import requests
            
            response = requests.post(
                webhook_url,
                json=alert_data,
                timeout=10,
                headers={'Content-Type': 'application/json'}
            )
            response.raise_for_status()
            
        except Exception as e:
            logger.error(f"Failed to send webhook alert: {e}")
    
    return handler


def slack_alert_handler(webhook_url: str):
    """Create a Slack alert handler."""
    def handler(alert_data: Dict[str, Any]):
        try:
            import requests
            
            # Format for Slack
            color = {
                'critical': 'danger',
                'high': 'warning',
                'medium': 'warning',
                'low': 'good'
            }.get(alert_data.get('severity', 'medium'), 'warning')
            
            slack_payload = {
                'attachments': [{
                    'color': color,
                    'title': alert_data.get('title', 'Alert'),
                    'text': alert_data.get('description', ''),
                    'fields': [
                        {
                            'title': 'Severity',
                            'value': alert_data.get('severity', 'unknown').upper(),
                            'short': True
                        },
                        {
                            'title': 'Timestamp',
                            'value': alert_data.get('timestamp', ''),
                            'short': True
                        }
                    ]
                }]
            }
            
            response = requests.post(
                webhook_url,
                json=slack_payload,
                timeout=10
            )
            response.raise_for_status()
            
        except Exception as e:
            logger.error(f"Failed to send Slack alert: {e}")
    
    return handler


# Add default log handler
automated_alerting.add_alert_handler(log_alert_handler)