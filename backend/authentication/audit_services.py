"""
Audit logging and governance services.
"""
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone
from django.db.models import Q, Count
from datetime import datetime, timedelta
import logging
import json
from typing import Dict, List, Optional, Any

from .audit_models import AuditLog, ApprovalWorkflow, DataLineage, ComplianceReport, GovernancePolicy

User = get_user_model()
logger = logging.getLogger(__name__)


class AuditService:
    """Service for audit logging and tracking."""
    
    @staticmethod
    def log_action(
        action_type: str,
        user: Optional[User] = None,
        message: str = '',
        severity: str = 'info',
        target_object: Any = None,
        context_data: Dict = None,
        request_data: Dict = None
    ) -> AuditLog:
        """Log an audit action."""
        
        # Prepare target object data
        target_content_type = None
        target_object_id = None
        if target_object:
            target_content_type = ContentType.objects.get_for_model(target_object)
            target_object_id = str(target_object.pk)
        
        # Prepare request data
        session_id = ''
        ip_address = None
        user_agent = ''
        request_method = ''
        request_path = ''
        request_params = {}
        response_status = None
        response_time_ms = None
        
        if request_data:
            session_id = request_data.get('session_id', '')
            ip_address = request_data.get('ip_address')
            user_agent = request_data.get('user_agent', '')
            request_method = request_data.get('method', '')
            request_path = request_data.get('path', '')
            request_params = request_data.get('params', {})
            response_status = request_data.get('response_status')
            response_time_ms = request_data.get('response_time_ms')
        
        # Create audit log entry
        audit_log = AuditLog.objects.create(
            action_type=action_type,
            severity=severity,
            message=message,
            user=user,
            session_id=session_id,
            ip_address=ip_address,
            user_agent=user_agent,
            target_content_type=target_content_type,
            target_object_id=target_object_id,
            context_data=context_data or {},
            request_method=request_method,
            request_path=request_path,
            request_params=request_params,
            response_status=response_status,
            response_time_ms=response_time_ms
        )
        
        logger.info(f"Audit log created: {action_type} by {user}")
        return audit_log
    
    @staticmethod
    def get_user_activity(user: User, days: int = 30) -> List[AuditLog]:
        """Get user activity for the specified number of days."""
        start_date = timezone.now() - timedelta(days=days)
        return AuditLog.objects.filter(
            user=user,
            timestamp__gte=start_date
        ).order_by('-timestamp')
    
    @staticmethod
    def get_object_history(obj: Any, days: int = 90) -> List[AuditLog]:
        """Get audit history for a specific object."""
        content_type = ContentType.objects.get_for_model(obj)
        start_date = timezone.now() - timedelta(days=days)
        
        return AuditLog.objects.filter(
            target_content_type=content_type,
            target_object_id=str(obj.pk),
            timestamp__gte=start_date
        ).order_by('-timestamp')
    
    @staticmethod
    def get_security_events(days: int = 7) -> List[AuditLog]:
        """Get security-related events."""
        start_date = timezone.now() - timedelta(days=days)
        security_actions = [
            'login_failed', 'user_deactivated', 'role_assigned', 'role_revoked',
            'policy_created', 'policy_updated', 'policy_deleted'
        ]
        
        return AuditLog.objects.filter(
            action_type__in=security_actions,
            timestamp__gte=start_date
        ).order_by('-timestamp')
    
    @staticmethod
    def get_activity_summary(days: int = 30) -> Dict:
        """Get activity summary statistics."""
        start_date = timezone.now() - timedelta(days=days)
        
        logs = AuditLog.objects.filter(timestamp__gte=start_date)
        
        summary = {
            'total_actions': logs.count(),
            'unique_users': logs.values('user').distinct().count(),
            'actions_by_type': dict(
                logs.values('action_type').annotate(count=Count('id')).values_list('action_type', 'count')
            ),
            'actions_by_severity': dict(
                logs.values('severity').annotate(count=Count('id')).values_list('severity', 'count')
            ),
            'daily_activity': []
        }
        
        # Get daily activity for the past week
        for i in range(7):
            day_start = start_date + timedelta(days=i)
            day_end = day_start + timedelta(days=1)
            day_count = logs.filter(timestamp__range=[day_start, day_end]).count()
            summary['daily_activity'].append({
                'date': day_start.date().isoformat(),
                'count': day_count
            })
        
        return summary


