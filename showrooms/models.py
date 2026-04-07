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
    logo_url = models.URLField(max_length=500, blank=True, null=True, verbose_name="رابط اللوجو الخارجي")

    # رقم السجل التجاري (CRN)
    # يجب أن يكون فريداً (Unique) لضمان عدم تسجيل نفس المعرض مرتين
    crn = models.CharField(max_length=50, unique=True, verbose_name="CRN (Commercial Registration Number)")
    
    # حقل السجل التجاري (ملف محلي للمعالجة + تشفير Base64 للثبات)
    crn_document = models.FileField(storage=private_storage, upload_to=showroom_doc_path, blank=True, null=True, verbose_name="ملف السجل التجاري")
    crn_document_base64 = models.TextField(blank=True, null=True, verbose_name="السجل التجاري (مشفر بموقع آمن)")

    def save(self, *args, **kwargs):
        from utils import upload_to_imgbb, convert_image_to_base64
        
        # 1. فحص التغييرات للوجو (رفع لـ ImgBB)
        is_new_logo = False
        if self.image:
            if not self.pk:
                is_new_logo = True
            else:
                try:
                    old_instance = Showroom.objects.get(pk=self.pk)
                    if old_instance.image != self.image:
                        is_new_logo = True
                except Showroom.DoesNotExist:
                    is_new_logo = True

        if is_new_logo:
            new_img = compress_image(self.image, quality=80)
            if new_img:
                self.image = new_img
                try:
                    url = upload_to_imgbb(self.image)
                    if url:
                        self.logo_url = url
                except Exception as e:
                    print(f"Error uploading showroom logo to ImgBB: {e}")

        # 2. فحص التغييرات للسجل التجاري (تحويل لـ Base64)
        is_new_doc = False
        if self.crn_document:
            if not self.pk:
                is_new_doc = True
            else:
                try:
                    old_instance = Showroom.objects.get(pk=self.pk)
                    if old_instance.crn_document != self.crn_document:
                        is_new_doc = True
                except Showroom.DoesNotExist:
                    is_new_doc = True
        
        if is_new_doc:
             # نقوم بتحويله لـ Base64 لكي يحفظ في الحقل النصي للأبد
             self.crn_document_base64 = convert_image_to_base64(self.crn_document)

        super().save(*args, **kwargs)



    # حالة موافقة الإدارة على المعرض
    is_approved = models.BooleanField(default=False, verbose_name="معرض معتمد من الإدارة")

    # حقول إضافية للنظام
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاريخ الإنشاء")


    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Showroom"
        verbose_name_plural = "Showrooms"
        ordering = ['-created_at']