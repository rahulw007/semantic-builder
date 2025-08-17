"""
Alerting system for performance monitoring and system health.
Provides configurable alerts based on metrics thresholds.
"""

import logging
import time
from typing import Dict, List, Callable, Any, Optional
from dataclasses import dataclass, field
from enum import Enum
from threading import Lock
import json

logger = logging.getLogger(__name__)


class AlertSeverity(Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class AlertStatus(Enum):
    """Alert status states."""
    ACTIVE = "active"
    RESOLVED = "resolved"
    ACKNOWLEDGED = "acknowledged"


@dataclass
class AlertRule:
    """Configuration for an alert rule."""
    name: str
    description: str
    metric_name: str
    threshold: float
    comparison: str  # 'gt', 'lt', 'eq', 'gte', 'lte'
    severity: AlertSeverity
    duration: int = 60  # seconds before triggering
    cooldown: int = 300  # seconds before re-alerting
    enabled: bool = True
    labels: Dict[str, str] = field(default_factory=dict)


@dataclass
class Alert:
    """Active alert instance."""
    rule_name: str
    severity: AlertSeverity
    message: str
    value: float
    threshold: float
    status: AlertStatus
    created_at: float
    updated_at: float
    labels: Dict[str, str] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert alert to dictionary."""
        return {
            'rule_name': self.rule_name,
            'severity': self.severity.value,
            'message': self.message,
            'value': self.value,
            'threshold': self.threshold,
            'status': self.status.value,
            'created_at': self.created_at,
            'updated_at': self.updated_at,
            'labels': self.labels
        }


class AlertManager:
    """Manages alert rules and active alerts."""
    
    def __init__(self):
        self.rules: Dict[str, AlertRule] = {}
        self.active_alerts: Dict[str, Alert] = {}
        self.alert_history: List[Alert] = []
        self.notification_handlers: List[Callable[[Alert], None]] = []
        self._lock = Lock()
        
        # Initialize default alert rules
        self._setup_default_rules()
    
    def add_rule(self, rule: AlertRule):
        """Add an alert rule."""
        with self._lock:
            self.rules[rule.name] = rule
            logger.info(f"Added alert rule: {rule.name}")
    
    def remove_rule(self, rule_name: str):
        """Remove an alert rule."""
        with self._lock:
            if rule_name in self.rules:
                del self.rules[rule_name]
                logger.info(f"Removed alert rule: {rule_name}")
    
    def add_notification_handler(self, handler: Callable[[Alert], None]):
        """Add a notification handler for alerts."""
        self.notification_handlers.append(handler)
    
    def check_metric(self, metric_name: str, value: float, labels: Dict[str, str] = None):
        """Check a metric value against alert rules."""
        labels = labels or {}
        
        with self._lock:
            for rule in self.rules.values():
                if not rule.enabled or rule.metric_name != metric_name:
                    continue
                
                if self._evaluate_condition(value, rule.threshold, rule.comparison):
                    self._trigger_alert(rule, value, labels)
                else:
                    self._resolve_alert(rule.name)
    
    def get_active_alerts(self) -> List[Alert]:
        """Get all active alerts."""
        with self._lock:
            return list(self.active_alerts.values())
    
    def get_alert_history(self, limit: int = 100) -> List[Alert]:
        """Get alert history."""
        with self._lock:
            return self.alert_history[-limit:]
    
    def acknowledge_alert(self, rule_name: str):
        """Acknowledge an active alert."""
        with self._lock:
            if rule_name in self.active_alerts:
                alert = self.active_alerts[rule_name]
                alert.status = AlertStatus.ACKNOWLEDGED
                alert.updated_at = time.time()
                logger.info(f"Alert acknowledged: {rule_name}")
    
    def _setup_default_rules(self):
        """Setup default alert rules for common metrics."""
        default_rules = [
            AlertRule(
                name="high_query_latency",
                description="Query execution time is too high",
                metric_name="semantic_platform_query_duration_seconds",
                threshold=30.0,
                comparison="gt",
                severity=AlertSeverity.WARNING,
                duration=60,
                cooldown=300
            ),
            AlertRule(
                name="query_error_rate",
                description="Query error rate is too high",
                metric_name="semantic_platform_query_error_rate",
                threshold=0.1,  # 10% error rate
                comparison="gt",
                severity=AlertSeverity.CRITICAL,
                duration=120,
                cooldown=600
            ),
            AlertRule(
                name="low_cache_hit_ratio",
                description="Cache hit ratio is too low",
                metric_name="semantic_platform_cache_hit_ratio",
                threshold=50.0,  # 50% hit ratio
                comparison="lt",
                severity=AlertSeverity.WARNING,
                duration=300,
                cooldown=900
            ),
            AlertRule(
                name="high_memory_usage",
                description="Memory usage is too high",
                metric_name="semantic_platform_memory_usage_percent",
                threshold=85.0,
                comparison="gt",
                severity=AlertSeverity.WARNING,
                duration=180,
                cooldown=600
            ),
            AlertRule(
                name="ai_service_errors",
                description="AI service error rate is too high",
                metric_name="semantic_platform_ai_error_rate",
                threshold=0.05,  # 5% error rate
                comparison="gt",
                severity=AlertSeverity.CRITICAL,
                duration=60,
                cooldown=300
            )
        ]
        
        for rule in default_rules:
            self.add_rule(rule)
    
    def _evaluate_condition(self, value: float, threshold: float, comparison: str) -> bool:
        """Evaluate if a condition is met."""
        if comparison == "gt":
            return value > threshold
        elif comparison == "lt":
            return value < threshold
        elif comparison == "eq":
            return value == threshold
        elif comparison == "gte":
            return value >= threshold
        elif comparison == "lte":
            return value <= threshold
        else:
            logger.warning(f"Unknown comparison operator: {comparison}")
            return False
    
    def _trigger_alert(self, rule: AlertRule, value: float, labels: Dict[str, str]):
        """Trigger an alert if conditions are met."""
        current_time = time.time()
        
        # Check if alert already exists
        if rule.name in self.active_alerts:
            alert = self.active_alerts[rule.name]
            
            # Check cooldown period
            if current_time - alert.updated_at < rule.cooldown:
                return
            
            # Update existing alert
            alert.value = value
            alert.updated_at = current_time
            alert.status = AlertStatus.ACTIVE
        else:
            # Create new alert
            alert = Alert(
                rule_name=rule.name,
                severity=rule.severity,
                message=f"{rule.description}: {value} {rule.comparison} {rule.threshold}",
                value=value,
                threshold=rule.threshold,
                status=AlertStatus.ACTIVE,
                created_at=current_time,
                updated_at=current_time,
                labels={**rule.labels, **labels}
            )
            
            self.active_alerts[rule.name] = alert
            self.alert_history.append(alert)
            
            logger.warning(f"Alert triggered: {rule.name} - {alert.message}")
            
            # Send notifications
            self._send_notifications(alert)
    
    def _resolve_alert(self, rule_name: str):
        """Resolve an active alert."""
        if rule_name in self.active_alerts:
            alert = self.active_alerts[rule_name]
            alert.status = AlertStatus.RESOLVED
            alert.updated_at = time.time()
            
            # Move to history and remove from active
            self.alert_history.append(alert)
            del self.active_alerts[rule_name]
            
            logger.info(f"Alert resolved: {rule_name}")
    
    def _send_notifications(self, alert: Alert):
        """Send notifications for an alert."""
        for handler in self.notification_handlers:
            try:
                handler(alert)
            except Exception as e:
                logger.error(f"Failed to send alert notification: {e}")


# Global alert manager instance
alert_manager = AlertManager()


def log_alert_handler(alert: Alert):
    """Default alert handler that logs alerts."""
    logger.warning(f"ALERT [{alert.severity.value.upper()}]: {alert.message}")


def webhook_alert_handler(webhook_url: str):
    """Create a webhook alert handler."""
    def handler(alert: Alert):
        try:
            import requests
            
            payload = {
                'alert': alert.to_dict(),
                'timestamp': time.time()
            }
            
            response = requests.post(
                webhook_url,
                json=payload,
                timeout=10,
                headers={'Content-Type': 'application/json'}
            )
            response.raise_for_status()
            
        except Exception as e:
            logger.error(f"Failed to send webhook alert: {e}")
    
    return handler


def email_alert_handler(smtp_config: Dict[str, Any]):
    """Create an email alert handler."""
    def handler(alert: Alert):
        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart
            
            msg = MIMEMultipart()
            msg['From'] = smtp_config['from_email']
            msg['To'] = smtp_config['to_email']
            msg['Subject'] = f"Alert: {alert.rule_name} [{alert.severity.value.upper()}]"
            
            body = f"""
            Alert: {alert.rule_name}
            Severity: {alert.severity.value.upper()}
            Message: {alert.message}
            Value: {alert.value}
            Threshold: {alert.threshold}
            Time: {time.ctime(alert.created_at)}
            Labels: {json.dumps(alert.labels, indent=2)}
            """
            
            msg.attach(MIMEText(body, 'plain'))
            
            server = smtplib.SMTP(smtp_config['smtp_server'], smtp_config['smtp_port'])
            if smtp_config.get('use_tls'):
                server.starttls()
            if smtp_config.get('username'):
                server.login(smtp_config['username'], smtp_config['password'])
            
            server.send_message(msg)
            server.quit()
            
        except Exception as e:
            logger.error(f"Failed to send email alert: {e}")
    
    return handler


# Add default log handler
alert_manager.add_notification_handler(log_alert_handler)