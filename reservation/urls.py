from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import ReservationViewSet, AdminReservationViewSet

router = DefaultRouter()
router.register(r'my-requests', ReservationViewSet, basename='reservation')
router.register(r'admin-requests', AdminReservationViewSet, basename='admin-reservation')

urlpatterns = [
    path('', include(router.urls)),
]