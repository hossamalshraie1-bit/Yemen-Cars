from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import ShowroomViewSet, ServeShowroomDocumentView

router = DefaultRouter()
router.register(r'all', ShowroomViewSet, basename='showroom')

urlpatterns = [
    path('', include(router.urls)),
    path('documents/<int:pk>/', ServeShowroomDocumentView.as_view(), name='showroom_document_serve'),
]
