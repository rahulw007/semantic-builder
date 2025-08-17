"""
Views for audit logging and governance.
"""
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from datetime import datetime, timedelta
import logging

from .audit_models import AuditLog, ApprovalWorkflow, DataLineage, ComplianceReport, GovernancePolicy
from .audit_serializers import (
    AuditLogSerializer, ApprovalWorkflowSerializer, ApprovalWorkflowCreateSerializer,
    ApprovalWorkflowActionSerializer, DataLineageSerializer, ComplianceReportSerializer,
    ComplianceReportCreateSerializer, GovernancePolicySerializer, ActivitySummarySerializer,
    LineageGraphSerializer, ComplianceCheckSerializer, ComplianceResultSerializer
)
from .audit_services import AuditService, ApprovalWorkflowService, DataLineageService, ComplianceService, GovernanceService
from .permissions import CanViewAuditLogs, CanManagePolicies

User = get_user_model()
logger = logging.getLogger(__name__)


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for audit log entries."""
    
    queryset = AuditLog.objects.all().select_related('user', 'target_content_type')
    serializer_class = AuditLogSerializer
    permission_classes = [permissions.IsAuthenticated, CanViewAuditLogs]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['action_type', 'severity', 'user']
    search_fields = ['message', 'user__username']
    ordering = ['-timestamp']
    
    def get_queryset(self):
        """Filter audit logs based on user permissions."""
        queryset = super().get_queryset()
        
        # Non-admin users can only see their own logs
        if not self.request.user.is_superuser:
            queryset = queryset.filter(user=self.request.user)
        
        return queryset
    
    @action(detail=False, methods=['get'])
    def activity_summary(self, request):
        """Get activity summary for the specified period."""
        days = int(request.query_params.get('days', 30))
        summary = AuditService.get_activity_summary(days)
        
        serializer = ActivitySummarySerializer(summary)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def security_events(self, request):
        """Get security-related events."""
        days = int(request.query_params.get('days', 7))
        events = AuditService.get_security_events(days)
        
        serializer = AuditLogSerializer(events, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def user_activity(self, request):
        """Get activity for a specific user."""
        user_id = request.query_params.get('user_id')
        days = int(request.query_params.get('days', 30))
        
        if user_id:
            try:
                user = User.objects.get(id=user_id)
                # Check permission to view other user's activity
                if not request.user.is_superuser and user != request.user:
                    return Response(
                        {'error': 'Permission denied'},
                        status=status.HTTP_403_FORBIDDEN
                    )
                
                activity = AuditService.get_user_activity(user, days)
                serializer = AuditLogSerializer(activity, many=True)
                return Response(serializer.data)
            except User.DoesNotExist:
                return Response(
                    {'error': 'User not found'},
                    status=status.HTTP_404_NOT_FOUND
                )
        else:
            # Get current user's activity
            activity = AuditService.get_user_activity(request.user, days)
            serializer = AuditLogSerializer(activity, many=True)
            return Response(serializer.data)


class ApprovalWorkflowViewSet(viewsets.ModelViewSet):
    """ViewSet for approval workflows."""
    
    queryset = ApprovalWorkflow.objects.all().select_related(
        'requested_by', 'reviewed_by', 'implemented_by', 'target_content_type'
    ).prefetch_related('assigned_reviewers')
    serializer_class = ApprovalWorkflowSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['workflow_type', 'status', 'requested_by']
    search_fields = ['title', 'description']
    ordering = ['-requested_at']
    
    def get_serializer_class(self):
        """Return appropriate serializer based on action."""
        if self.action == 'create':
            return ApprovalWorkflowCreateSerializer
        return ApprovalWorkflowSerializer
    
    def get_queryset(self):
        """Filter workflows based on user permissions."""
        queryset = super().get_queryset()
        
        # Users can see workflows they requested, are assigned to review, or are admins
        if not self.request.user.is_superuser:
            queryset = queryset.filter(
                models.Q(requested_by=self.request.user) |
                models.Q(assigned_reviewers=self.request.user)
            ).distinct()
        
        return queryset
    
    def perform_create(self, serializer):
        """Set requested_by when creating a workflow."""
        serializer.save(requested_by=self.request.user)
    
    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """Approve a workflow."""
        workflow = self.get_object()
        serializer = ApprovalWorkflowActionSerializer(data=request.data)
        
        if serializer.is_valid():
            comments = serializer.validated_data.get('comments', '')
            
            # Check if user is assigned as reviewer
            if not (request.user.is_superuser or 
                   workflow.assigned_reviewers.filter(id=request.user.id).exists()):
                return Response(
                    {'error': 'You are not authorized to review this workflow'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            success = ApprovalWorkflowService.approve_workflow(workflow, request.user, comments)
            
            if success:
                return Response({
                    'message': 'Workflow approved successfully',
                    'workflow': ApprovalWorkflowSerializer(workflow).data
                })
            else:
                return Response(
                    {'error': 'Workflow cannot be approved in its current state'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        """Reject a workflow."""
        workflow = self.get_object()
        serializer = ApprovalWorkflowActionSerializer(data=request.data)
        
        if serializer.is_valid():
            comments = serializer.validated_data.get('comments', '')
            
            # Check if user is assigned as reviewer
            if not (request.user.is_superuser or 
                   workflow.assigned_reviewers.filter(id=request.user.id).exists()):
                return Response(
                    {'error': 'You are not authorized to review this workflow'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            success = ApprovalWorkflowService.reject_workflow(workflow, request.user, comments)
            
            if success:
                return Response({
                    'message': 'Workflow rejected',
                    'workflow': ApprovalWorkflowSerializer(workflow).data
                })
            else:
                return Response(
                    {'error': 'Workflow cannot be rejected in its current state'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def implement(self, request, pk=None):
        """Mark workflow as implemented."""
        workflow = self.get_object()
        
        # Check if user can implement (admin or original requester)
        if not (request.user.is_superuser or workflow.requested_by == request.user):
            return Response(
                {'error': 'You are not authorized to implement this workflow'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        success = ApprovalWorkflowService.implement_workflow(workflow, request.user)
        
        if success:
            return Response({
                'message': 'Workflow marked as implemented',
                'workflow': ApprovalWorkflowSerializer(workflow).data
            })
        else:
            return Response(
                {'error': 'Workflow must be approved before implementation'},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=False, methods=['get'])
    def pending(self, request):
        """Get pending workflows for the current user."""
        workflows = ApprovalWorkflowService.get_pending_workflows(request.user)
        serializer = ApprovalWorkflowSerializer(workflows, many=True)
        return Response(serializer.data)


class DataLineageViewSet(viewsets.ModelViewSet):
    """ViewSet for data lineage tracking."""
    
    queryset = DataLineage.objects.all().select_related(
        'source_content_type', 'target_content_type', 'created_by'
    )
    serializer_class = DataLineageSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['lineage_type', 'relationship_type', 'is_active']
    
    def perform_create(self, serializer):
        """Set created_by when creating lineage."""
        serializer.save(created_by=self.request.user)
    
    @action(detail=False, methods=['get'])
    def graph(self, request):
        """Get lineage graph for an object."""
        content_type_id = request.query_params.get('content_type_id')
        object_id = request.query_params.get('object_id')
        
        if not (content_type_id and object_id):
            return Response(
                {'error': 'content_type_id and object_id are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from django.contrib.contenttypes.models import ContentType
            content_type = ContentType.objects.get(id=content_type_id)
            model_class = content_type.model_class()
            obj = model_class.objects.get(pk=object_id)
            
            graph = DataLineageService.get_lineage_graph(obj)
            serializer = LineageGraphSerializer(graph)
            return Response(serializer.data)
            
        except Exception as e:
            return Response(
                {'error': f'Failed to get lineage graph: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )


class ComplianceReportViewSet(viewsets.ModelViewSet):
    """ViewSet for compliance reports."""
    
    queryset = ComplianceReport.objects.all().select_related('generated_by')
    serializer_class = ComplianceReportSerializer
    permission_classes = [permissions.IsAuthenticated, CanViewAuditLogs]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['report_type', 'status', 'generated_by']
    ordering = ['-generated_at']
    
    def get_serializer_class(self):
        """Return appropriate serializer based on action."""
        if self.action == 'create':
            return ComplianceReportCreateSerializer
        return ComplianceReportSerializer
    
    def perform_create(self, serializer):
        """Generate compliance report."""
        report_type = serializer.validated_data['report_type']
        start_date = serializer.validated_data['start_date']
        end_date = serializer.validated_data['end_date']
        
        # Create the report record
        report = serializer.save(generated_by=self.request.user)
        
        try:
            # Generate the actual report based on type
            if report_type == 'access_report':
                ComplianceService.generate_access_report(
                    start_date, end_date, self.request.user,
                    filters=serializer.validated_data.get('parameters', {})
                )
            elif report_type == 'usage_report':
                ComplianceService.generate_usage_report(
                    start_date, end_date, self.request.user
                )
            # Add more report types as needed
            
        except Exception as e:
            logger.error(f"Failed to generate report: {str(e)}")
            report.status = 'failed'
            report.save()


class GovernancePolicyViewSet(viewsets.ModelViewSet):
    """ViewSet for governance policies."""
    
    queryset = GovernancePolicy.objects.all().select_related('created_by', 'updated_by')
    serializer_class = GovernancePolicySerializer
    permission_classes = [permissions.IsAuthenticated, CanManagePolicies]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['category', 'enforcement_level', 'is_active']
    search_fields = ['name', 'description']
    
    def perform_create(self, serializer):
        """Set created_by when creating a policy."""
        serializer.save(created_by=self.request.user)
    
    def perform_update(self, serializer):
        """Set updated_by when updating a policy."""
        serializer.save(updated_by=self.request.user)
    
    @action(detail=False, methods=['post'])
    def check_compliance(self, request):
        """Check compliance for a user action."""
        serializer = ComplianceCheckSerializer(data=request.data)
        
        if serializer.is_valid():
            action = serializer.validated_data['action']
            context = serializer.validated_data['context']
            
            results = GovernanceService.check_compliance(request.user, action, context)
            
            response_serializer = ComplianceResultSerializer(results, many=True)
            return Response(response_serializer.data)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)