from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import mark_safe
import datetime
from .models import Reservation

# ---------------------------------------------------------
#  إعدادات لوحة تحكم الطلبات (Request Admin)
# ---------------------------------------------------------
class ReservationAdmin(admin.ModelAdmin):
    list_display = (
        'user_link',       # اسم صاحب الطلب مع رابط لملفه
        'car_spec_display',# مواصفات السيارة المطلوبة
        'created_at_formatted', # تاريخ الطلب
        'days_remaining',  # عداد تنازلي للأيام المتبقية
        'status_badge',    # حالة الطلب (نشط/منتهي)
        'check_match_link' # زر للبحث عن سيارة مطابقة في المخزون
    )

    list_filter = (
        'type', 
        'created_at', 
        'color'
    )

    search_fields = (
        'user__username', 
        'user__phone', 
        'name', 
        'model'
    )

    readonly_fields = ('created_at', 'days_remaining_detail')

    fieldsets = (
        ('Customer Info', {
            'fields': ('user', 'created_at')
        }),
        ('Car Specifications', {
            'fields': (('name', 'model'), ('type', 'color'))
        }),
        ('Request Status', {
            'fields': ('days_remaining_detail',),
            'description': 'الطلبات تحذف تلقائياً أو يدوياً بعد مرور 90 يوماً.'
        }),
    )

    # إجراءات مخصصة (Actions)
    actions = ['delete_expired_requests']

    # --- دوال العرض المخصصة ---

    @admin.display(description="Customer")
    def user_link(self, obj):
        """رابط ينقل المشرف لصفحة المستخدم صاحب الطلب"""
        url = reverse("admin:users_customuser_change", args=[obj.user.id])
        return format_html('<a href="{}">👤 {}</a>', url, obj.user.username)

    @admin.display(description="Requested Car")
    def car_spec_display(self, obj):
        """عرض المواصفات بشكل مدمج"""
        return f"{obj.name} - {obj.model} ({obj.color})"

    @admin.display(description="Date")
    def created_at_formatted(self, obj):
        return obj.created_at.strftime("%Y-%m-%d")

    @admin.display(description="Status")
    def status_badge(self, obj):
        """عرض حالة الصلاحية (نشط / منتهي)"""
        if obj.is_expired:
            return mark_safe(
                '<span style="background-color: #f8d7da; color: #721c24; padding: 3px 8px; border-radius: 10px; font-weight: bold;">Expired</span>'
            )
        return mark_safe(
            '<span style="background-color: #d4edda; color: #155724; padding: 3px 8px; border-radius: 10px; font-weight: bold;">Active</span>'
        )

    @admin.display(description="Time Left")
    def days_remaining(self, obj):
        """حساب وعرض الأيام المتبقية قبل الحذف"""
        # التصحيح: التحقق مما إذا كان الطلب جديداً ولم يحفظ بعد
        if not obj or not obj.created_at:
            return "Calculation starts after saving"

        expiration_date = obj.created_at + datetime.timedelta(days=90)
        remaining = expiration_date - timezone.now()
        
        if remaining.days < 0:
            return "0 days"
        
        # تلوين الرقم بالأحمر إذا بقي أقل من 10 أيام
        color = "red" if remaining.days < 10 else "black"
        return format_html('<span style="color: {}; font-weight: bold;">{} days</span>', color, remaining.days)

    @admin.display(description="Time until expiration")
    def days_remaining_detail(self, obj):
        return self.days_remaining(obj)

    @admin.display(description="Match?")
    def check_match_link(self, obj):
        """
        ميزة ذكية: زر يقوم بالبحث في جدول السيارات الموجودة حالياً
        عن سيارات بنفس اسم السيارة المطلوبة.
        """
        # بناء رابط البحث في جدول السيارات
        url = reverse("admin:cars_car_changelist") + f"?q={obj.name}"
        return format_html(
            '<a href="{}" target="_blank" style="background-color: #447e9b; color: white; padding: 3px 8px; border-radius: 4px; text-decoration: none;">🔍 Search Inventory</a>',
            url
        )

    # --- الإجراءات (Actions Logic) ---

    @admin.action(description="Cleanup: Delete expired requests (>3 months)")
    def delete_expired_requests(self, request, queryset):
        """
        زر لحذف جميع الطلبات المنتهية (التي مر عليها 90 يوم) دفعة واحدة.
        """
        # حساب تاريخ قبل 90 يوم
        cutoff_date = timezone.now() - datetime.timedelta(days=90)
        
        # البحث عن الطلبات القديمة ضمن المجموعة المختارة
        expired_count = queryset.filter(created_at__lt=cutoff_date).count()
        
        if expired_count > 0:
            queryset.filter(created_at__lt=cutoff_date).delete()
            self.message_user(request, f"Successfully deleted {expired_count} expired requests.")
        else:
            self.message_user(request, "No expired requests found in selection.", level='warning')


admin.site.register(Reservation, ReservationAdmin)