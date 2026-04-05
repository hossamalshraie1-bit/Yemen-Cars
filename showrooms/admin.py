from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from django.db.models import Count
from django.utils.safestring import mark_safe
from .models import Showroom

# نحتاج استيراد موديل السيارات لعرضها داخل صفحة المعرض
# نستخدم try/except لتجنب مشاكل الاستيراد الدائري إذا حدثت
try:
    from cars.models import Car
except ImportError:
    Car = None

# ---------------------------------------------------------
#  عرض السيارات التابعة للمعرض داخل صفحته (Inline)
# ---------------------------------------------------------
class CarInline(admin.TabularInline):
    """
    يظهر قائمة السيارات داخل صفحة المعرض كجدول للقراءة فقط.
    """
    model = Car
    fields = ('get_car_preview', 'name', 'model', 'price', 'is_negotiable')
    readonly_fields = ('get_car_preview', 'name', 'model', 'price', 'is_negotiable')
    extra = 0  # لا نريد إضافة سيارات من هنا (الأفضل من قسم السيارات)
    can_delete = False # منع الحذف من هنا للأمان
    show_change_link = True # زر ينقلك لصفحة تعديل السيارة
    verbose_name = "Car in Inventory"
    verbose_name_plural = "Showroom Inventory"

    def get_car_preview(self, obj):
        # محاولة عرض صورة السيارة
        first_img = obj.images.first()
        if first_img:
            return format_html('<img src="{}" style="width: 50px; height: 35px; border-radius:3px;" />', first_img.image.url)
        return "No Image"
    get_car_preview.short_description = "Image"


# ---------------------------------------------------------
#  إعدادات لوحة تحكم المعارض (Showroom Admin)
# ---------------------------------------------------------
class ShowroomAdmin(admin.ModelAdmin):
    list_display = (
        'logo_preview', 
        'name', 
        'phones_display', 
        'location_link', 
        'crn', 
        'is_approved', # حالة الاعتماد
        'secure_crn_link', # رابط السجل الآمن
        'cars_count_badge' # عداد السيارات
    )
    
    # أهم سطر لحل مشكلتك الحالية (يسمح للسيارات بالبحث عن المعرض)
    search_fields = ('name', 'location', 'phone1', 'crn')
    
    list_filter = ('is_approved', 'location', 'created_at')
    
    readonly_fields = ('logo_preview_large',)

    # ترتيب الحقول في صفحة التعديل
    fieldsets = (
        ('Identity', {
            'fields': (('name', 'crn'), 'is_approved', 'logo_preview_large', 'image', 'crn_document')
        }),
        ('Contact Info', {
            'fields': ('phone1', 'phone2', 'location')
        }),
    )

    inlines = [CarInline] # ربط قائمة السيارات

    # لجلب عدد السيارات بكفاءة عالية (Query Optimization)
    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        queryset = queryset.annotate(cars_count=Count('cars'))
        return queryset

    # --- دوال العرض المخصصة ---

    def logo_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width: 50px; height: 50px; object-fit: contain; background-color:#f0f0f0; border-radius: 5px; border: 1px solid #ddd;" />',
                obj.image.url
            )
        return "No Logo"
    logo_preview.short_description = "Logo"

    def logo_preview_large(self, obj):
        """عرض الشعار بحجم كبير داخل صفحة التعديل"""
        if obj.image:
            return format_html(
                '<img src="{}" style="max-width: 200px; max-height: 200px; border-radius: 10px; margin-bottom: 10px;" />',
                obj.image.url
            )
        return ""
    logo_preview_large.short_description = "Current Logo"

    def phones_display(self, obj):
        """دمج رقمي الهاتف في حقل واحد"""
        p1 = f"📞 {obj.phone1}"
        p2 = f" / {obj.phone2}" if obj.phone2 else ""
        return f"{p1}{p2}"
    phones_display.short_description = "Contact Phones"

    def location_link(self, obj):
        """رابط يفتح خرائط جوجل للبحث عن الموقع"""
        if obj.location:
            # رابط بحث جوجل مابس
            url = f"https://www.google.com/maps/search/?api=1&query={obj.location}"
            return format_html(
                '<a href="{}" target="_blank" style="color: #447e9b; font-weight: bold;">📍 {}</a>',
                url, obj.location
            )
        return "-"
    location_link.short_description = "Location (Map)"

    def cars_count_badge(self, obj):
        """عرض عدد السيارات كشارة ملونة"""
        count = obj.cars_count
        color = "green" if count > 0 else "red"
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 10px; font-weight: bold;">{} Cars</span>',
            color, count
        )
    cars_count_badge.short_description = "Inventory Count"
    cars_count_badge.admin_order_field = 'cars_count' # يسمح بالترتيب حسب العدد

    def secure_crn_link(self, obj):
        """رابط آمن لمشاهدة السجل التجاري"""
        if obj.crn_document:
            url = reverse('admin:view-crn-doc', args=[obj.pk])
            return format_html(
                '<a class="button" href="{}" target="_blank" style="background-color:#447e9b; color:white; padding:3px 8px; border-radius:3px;">View CRN</a>', 
                url
            )
        return "No Document"
    secure_crn_link.short_description = "CRN Document"

    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path('view-crn-doc/<int:showroom_id>/', self.admin_site.admin_view(self.view_crn_secure), name='view-crn-doc'),
        ]
        return custom_urls + urls

    def view_crn_secure(self, request, showroom_id):
        from django.http import FileResponse, HttpResponseForbidden
        from django.shortcuts import get_object_or_404
        if not request.user.is_staff:
             return HttpResponseForbidden("Permission Denied")
        showroom = get_object_or_404(Showroom, pk=showroom_id)
        if not showroom.crn_document:
            return HttpResponseForbidden("No document")
        file_handle = showroom.crn_document.open('rb')
        return FileResponse(file_handle)

admin.site.register(Showroom, ShowroomAdmin)