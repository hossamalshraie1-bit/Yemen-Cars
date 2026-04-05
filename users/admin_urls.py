from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .admin_views import AdminUserViewSet, AdminShowroomViewSet, AdminCarViewSet, AdminDashboardStatsView

router = DefaultRouter()
router.register(r'users', AdminUserViewSet, basename='admin-users')
router.register(r'showrooms', AdminShowroomViewSet, basename='admin-showrooms')
router.register(r'cars', AdminCarViewSet, basename='admin-cars')
router.register(r'stats', AdminDashboardStatsView, basename='admin-stats')

urlpatterns = [
    path('', include(router.urls)),
]
