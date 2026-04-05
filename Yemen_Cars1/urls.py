from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from django.views.static import serve
from django.urls import re_path

urlpatterns = [
    # 1. لوحة تحكم الإدارة (تم تغيير المسار الافتراضي لأسباب أمنية لمنع هجمات التخمين)
    path('yemen-secure-admin-404/', admin.site.urls),

    # واجهات المدير العام المخصصة عبر الـ API
    path('api/admin/', include('users.admin_urls')),
    
    # 2. تطبيق المستخدمين (التسجيل، تسجيل الدخول، المفضلة، التوثيق)
    path('api/users/', include('users.urls')),
    
    # 3. تطبيق السيارات (عرض المخزون، البحث، الإضافة، الصور)
    path('api/cars/', include('cars.urls')),
    
    # 4. تطبيق المعارض (بيانات المعارض وتواصلهم)
    path('api/showrooms/', include('showrooms.urls')),
    
    # 5. تطبيق طلبات توفير السيارات (نظام الإشعارات والأرشفة)
    path('api/reservations/', include('reservation.urls')),
]

# --- إعدادات الملفات والوسائط ---

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
else:
    # خيار بديل لتقديم صور السيارات والميديا في وضع الإنتاج (Production) 
    # يتم استخدامه في حال عدم ربط التطبيق بخدمة تخزين سحابية مثل AWS S3
    urlpatterns += [
        # re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
        re_path(r'^static/(?P<path>.*)$', serve, {'document_root': settings.STATIC_ROOT}),
    ]

# ملاحظة أمنية: صور الهوية (Secure Docs) لا تظهر هنا لأننا قمنا بحمايتها 
# في ملف الأدمن والـ Views لضمان الخصوصية القصوى.