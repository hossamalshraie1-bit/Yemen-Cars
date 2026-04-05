from django.db import models
from utils import compress_image
from users.models import private_storage # استيراد المجلد الآمن

def showroom_logo_path(instance, filename):
    """
    توليد مسار واسم ملف الشعار بناءً على معرف المعرض واسمه.
    التنسيق المطلوب: id_showroomName (مثال: 5_Showroom_Name)
    """
    import os
    ext = filename.split('.')[-1]
    safe_name = instance.name.replace(" ", "_")
    
    # إذا كان المعرض جديداً ولم يتم توليد ID بعد، نستخدم الـ CRN كمعرف فريد مؤقت
    identifier = instance.id if instance.id else instance.crn
    
    return f'showrooms/logos/{identifier}_{safe_name}.{ext}'

def showroom_doc_path(instance, filename):
    """
    توليد مسار واسم ملف السجل التجاري بنفس التنسيق المنظم.
    """
    import os
    ext = filename.split('.')[-1]
    safe_name = instance.name.replace(" ", "_")
    identifier = instance.id if instance.id else instance.crn
    return f'showrooms/documents/{identifier}_{safe_name}.{ext}'

class Showroom(models.Model):
    """
    موديل المعرض يمثل الجهة التي تعرض السيارات.
    """
    # الصفات المستخرجة من المخطط
    name = models.CharField(max_length=255, verbose_name="Showroom Name")
    
    # أرقام التواصل (جعلت الثاني اختيارياً لأنه قد لا يتوفر دائماً)
    phone1 = models.CharField(max_length=20, verbose_name="Phone 1")
    phone2 = models.CharField(max_length=20, blank=True, null=True, verbose_name="Phone 2")
    
    # الموقع: يمكن أن يكون نصاً للعنوان أو رابط خرائط جوجل
    location = models.CharField(max_length=255, verbose_name="Location")
    
    # صورة المعرض (اللوجو أو الواجهة)
    image = models.ImageField(upload_to=showroom_logo_path, verbose_name="Showroom Image")

    def save(self, *args, **kwargs):
        if self.image:
            new_img = compress_image(self.image, quality=80)
            if new_img:
                self.image = new_img
        super().save(*args, **kwargs)
    
    # رقم السجل التجاري (CRN)
    # يجب أن يكون فريداً (Unique) لضمان عدم تسجيل نفس المعرض مرتين
    crn = models.CharField(max_length=50, unique=True, verbose_name="CRN (Commercial Registration Number)")
    
    # حقل السجل التجاري كملف محمي للتوثيق (صورة أو PDF)
    crn_document = models.FileField(storage=private_storage, upload_to=showroom_doc_path, blank=True, null=True, verbose_name="CRN Document File")

    # حالة موافقة الإدارة على المعرض
    is_approved = models.BooleanField(default=False, verbose_name="معرض معتمد من الإدارة")

    # حقول إضافية مفيدة لا تظهر في الرسم لكنها مهمة للنظام
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Created At")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Showroom"
        verbose_name_plural = "Showrooms"
        ordering = ['-created_at']