class ApprovalWorkflowService:
    """Service for managing approval workflows."""
    
    @staticmethod
    def create_workflow(
        workflow_type: str,
        title: str,
        description: str,
        requested_by: User,
        target_object: Any,
        proposed_data: Dict,
        current_data: Dict = None,
        reviewers: List[User] = None,
        expires_in_days: int = 7
    ) -> ApprovalWorkflow:
        """Create a new approval workflow."""
        
        content_type = ContentType.objects.get_for_model(target_object)
        expires_at = timezone.now() + timedelta(days=expires_in_days)
        
        workflow = ApprovalWorkflow.objects.create(
            workflow_type=workflow_type,
            title=title,
            description=description,
            requested_by=requested_by,
            target_content_type=content_type,
            target_object_id=str(target_object.pk),
            current_data=current_data or {},
            proposed_data=proposed_data,
            expires_at=expires_at
        )
        
        if reviewers:
            workflow.assigned_reviewers.set(reviewers)
        
        # Log the workflow creation
        AuditService.log_action(
            'workflow_created',
            user=requested_by,
            message=f'Approval workflow created: {title}',
            target_object=workflow,
            context_data={
                'workflow_type': workflow_type,
                'target_object_type': content_type.model,
                'target_object_id': str(target_object.pk)
            }
        )
        
        logger.info(f"Approval workflow created: {title} by {requested_by.username}")
        return workflow
    
    @staticmethod
    def approve_workflow(workflow: ApprovalWorkflow, reviewer: User, comments: str = '') -> bool:
        """Approve a workflow."""
        if workflow.status != 'pending':
            return False
        
        workflow.status = 'approved'
        workflow.reviewed_by = reviewer
        workflow.reviewed_at = timezone.now()
        workflow.review_comments = comments
        workflow.save()
        
        # Log the approval
        AuditService.log_action(
            'workflow_approved',
            user=reviewer,
            message=f'Workflow approved: {workflow.title}',
            target_object=workflow,
            context_data={
                'workflow_id': str(workflow.id),
                'comments': comments
            }
        )
        
        logger.info(f"Workflow approved: {workflow.title} by {reviewer.username}")
        return True
    
    @staticmethod
    def reject_workflow(workflow: ApprovalWorkflow, reviewer: User, comments: str = '') -> bool:
        """Reject a workflow."""
        if workflow.status != 'pending':
            return False
        
        workflow.status = 'rejected'
        workflow.reviewed_by = reviewer
        workflow.reviewed_at = timezone.now()
        workflow.review_comments = comments
        workflow.save()
        
        # Log the rejection
        AuditService.log_action(
            'workflow_rejected',
            user=reviewer,
            message=f'Workflow rejected: {workflow.title}',
            target_object=workflow,
            context_data={
                'workflow_id': str(workflow.id),
                'comments': comments
            }
        )
        
        logger.info(f"Workflow rejected: {workflow.title} by {reviewer.username}")
        return True
    
    @staticmethod
    def implement_workflow(workflow: ApprovalWorkflow, implementer: User) -> bool:
        """Mark a workflow as implemented."""
        if workflow.status != 'approved':
            return False
        
        workflow.implemented_by = implementer
        workflow.implemented_at = timezone.now()
        workflow.save()
        
        # Log the implementation
        AuditService.log_action(
            'workflow_implemented',
            user=implementer,
            message=f'Workflow implemented: {workflow.title}',
            target_object=workflow,
            context_data={
                'workflow_id': str(workflow.id)
            }
        )
        
        logger.info(f"Workflow implemented: {workflow.title} by {implementer.username}")
        return True
    
    @staticmethod
    def get_pending_workflows(user: User = None) -> List[ApprovalWorkflow]:
        """Get pending workflows, optionally filtered by reviewer."""
        query = Q(status='pending', expires_at__gt=timezone.now())
        
        if user:
            query &= Q(assigned_reviewers=user)
        
        return ApprovalWorkflow.objects.filter(query).order_by('expires_at')
    
    @staticmethod
    def expire_workflows():
        """Mark expired workflows as expired."""
        expired_count = ApprovalWorkflow.objects.filter(
            status='pending',
            expires_at__lte=timezone.now()
        ).update(status='expired')
        
        if expired_count > 0:
            logger.info(f"Expired {expired_count} workflows")
        
        return expired_count


