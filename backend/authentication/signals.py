"""
Signals for authentication and authorization events.
"""
from django.db.models.signals import post_save, post_delete, pre_save
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver
from django.contrib.auth import get_user_model
import logging

from .models import Role, UserRole, DataAccessPolicy, SecurityContext
from .audit_services import AuditService

User = get_user_model()
logger = logging.getLogger(__name__)


@receiver(user_logged_in)
def log_user_login(sender, request, user, **kwargs):
    """Log successful user login."""
    ip_address = request.META.get('REMOTE_ADDR', 'unknown')
    user_agent = request.META.get('HTTP_USER_AGENT', 'unknown')
    
    AuditService.log_action(
        action_type='login',
        user=user,
        message=f'User {user.username} logged in successfully',
        request_data={
            'ip_address': ip_address,
            'user_agent': user_agent,
            'session_id': request.session.session_key
        }
    )


@receiver(user_logged_out)
def log_user_logout(sender, request, user, **kwargs):
    """Log user logout."""
    if user:
        AuditService.log_action(
            action_type='logout',
            user=user,
            message=f'User {user.username} logged out',
            request_data={
                'session_id': request.session.session_key if request else None
            }
        )


@receiver(user_login_failed)
def log_login_failure(sender, credentials, request, **kwargs):
    """Log failed login attempts."""
    ip_address = request.META.get('REMOTE_ADDR', 'unknown') if request else 'unknown'
    username = credentials.get('username', 'unknown')
    
    AuditService.log_action(
        action_type='login_failed',
        message=f'Login failed for username: {username}',
        severity='warning',
        request_data={
            'ip_address': ip_address,
            'user_agent': request.META.get('HTTP_USER_AGENT', '') if request else ''
        },
        context_data={
            'attempted_username': username
        }
    )


@receiver(post_save, sender=UserRole)
def log_role_assignment(sender, instance, created, **kwargs):
    """Log role assignments and changes."""
    if created:
        AuditService.log_action(
            action_type='role_assigned',
            user=instance.granted_by,
            message=f'Role {instance.role.name} assigned to {instance.user.username}',
            target_object=instance,
            context_data={
                'user_id': str(instance.user.id),
                'username': instance.user.username,
                'role_id': str(instance.role.id),
                'role_name': instance.role.name,
                'scope_type': instance.scope_type.model if instance.scope_type else None,
                'scope_id': instance.scope_id
            }
        )


@receiver(post_delete, sender=UserRole)
def log_role_revocation(sender, instance, **kwargs):
    """Log role revocations."""
    logger.info(
        f"Role revoked",
        extra={
            'user_id': str(instance.user.id),
            'username': instance.user.username,
            'role_id': str(instance.role.id),
            'role_name': instance.role.name,
            'event_type': 'role_revoked'
        }
    )


@receiver(post_save, sender=DataAccessPolicy)
def log_policy_changes(sender, instance, created, **kwargs):
    """Log data access policy changes."""
    action = 'created' if created else 'updated'
    
    logger.info(
        f"Data access policy {action}",
        extra={
            'policy_id': str(instance.id),
            'policy_name': instance.name,
            'policy_type': instance.policy_type,
            'resource_type': instance.resource_type,
            'resource_identifier': instance.resource_identifier,
            'created_by': instance.created_by.username if instance.created_by else 'system',
            'event_type': f'policy_{action}'
        }
    )


@receiver(post_delete, sender=DataAccessPolicy)
def log_policy_deletion(sender, instance, **kwargs):
    """Log data access policy deletions."""
    logger.info(
        f"Data access policy deleted",
        extra={
            'policy_id': str(instance.id),
            'policy_name': instance.name,
            'policy_type': instance.policy_type,
            'event_type': 'policy_deleted'
        }
    )


@receiver(post_save, sender=SecurityContext)
def log_security_context_creation(sender, instance, created, **kwargs):
    """Log security context creation."""
    if created:
        logger.info(
            f"Security context created",
            extra={
                'user_id': str(instance.user.id),
                'username': instance.user.username,
                'session_id': instance.session_id,
                'ip_address': instance.ip_address,
                'effective_roles': len(instance.effective_roles),
                'event_type': 'security_context_created'
            }
        )


@receiver(pre_save, sender=User)
def log_user_changes(sender, instance, **kwargs):
    """Log significant user account changes."""
    if instance.pk:  # Only for existing users
        try:
            old_instance = User.objects.get(pk=instance.pk)
            
            # Log status changes
            if old_instance.is_active != instance.is_active:
                status = 'activated' if instance.is_active else 'deactivated'
                logger.info(
                    f"User account {status}",
                    extra={
                        'user_id': str(instance.id),
                        'username': instance.username,
                        'event_type': f'user_{status}'
                    }
                )
            
            # Log department changes
            if old_instance.department != instance.department:
                logger.info(
                    f"User department changed",
                    extra={
                        'user_id': str(instance.id),
                        'username': instance.username,
                        'old_department': old_instance.department,
                        'new_department': instance.department,
                        'event_type': 'user_department_changed'
                    }
                )
        
        except User.DoesNotExist:
            pass  # New user, will be logged by post_save