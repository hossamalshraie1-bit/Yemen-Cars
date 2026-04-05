from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.html import format_html
from django.urls import path, reverse
from django.http import FileResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404
from django.utils.safestring import mark_safe
from .models import CustomUser, Favorite

class CustomUserAdmin(UserAdmin):
    model = CustomUser

    # 1. تخصيص الأعمدة التي تظهر في قائمة المستخدمين
    list_display = (
        'username', 
        'email', 
        'name', 
        'phone', 
        'showroom', 
        'is_email_verified', # حالة البريد
        'is_phone_verified', # حالة الهاتف
        'flag',             # حالة البطاقة
        'secure_id_card_link'   # دالة مخصصة لرابط الصورة الآمن
    )

    # 2. الفلاتر الجانبية (لفرز البيانات)
    list_filter = ('flag', 'is_email_verified', 'is_phone_verified', 'is_staff', 'is_superuser', 'showroom', 'date_joined')

    # 3. حقول البحث (Search Bar)
    search_fields = ('username', 'email', 'name', 'phone', 'showroom__name')

    # 4. ترتيب الحقول داخل صفحة التعديل (Edit Page)
    # نضيف حقولنا المخصصة (name, phone, flag, id_card_image, showroom)
    fieldsets = UserAdmin.fieldsets + (
        ('Personal Info (Custom)', {
            'fields': ('name', 'phone', 'showroom', 'is_email_verified', 'is_phone_verified', 'flag', 'id_card_image')
        }),
    )

    # ترتيب الحقول عند إضافة مستخدم جديد (Add Page)
    add_fieldsets = UserAdmin.add_fieldsets + (
        (None, {
            'classes': ('wide',),
            'fields': ('name', 'phone', 'email', 'showroom', 'flag', 'id_card_image'),
        }),
    )

    # --- دوال العرض المخصصة ---

    def is_verified_display(self, obj):
        """عرض حالة التوثيق كأيقونة صح أو خطأ"""
        if obj.flag:
            return mark_safe('<span style="color:green;">✔ Verified</span>')
        return mark_safe('<span style="color:red;">✘ Not Verified</span>')
    is_verified_display.short_description = 'Status'

    def secure_id_card_link(self, obj):
        """
        إنشاء زر يفتح الصورة من خلال View آمن بدلاً من الرابط المباشر.
        """
        if obj.id_card_image:
            # نقوم بإنشاء رابط يشير إلى دالة view_id_card الموجودة في الأسفل
            url = reverse('admin:view-id-card', args=[obj.pk])
            return format_html(
                '<a class="button" href="{}" target="_blank" style="background-color:#447e9b; color:white; padding:3px 8px; border-radius:3px;">View ID Card</a>', 
                url
            )
        return "No Document"
    secure_id_card_link.short_description = "ID Document"

    # --- الأمان والخصوصية: View خاص داخل الأدمن ---
    
    def get_urls(self):
        """
        إضافة URL خاص داخل لوحة التحكم لعرض الصورة.
        هذا الرابط محمي بصلاحيات الأدمن تلقائياً.
        """
        urls = super().get_urls()
        custom_urls = [
            path(
                'view-id-card/<int:user_id>/', 
                self.admin_site.admin_view(self.view_id_card_secure), 
                name='view-id-card'
            ),
        ]
        return custom_urls + urls

    def view_id_card_secure(self, request, user_id):
        """
        الدالة المسؤولة عن فتح الصورة المحفوظة في المجلد المحمي.
        تقوم بالتحقق من الصلاحيات ثم قراءة الملف وإرساله.
        """
        # التحقق: هل المستخدم الحالي (الادمن) لديه صلاحية رؤية المستخدمين؟
        if not request.user.has_perm('users.view_customuser'):
             return HttpResponseForbidden("You do not have permission to view this document.")

        user_obj = get_object_or_404(CustomUser, pk=user_id)
        
        if not user_obj.id_card_image:
            return HttpResponseForbidden("No image found for this user.")

        try:
            # فتح الملف من التخزين المحمي (Secure Storage)
            file_handle = user_obj.id_card_image.open('rb')
            response = FileResponse(file_handle, content_type='image/jpeg')
            return response
        except FileNotFoundError:
            return HttpResponseForbidden("File not found on server.")

    # --- إجراءات (Actions) ---
    
    actions = ['verify_selected_users', 'unverify_selected_users']

    def verify_selected_users(self, request, queryset):
        # تحديث جماعي للمستخدمين المحددين ليصبحوا موثقين
        rows_updated = queryset.update(flag=True)
        self.message_user(request, f"{rows_updated} users have been successfully verified.")
    verify_selected_users.short_description = "Verify selected users"

    def unverify_selected_users(self, request, queryset):
        rows_updated = queryset.update(flag=False)
        self.message_user(request, f"{rows_updated} users are now unverified.")
    unverify_selected_users.short_description = "Unverify selected users"


# تسجيل الموديلات
admin.site.register(CustomUser, CustomUserAdmin)

# إعدادات بسيطة لجدول المفضلة
@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ('user', 'car', 'created_at')
    search_fields = ('user__username', 'car__name')
    list_filter = ('created_at',)


from .models import Notification # تأكد من استيراد الموديل في أعلى الملف

# ---------------------------------------------------------
#  إعدادات لوحة تحكم الإشعارات (Notification Admin)
# ---------------------------------------------------------
@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """
    إدارة الإشعارات الداخلية للمنصة:
    - مراقبة التنبيهات المرسلة آلياً.
    - معرفة هل قرأ المستخدم الإشعار أم لا.
    - الوصول السريع للسيارة المرتبطة بالإشعار.
    """
    list_display = (
        'user_link', 
        'title', 
        'is_read_status', # أيقونة ملونة لحالة القراءة
        'car_link',       # رابط للسيارة المكتشفة
        'created_at'
    )
    
    list_filter = ('is_read', 'created_at')
    
    search_fields = (
        'user__username', 
        'user__name', 
        'title', 
        'message'
    )

    readonly_fields = ('created_at',)

    # إجراءات مخصصة (Actions)
    actions = ['mark_as_read', 'mark_as_unread']

    # --- دوال العرض المخصصة ---

    def user_link(self, obj):
        """رابط لبروفايل المستخدم صاحب الإشعار"""
        url = reverse("admin:users_customuser_change", args=[obj.user.id])
        return format_html('<a href="{}">👤 {}</a>', url, obj.user.username)
    user_link.short_description = "المستلم"

    def car_link(self, obj):
        """رابط مباشر للسيارة التي تسببت في الإشعار"""
        if obj.car:
            url = reverse("admin:cars_car_change", args=[obj.car.id])
            return format_html('<a href="{}" target="_blank">🚗 {}</a>', url, obj.car.name)
        return "لا يوجد"
    car_link.short_description = "السيارة"

    def is_read_status(self, obj):
        """عرض أيقونة ملونة لحالة القراءة (نعم/لا)"""
        return obj.is_read
    is_read_status.boolean = True # يحولها لأيقونة صح/خطأ في دجانغو
    is_read_status.short_description = "تمت القراءة"

    # --- الإجراءات الجماعية (Admin Actions) ---

    def mark_as_read(self, request, queryset):
        queryset.update(is_read=True)
        self.message_user(request, "تم تمييز الإشعارات المحددة كمقروءة.")
    mark_as_read.short_description = "تمييز كمقروء"

    def mark_as_unread(self, request, queryset):
        queryset.update(is_read=False)
        self.message_user(request, "تم إعادة الإشعارات المحددة كغير مقروءة.")
    mark_as_unread.short_description = "تمييز كغير مقروء"