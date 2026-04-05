from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CarViewSet, CarImageViewSet

router = DefaultRouter()
router.register(r'inventory', CarViewSet, basename='car')
router.register(r'images', CarImageViewSet, basename='car-image')

urlpatterns = [
    path('', include(router.urls)),
]