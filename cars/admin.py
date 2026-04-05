from django.contrib import admin
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.db.models import Count
from .models import Car, CarImage

# ---------------------------------------------------------
#  إعدادات عرض الصور المرفقة (Inline Images)
# ---------------------------------------------------------
class CarImageInline(admin.TabularInline):
    """
    يتيح إضافة صور متعددة للسيارة من داخل صفحة السيارة نفسها.
    مع ميزة معاينة الصورة قبل الحفظ.
    """
    model = CarImage
    extra = 1  # عدد الخانات الفارغة
    readonly_fields = ('image_preview',)  # حقل للقراءة فقط يعرض الصورة

    def image_preview(self, obj):
        # التأكد من وجود صورة لعرضها
        if obj.image:
            return format_html(
                '<img src="{}" style="width: 100px; height: auto; border-radius: 5px; border: 1px solid #ccc;" />',
                obj.image.url
            )
        return "No Image"
    
    image_preview.short_description = "Preview"


# ---------------------------------------------------------
#  إعدادات لوحة تحكم السيارات (Car Admin)
# ---------------------------------------------------------
class CarAdmin(admin.ModelAdmin):
    # 1. الأعمدة التي تظهر في القائمة الرئيسية
    list_display = (
        'get_main_thumbnail', # صورة مصغرة
        'name', 
        'model', 
        'type', 
        'price_formatted',    # السعر مع العملة
        'owner_or_showroom',  # المالك (معرض أو شخص)
        'status_badge',       # حالة التفاوض ملونة
        'import_badge'        # حالة الاستيراد
    )

    # 2. روابط للدخول للتعديل (الضغط على الصورة أو الاسم يفتح التعديل)
    list_display_links = ('get_main_thumbnail', 'name')

    # 3. الفلاتر الجانبية (لتحليل البيانات بسرعة)
    list_filter = (
        ('showroom', admin.RelatedOnlyFieldListFilter), # يظهر فقط المعارض التي لديها سيارات
        'type', 
        'model', 
        'is_negotiable', 
        'import_status', 
        'gasoline_type'
    )

    # 4. البحث المتقدم (يشمل اسم السيارة، اسم المالك، اسم المعرض)
    search_fields = (
        'name', 
        'description', 
        'owner__username', 
        'owner__phone', 
        'showroom__name'
    )

    # 5. تحسين الأداء (Autocomplete): 
    # هام جداً إذا كان لديك آلاف المستخدمين، يمنع تحميل القائمة المنسدلة بالكامل
    autocomplete_fields = ['owner', 'showroom']

    # 6. تقسيم الصفحة إلى أقسام منظمة (Tabs/Sections)
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'type', 'model', 'color', 'description')
        }),
        ('Pricing & Status', {
            'fields': ('price', 'is_negotiable', 'import_status', 'customs')
        }),
        ('Technical Specs', {
            'fields': ('gasoline_type', 'drive_type'),
            'classes': ('collapse',) # يمكن طي هذا القسم لتوفير المساحة
        }),
        ('Ownership (Select One)', {
            'fields': ('showroom', 'owner'),
            'description': 'حدد إما معرضاً أو مالكاً فردياً (ليس كلاهما).'
        }),
    )

    # دمج كلاس الصور
    inlines = [CarImageInline]
    
    # عدد العناصر في الصفحة الواحدة
    list_per_page = 20

    # ---------------------------------------------------------
    #  دوال مخصصة للعرض (Custom Display Methods)
    # ---------------------------------------------------------

    def get_main_thumbnail(self, obj):
        """جلب الصورة الأولى للسيارة لعرضها في القائمة"""
        first_image = obj.images.first() # images هو related_name في الموديل
        if first_image and first_image.image:
            return format_html(
                '<img src="{}" style="width: 60px; height: 40px; object-fit: cover; border-radius: 4px;" />',
                first_image.image.url
            )
        return mark_safe('<span style="color: #999;">No Image</span>')
    get_main_thumbnail.short_description = "Image"

    # def price_formatted(self, obj):
    #     """تنسيق السعر بإضافة الفواصل والعملة"""
    #     return f"{obj.price:,.0f} YER" # أو USD حسب العملة
    # price_formatted.short_description = "Price"
    # price_formatted.admin_order_field = 'price' # لتمكين الترتيب حسب السعر

    def price_formatted(self, obj):
        """تنسيق السعر مع التحقق من عدم وجود قيمة فارغة"""
        if obj.price is not None:
            return f"{obj.price:,.0f} YER"
        return "0 YER"
    price_formatted.short_description = "Price"
    price_formatted.admin_order_field = 'price'

    def owner_or_showroom(self, obj):
        """تحديد المالك مع التحقق من القيم"""
        if obj.showroom:
            return format_html('🏢 <b>{}</b>', obj.showroom.name)
        elif obj.owner and hasattr(obj.owner, 'name'):
            return format_html('👤 {}', obj.owner.name)
        return "---"
    owner_or_showroom.short_description = "Owner/Showroom"

    def owner_or_showroom(self, obj):
        """تحديد لمن تتبع السيارة"""
        if obj.showroom:
            return format_html('🏢 <b>{}</b>', obj.showroom.name)
        elif obj.owner:
            return format_html('👤 {}', obj.owner.name)
        return "Unknown"
    owner_or_showroom.short_description = "Owner/Showroom"

    # def status_badge(self, obj):
    #     """عرض حالة التفاوض بلون مميز"""
    #     if obj.is_negotiable:
    #         return format_html(
    #             '<span style="background-color: #d4edda; color: #155724; padding: 3px 8px; border-radius: 10px; font-size: 11px;">Negotiable</span>'
    #         )
    #     return format_html(
    #         '<span style="background-color: #f8d7da; color: #721c24; padding: 3px 8px; border-radius: 10px; font-size: 11px;">Fixed Price</span>'
    #     )
    # status_badge.short_description = "Status"
    # status_badge.boolean = True # يسمح بالفرز

    def status_badge(self, obj):
        """عرض حالة التفاوض بلون مميز"""
        if obj.is_negotiable:
            return mark_safe(
                '<span style="background-color: #d4edda; color: #155724; padding: 3px 8px; border-radius: 10px; font-size: 11px; font-weight: bold;">Negotiable</span>'
            )
        return mark_safe(
            '<span style="background-color: #f8d7da; color: #721c24; padding: 3px 8px; border-radius: 10px; font-size: 11px; font-weight: bold;">Fixed Price</span>'
        )
    
    status_badge.short_description = "Negotiability"
    # احذف هذا السطر: status_badge.boolean = True  <-- هذا هو سبب المشكلة

    def import_badge(self, obj):
        return obj.import_status
    import_badge.short_description = "Import"


# تسجيل الموديل
admin.site.register(Car, CarAdmin)

# ملاحظة: لا نسجل CarImage هنا لأننا قمنا بدمجه داخل CarAdmin