class DataLineageService:
    """Service for tracking data lineage."""
    
    @staticmethod
    def create_lineage(
        source_object: Any,
        target_object: Any,
        relationship_type: str,
        lineage_type: str = 'dependency',
        transformation_logic: str = '',
        created_by: User = None
    ) -> DataLineage:
        """Create a data lineage relationship."""
        
        source_content_type = ContentType.objects.get_for_model(source_object)
        target_content_type = ContentType.objects.get_for_model(target_object)
        
        lineage, created = DataLineage.objects.get_or_create(
            source_content_type=source_content_type,
            source_object_id=str(source_object.pk),
            target_content_type=target_content_type,
            target_object_id=str(target_object.pk),
            relationship_type=relationship_type,
            defaults={
                'lineage_type': lineage_type,
                'transformation_logic': transformation_logic,
                'created_by': created_by
            }
        )
        
        if created:
            logger.info(f"Data lineage created: {source_object} -> {target_object} ({relationship_type})")
        
        return lineage
    
    @staticmethod
    def get_upstream_dependencies(obj: Any, max_depth: int = 5) -> List[Dict]:
        """Get upstream dependencies for an object."""
        content_type = ContentType.objects.get_for_model(obj)
        
        def get_dependencies(ct, obj_id, depth=0):
            if depth >= max_depth:
                return []
            
            dependencies = []
            lineages = DataLineage.objects.filter(
                target_content_type=ct,
                target_object_id=obj_id,
                is_active=True
            ).select_related('source_content_type')
            
            for lineage in lineages:
                dep_info = {
                    'object_type': lineage.source_content_type.model,
                    'object_id': lineage.source_object_id,
                    'relationship_type': lineage.relationship_type,
                    'transformation_logic': lineage.transformation_logic,
                    'depth': depth + 1
                }
                dependencies.append(dep_info)
                
                # Recursively get dependencies
                sub_deps = get_dependencies(
                    lineage.source_content_type,
                    lineage.source_object_id,
                    depth + 1
                )
                dependencies.extend(sub_deps)
            
            return dependencies
        
        return get_dependencies(content_type, str(obj.pk))
    
    @staticmethod
    def get_downstream_dependencies(obj: Any, max_depth: int = 5) -> List[Dict]:
        """Get downstream dependencies for an object."""
        content_type = ContentType.objects.get_for_model(obj)
        
        def get_dependents(ct, obj_id, depth=0):
            if depth >= max_depth:
                return []
            
            dependents = []
            lineages = DataLineage.objects.filter(
                source_content_type=ct,
                source_object_id=obj_id,
                is_active=True
            ).select_related('target_content_type')
            
            for lineage in lineages:
                dep_info = {
                    'object_type': lineage.target_content_type.model,
                    'object_id': lineage.target_object_id,
                    'relationship_type': lineage.relationship_type,
                    'transformation_logic': lineage.transformation_logic,
                    'depth': depth + 1
                }
                dependents.append(dep_info)
                
                # Recursively get dependents
                sub_deps = get_dependents(
                    lineage.target_content_type,
                    lineage.target_object_id,
                    depth + 1
                )
                dependents.extend(sub_deps)
            
            return dependents
        
        return get_dependents(content_type, str(obj.pk))
    
    @staticmethod
    def get_lineage_graph(obj: Any) -> Dict:
        """Get complete lineage graph for an object."""
        return {
            'upstream': DataLineageService.get_upstream_dependencies(obj),
            'downstream': DataLineageService.get_downstream_dependencies(obj)
        }


