"""
URL configuration for monitoring endpoints.
"""

from django.urls import path
from . import views

app_name = 'monitoring'

urlpatterns = [
    path('metrics/', views.metrics_view, name='metrics'),
    path('health/', views.health_view, name='health'),
    path('ready/', views.readiness_view, name='readiness'),
    path('alive/', views.liveness_view, name='liveness'),
    path('status/', views.SystemStatusView.as_view(), name='system_status'),
]