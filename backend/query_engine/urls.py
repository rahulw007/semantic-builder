from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import QueryEngineViewSet

router = DefaultRouter()
router.register(r'', QueryEngineViewSet, basename='query-engine')

urlpatterns = [
    path('', include(router.urls)),
]