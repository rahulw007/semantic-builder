from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    SourceTableViewSet, DimensionDefinitionViewSet, MetricDefinitionViewSet,
    RelationshipViewSet, CatalogVersionViewSet, AuditLogViewSet, 
    SpecificationViewSet, CatalogDiscoveryViewSet, ValidationViewSet
)

router = DefaultRouter()
router.register(r'sources', SourceTableViewSet)
router.register(r'dimensions', DimensionDefinitionViewSet)
router.register(r'metrics', MetricDefinitionViewSet)
router.register(r'relationships', RelationshipViewSet)
router.register(r'versions', CatalogVersionViewSet)
router.register(r'audit', AuditLogViewSet)
router.register(r'specifications', SpecificationViewSet, basename='specification')
router.register(r'discovery', CatalogDiscoveryViewSet, basename='discovery')
router.register(r'validation', ValidationViewSet, basename='validation')

urlpatterns = [
    path('', include(router.urls)),
]