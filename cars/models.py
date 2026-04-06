from django.db import models
from utils import compress_image # استيراد الدالة من ملفك الجديد

# ملاحظة: نفترض أن التطبيقات الأخرى تسمى 'users' و 'showrooms'

class Car(models.Model):
    # الصفات الأساسية المستخرجة من المخطط
    name = models.CharField(max_length=255, verbose_name="Name")
    type = models.CharField(max_length=100, verbose_name="Type")  # مثل سيدان، دفع رباعي
    model = models.CharField(max_length=100, verbose_name="Model")  # سنة الموديل
    price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Price")
    color = models.CharField(max_length=50, verbose_name="Color")
    description = models.TextField(verbose_name="Discript")  # Discript في المخطط
    is_negotiable = models.BooleanField(default=False, verbose_name="Is Negotiable")
    
    STATUS_CHOICES = (
        ('available', 'متوفرة'),
        ('sold', 'مباعة'),
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='available', verbose_name="حالة السيارة")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاريخ الإضافة")
    
    # صفات المواصفات الفنية
    customs = models.BooleanField(default=False, verbose_name="Customs") # هل الجمارك مدفوعة؟ أو يمكن جعلها نص حسب الحاجة
    gasoline_type = models.CharField(max_length=50, verbose_name="Type Gasoline")
    drive_type = models.CharField(max_length=50, verbose_name="Type Drive")
    import_status = models.CharField(max_length=100, verbose_name="Import") # تم تغيير الاسم لأن import كلمة محجوزة
    
    # العلاقات (Relationships)
    
    # علاقة Owns: المعرض يمتلك العديد من السيارات (1:M)
    # نستخدم 'showrooms.Showroom' لأننا لم ننشئ موديل المعرض بعد
    showroom = models.ForeignKey(
        'showrooms.Showroom', 
        on_delete=models.CASCADE, 
        related_name='cars',
        null=True, blank=True,
        verbose_name="Showroom"
    )

    # علاقة Sale Order: المستخدم يعرض سيارة للبيع (1:M)
    # نستخدم 'users.CustomUser' (أو الاسم الذي ستختاره لموديل المستخدم)
    owner = models.ForeignKey(
        'users.CustomUser', 
        on_delete=models.CASCADE, 
        related_name='cars_for_sale',
        null=True, blank=True,
        verbose_name="Owner (User)"
    )

    def __str__(self):
        return f"{self.name} - {self.model}"

    class Meta:
        verbose_name = "Car"
        verbose_name_plural = "Cars"
        ordering = ['-created_at']


def car_image_path(instance, filename):
    """
    توليد مسار واسم ملف الصورة بناءً على معرف السيارة وترتيب الصورة.
    التنسيق المطلوب: carID_imageNumber (مثال: 4_1, 4_2)
    """
    import os
    ext = filename.split('.')[-1]
    car_id = instance.car.id
    
    # حساب رقم الصورة الحالية لهذه السيارة
    # نقوم بعد الصور المرتبطة حالياً ونضيف 1
    count = instance.car.images.count() + 1
    
    # إرجاع المسار الجديد
    return f'cars/images/{car_id}_{count}.{ext}'

class CarImage(models.Model):
    """
    تحويل الصفة متعددة القيم (Images) في مخطط ERD إلى جدول مستقل
    """
    car = models.ForeignKey(
        Car, 
        on_delete=models.CASCADE, 
        related_name='images',
        verbose_name="Car"
    )
    image = models.ImageField(upload_to=car_image_path, verbose_name="Image")
    external_url = models.URLField(max_length=500, blank=True, null=True, verbose_name="رابط الصورة الخارجي")

    def save(self, *args, **kwargs):
        from utils import upload_to_imgbb
        
        # التأكد مما إذا كانت الصورة قد تغيرت (للمنع من الرفع المتكرر لنفس الصورة)
        is_new_image = False
        if self.image:
            if not self.pk: # كائن جديد تماماً
                is_new_image = True
            else:
                old_instance = CarImage.objects.get(pk=self.pk)
                if old_instance.image != self.image:
                    is_new_image = True

        # 1. ضغط الصورة محلياً
        if is_new_image:
            new_img = compress_image(self.image, quality=70)
            if new_img:
                self.image = new_img
                
            # 2. رفع الصورة الجديدة فوراً إلى ImgBB وتحديث الرابط
            try:
                url = upload_to_imgbb(self.image)
                if url:
                    self.external_url = url
            except Exception as e:
                print(f"Error uploading to ImgBB: {e}")

        super().save(*args, **kwargs)



    def __str__(self):
        return f"Image for {self.car.name}"

    class Meta:
        verbose_name = "Car Image"
        verbose_name_plural = "Car Images"