"""
URL configuration for semantic_platform project.
"""
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/auth/', include('authentication.urls')),
    path('api/v1/catalog/', include('catalog.urls')),
    path('api/v1/query/', include('query_engine.urls')),
    path('api/v1/ai/', include('ai_service.urls')),
    path('monitoring/', include('monitoring.urls')),
    path('accounts/', include('allauth.urls')),
]