class ComplianceService:
    """Service for compliance reporting and monitoring."""
    
    @staticmethod
    def generate_access_report(
        start_date: datetime,
        end_date: datetime,
        generated_by: User,
        filters: Dict = None
    ) -> ComplianceReport:
        """Generate data access compliance report."""
        
        report = ComplianceReport.objects.create(
            report_type='access_report',
            title=f'Data Access Report ({start_date.date()} to {end_date.date()})',
            description='Comprehensive report of data access activities',
            start_date=start_date,
            end_date=end_date,
            generated_by=generated_by,
            parameters=filters or {}
        )
        
        try:
            # Get access-related audit logs
            access_logs = AuditLog.objects.filter(
                timestamp__range=[start_date, end_date],
                action_type__in=['query_executed', 'login', 'role_assigned', 'policy_applied']
            )
            
            # Apply filters if provided
            if filters:
                if 'users' in filters:
                    access_logs = access_logs.filter(user__id__in=filters['users'])
                if 'action_types' in filters:
                    access_logs = access_logs.filter(action_type__in=filters['action_types'])
            
            # Generate report data
            report_data = {
                'total_access_events': access_logs.count(),
                'unique_users': access_logs.values('user').distinct().count(),
                'access_by_user': dict(
                    access_logs.values('user__username').annotate(
                        count=Count('id')
                    ).values_list('user__username', 'count')
                ),
                'access_by_action': dict(
                    access_logs.values('action_type').annotate(
                        count=Count('id')
                    ).values_list('action_type', 'count')
                ),
                'failed_access_attempts': access_logs.filter(
                    action_type='login_failed'
                ).count(),
                'policy_violations': access_logs.filter(
                    severity__in=['warning', 'error']
                ).count()
            }
            
            # Summary statistics
            summary_stats = {
                'report_period_days': (end_date - start_date).days,
                'average_daily_access': report_data['total_access_events'] / max((end_date - start_date).days, 1),
                'security_score': max(0, 100 - (report_data['failed_access_attempts'] * 5) - (report_data['policy_violations'] * 10))
            }
            
            report.report_data = report_data
            report.summary_statistics = summary_stats
            report.status = 'completed'
            report.save()
            
            logger.info(f"Access report generated: {report.title}")
            
        except Exception as e:
            report.status = 'failed'
            report.save()
            logger.error(f"Failed to generate access report: {str(e)}")
            raise
        
        return report
    
    @staticmethod
    def generate_usage_report(
        start_date: datetime,
        end_date: datetime,
        generated_by: User
    ) -> ComplianceReport:
        """Generate system usage report."""
        
        report = ComplianceReport.objects.create(
            report_type='usage_report',
            title=f'System Usage Report ({start_date.date()} to {end_date.date()})',
            description='System usage and performance metrics',
            start_date=start_date,
            end_date=end_date,
            generated_by=generated_by
        )
        
        try:
            # Get usage-related audit logs
            usage_logs = AuditLog.objects.filter(
                timestamp__range=[start_date, end_date]
            )
            
            # Generate report data
            report_data = {
                'total_actions': usage_logs.count(),
                'unique_users': usage_logs.values('user').distinct().count(),
                'actions_by_type': dict(
                    usage_logs.values('action_type').annotate(
                        count=Count('id')
                    ).values_list('action_type', 'count')
                ),
                'peak_usage_hours': [],  # Would be calculated from hourly data
                'feature_usage': {
                    'queries_executed': usage_logs.filter(action_type='query_executed').count(),
                    'ai_queries': usage_logs.filter(action_type='ai_query_processed').count(),
                    'metrics_created': usage_logs.filter(action_type='metric_created').count(),
                    'models_updated': usage_logs.filter(action_type__in=['metric_updated', 'dimension_updated']).count()
                }
            }
            
            report.report_data = report_data
            report.status = 'completed'
            report.save()
            
            logger.info(f"Usage report generated: {report.title}")
            
        except Exception as e:
            report.status = 'failed'
            report.save()
            logger.error(f"Failed to generate usage report: {str(e)}")
            raise
        
        return report


class GovernanceService:
    """Service for governance policy management."""
    
    @staticmethod
    def evaluate_policy(policy: GovernancePolicy, context: Dict) -> Dict:
        """Evaluate a governance policy against a context."""
        
        result = {
            'policy_id': str(policy.id),
            'policy_name': policy.name,
            'compliant': True,
            'violations': [],
            'warnings': [],
            'recommendations': []
        }
        
        try:
            rules = policy.rules
            
            # Example rule evaluation (would be expanded based on actual rules)
            if 'max_query_time' in rules:
                max_time = rules['max_query_time']
                actual_time = context.get('query_time', 0)
                
                if actual_time > max_time:
                    violation = {
                        'rule': 'max_query_time',
                        'expected': max_time,
                        'actual': actual_time,
                        'message': f'Query time {actual_time}s exceeds maximum {max_time}s'
                    }
                    
                    if policy.enforcement_level == 'blocking':
                        result['compliant'] = False
                        result['violations'].append(violation)
                    else:
                        result['warnings'].append(violation)
            
            # Add more rule evaluations as needed
            
        except Exception as e:
            logger.error(f"Error evaluating policy {policy.name}: {str(e)}")
            result['compliant'] = False
            result['violations'].append({
                'rule': 'evaluation_error',
                'message': f'Policy evaluation failed: {str(e)}'
            })
        
        return result
    
    @staticmethod
    def check_compliance(user: User, action: str, context: Dict) -> List[Dict]:
        """Check compliance for a user action."""
        
        # Get applicable policies
        policies = GovernancePolicy.objects.filter(
            is_active=True,
            effective_date__lte=timezone.now()
        ).filter(
            Q(expiry_date__isnull=True) | Q(expiry_date__gt=timezone.now())
        )
        
        # Filter by user roles if policy specifies roles
        user_roles = user.user_roles.values_list('role', flat=True)
        policies = policies.filter(
            Q(applies_to_roles__isnull=True) | Q(applies_to_roles__in=user_roles)
        )
        
        results = []
        for policy in policies:
            result = GovernanceService.evaluate_policy(policy, context)
            results.append(result)
        
        return results