from django.urls import path, include
from rest_framework.routers import DefaultRouter # تأكد من استيراد هذا
from rest_framework_simplejwt.views import (
    TokenRefreshView,
)
from .views import (
    RegisterView, 
    MyTokenObtainPairView,
    UserProfileView, 
    ChangePasswordView, 
    FavoriteListView, 
    FavoriteDeleteView,
    NotificationViewSet, # تأكد من استيراد الـ ViewSet الجديد
    RequestOTPView,
    VerifyOTPView,
    RequestEmailOTPView,
    VerifyEmailOTPView,
    SubmitIdentityView,
    SubmitShowroomIdentityView,
    ForgotPasswordRequestView,
    ForgotPasswordResetView,
    ServeIDCardView,
    AdminUserViewSet,
    SystemStatsView
)

# 1. تعريف الـ Router هنا (هذا السطر الذي كان ينقصك)
router = DefaultRouter()

# 2. تسجيل الـ ViewSets (الإشعارات والإدارة)
router.register(r'notifications', NotificationViewSet, basename='notification')
router.register(r'list', AdminUserViewSet, basename='admin-user')

urlpatterns = [
    # روابط الـ Router (الإشعارات ستكون تحت api/users/notifications/)
    path('', include(router.urls)),

    # المصادقة (Auth)
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', MyTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'), 

    # الملف الشخصي (Profile)
    path('profile/', UserProfileView.as_view(), name='user-profile'), # Changed name
    path('stats/', SystemStatsView.as_view(), name='system-stats'), # Added new path
    path('change-password/', ChangePasswordView.as_view(), name='change-password'), # Changed name
    path('forgot-password/request/', ForgotPasswordRequestView.as_view(), name='forgot_password_request'),
    path('forgot-password/reset/', ForgotPasswordResetView.as_view(), name='forgot_password_reset'),

    # المفضلة (Favorites)
    path('favorites/', FavoriteListView.as_view(), name='favorites_list'), 
    path('favorites/<int:pk>/', FavoriteDeleteView.as_view(), name='favorites_delete'),

    # روابط التحقق من الإيميل
    path('email-otp/request/', RequestEmailOTPView.as_view(), name='email_otp_request'),
    path('email-otp/verify/', VerifyEmailOTPView.as_view(), name='email_otp_verify'),

    # رفع الهوية والهاتف
    path('identity/submit/', SubmitIdentityView.as_view(), name='identity_submit'),
    path('identity/submit-showroom/', SubmitShowroomIdentityView.as_view(), name='identity_submit_showroom'),
    path('id-card/<int:pk>/', ServeIDCardView.as_view(), name='id_card_serve'),

    # روابط التحقق من الهاتف
    path('otp/request/', RequestOTPView.as_view(), name='otp_request'),
    path('otp/verify/', VerifyOTPView.as_view(), name='otp_verify'),
]