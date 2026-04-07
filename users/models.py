import os
import random
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.files.storage import FileSystemStorage
from django.conf import settings
from django.utils import timezone
import datetime
from django.core.mail import send_mail # تم إضافة مكتبة إرسال البريد

# في أعلى الملف، حدث الاستيراد
from utils import compress_image, send_sms_gateway, send_custom_email_otp # إضافة دوال الإرسال المخصصة

# --- إعدادات التخزين المحمي لصور الهوية ---
PRIVATE_STORAGE_ROOT = os.path.join(settings.BASE_DIR, 'secure_docs')
private_storage = FileSystemStorage(location=PRIVATE_STORAGE_ROOT)

def get_id_card_filename(instance, filename):
    """تسمية صورة الهوية برقم ID المستخدم والاسم الكامل لحمايتها وتنظيمها"""
    ext = filename.split('.')[-1]
    # تنظيف الاسم من المسافات
    safe_name = instance.name.replace(" ", "_") if instance.name else "user"
    
    if instance.pk:
        new_filename = f"{instance.pk}_{safe_name}.{ext}"
    else:
        # للمستخدمين الجدد قبل الحفظ
        new_filename = f"new_{instance.username}_{safe_name}.{ext}"
    
    return new_filename

class CustomUser(AbstractUser):
    """
    موديل المستخدم المطور ليشمل:
    1. توثيق الهوية بالصور (المجلد المحمي).
    2. نظام التحقق بالهاتف (OTP) عالي الأمان.
    """
    name = models.CharField(max_length=255, verbose_name="الاسم الكامل")
    phone = models.CharField(max_length=20, unique=True, null=True, blank=True, verbose_name="رقم الهاتف")
    
    # حقل التأكد هل الهوية (البطاقة الشخصية) مثبتة أم لا (من قبل الأدمن)
    flag = models.BooleanField(default=False, verbose_name="هوية مثبتة من الإدارة")

    # --- حقول التحقق من البريد (Email) ---
    is_email_verified = models.BooleanField(default=False, verbose_name="بريد إلكتروني مفعل")
    email_otp = models.CharField(max_length=6, blank=True, null=True, verbose_name="رمز تحقق البريد")

    # --- حقول الـ OTP للموبايل ---
    is_phone_verified = models.BooleanField(default=False, verbose_name="رقم هاتف مفعل")
    phone_otp = models.CharField(max_length=6, blank=True, null=True, verbose_name="رمز التحقق")
    otp_created_at = models.DateTimeField(blank=True, null=True, verbose_name="وقت توليد الرمز")

    id_card_image = models.ImageField(
        storage=private_storage,
        upload_to=get_id_card_filename,
        blank=True, 
        null=True, 
        verbose_name="صورة البطاقة الشخصية"
    )
    id_card_base64 = models.TextField(blank=True, null=True, verbose_name="صورة البطاقة (مشفرة آمنة)")

    def save(self, *args, **kwargs):
        from utils import convert_image_to_base64
        # ضغط صور الهويات بجودة 85 فقط إذا تمت إضافتها أو تغييرها
        is_new_image = False
        if self.id_card_image:
            is_new_image = True
            if self.pk:
                try:
                    old_obj = CustomUser.objects.get(pk=self.pk)
                    if old_obj.id_card_image == self.id_card_image:
                        is_new_image = False
                except CustomUser.DoesNotExist:
                    pass
        
        if is_new_image:
            new_img = compress_image(self.id_card_image, quality=85)
            if new_img:
                self.id_card_image = new_img
                # تحويلها لـ Base64 لضمان بقائها في قاعدة البيانات للأبد
                try:
                    self.id_card_base64 = convert_image_to_base64(self.id_card_image)
                except Exception as e:
                    print(f"Error converting ID to base64: {e}")
                
        super().save(*args, **kwargs)

    # --- منطق الـ OTP البرمجي للبريد ---
    def generate_and_send_email_otp(self, context="reset_password"):
        otp = str(random.randint(100000, 999999))
        self.email_otp = otp
        self.otp_created_at = timezone.now()
        self.save()

        # طباعة للاختبار المحلي
        if getattr(settings, 'DEBUG', False):
            print("\n" + "="*50)
            print(f"جاري إرسال Email إلى البريد: {self.email} ({context})")
            print(f"رمز التحقق الخاص بك هو: {otp}")
            print("="*50 + "\n")

        # إرسال البريد عبر دالة مخصصة
        send_custom_email_otp(self.email, otp, context=context)

    def verify_email_otp(self, input_otp):
        if not self.email_otp or not self.otp_created_at:
            return False, "لم يتم طلب رمز تحقق لهذا البريد."
        time_limit = self.otp_created_at + datetime.timedelta(minutes=5)
        if timezone.now() > time_limit:
            return False, "انتهت صلاحية الرمز."
        if self.email_otp == input_otp:
            self.is_email_verified = True
            self.is_active = True # تفعيل الحساب الآن للسماح بتسجيل الدخول
            self.email_otp = None
            self.save()
            return True, "تم تفعيل البريد الإلكتروني بنجاح."
        return False, "رمز التحقق غير صحيح."
    
    showroom = models.ForeignKey(
        'showrooms.Showroom',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='managers',
        verbose_name="المعرض التابع له"
    )

    # --- منطق الـ OTP البرمجي ---

    def generate_and_send_otp(self):
        """
        1. توليد رمز مكون من 6 أرقام عشوائية.
        2. تخزينه مع توقيت الإنشاء.
        3. طباعته في التيرمينال (المحاكاة).
        """
        otp = str(random.randint(100000, 999999)) # توليد رمز قوي
        self.phone_otp = otp
        self.otp_created_at = timezone.now()
        self.save()

        # المحاكاة البرمجية لإرسال الرسائل (سيظهر في نافذة السيرفر السوداء)
        print("\n" + "="*50)
        print(f"جاري إرسال SMS للرقم: {self.phone}")
        print(f"رمز التحقق الخاص بك هو: {otp}")
        print(f"ملاحظة: الرمز صالح لمدة 5 دقائق فقط.")
        print("="*50 + "\n")

        # صياغة رسالة احترافية
        message = f"رمز التحقق الخاص بك لتطبيق سيارات اليمن هو: {otp}. صالح لمدة 5 دقائق."

        # هنا مستقبلاً نقوم بربط الـ API الخاص بشركة الاتصالات
        # send_sms_via_gateway(self.phone, otp)
        # استدعاء دالة الإرسال الحقيقية
        send_sms_gateway(self.phone, message)

    def verify_otp(self, input_otp):
        """
        التحقق من صحة الرمز ومن أنه لم تنتهي صلاحيته (5 دقائق).
        """
        if not self.phone_otp or not self.otp_created_at:
            return False, "لم يتم طلب رمز تحقق لهذا الرقم."

        # حساب الفرق الزمني
        time_limit = self.otp_created_at + datetime.timedelta(minutes=5)
        if timezone.now() > time_limit:
            return False, "انتهت صلاحية الرمز (مر أكثر من 5 دقائق)."

        # التأكد من مطابقة الرمز
        if self.phone_otp == input_otp:
            self.is_phone_verified = True
            self.phone_otp = None # مسح الرمز بعد النجاح للأمان
            self.save()
            return True, "تم تفعيل رقم الهاتف بنجاح."
        
        return False, "رمز التحقق غير صحيح."

    def __str__(self):
        status = "Verified" if self.is_phone_verified else "Unverified"
        return f"{self.name} ({status})"

    @property
    def is_individual_pending(self):
        """التحقق مما إذا كان طلب توثيق الهوية الشخصية قيد الانتظار"""
        return bool(self.id_card_image) and not self.flag

    @property
    def is_showroom_pending(self):
        """التحقق مما إذا كان طلب توثيق المعرض قيد الانتظار"""
        if self.showroom:
            return bool(self.showroom.crn_document_base64) and not self.showroom.is_approved
        return False

    @property
    def is_pending_verification(self):
        """التحقق العام من وجود أي طلب معلق"""
        return self.is_individual_pending or self.is_showroom_pending

    @property
    def user_level(self):
        """Returns the user's verification level for the frontend."""
        if self.is_email_verified and self.is_phone_verified and self.flag:
            return 'verified'
        elif self.is_email_verified or self.is_phone_verified:
            return 'registered'
        return 'guest'

    class Meta:
        verbose_name = "المستخدم"
        verbose_name_plural = "المستخدمين"

        
class Favorite(models.Model):
    """جدول المفضلات الشخصية لكل مستخدم"""
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='favorites')
    car = models.ForeignKey('cars.Car', on_delete=models.CASCADE, related_name='favorited_by')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.name} يفضل {self.car.name}"

    class Meta:
        verbose_name = "المفضلة"
        verbose_name_plural = "المفضلات"
        unique_together = ('user', 'car')


class Notification(models.Model):
    """
    موديل الإشعارات داخل المنصة.
    يخزن التنبيهات التي تظهر للمستخدم في لوحة تحكمه.
    """
    user = models.ForeignKey(
        CustomUser, 
        on_delete=models.CASCADE, 
        related_name='notifications',
        verbose_name="المستلم"
    )
    title = models.CharField(max_length=255, verbose_name="العنوان")
    message = models.TextField(verbose_name="نص الإشعار")
    
    # ربط الإشعار بالسيارة التي توفرت (اختياري ولكنه احترافي جداً)
    car = models.ForeignKey(
        'cars.Car', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        verbose_name="السيارة المرتبطة"
    )
    
    is_read = models.BooleanField(default=False, verbose_name="تمت القراءة")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاريخ الإشعار")

    def __str__(self):
        return f"إشعار لـ {self.user.username}: {self.title}"

    class Meta:
        verbose_name = "إشعار"
        verbose_name_plural = "الإشعارات"
        ordering = ['-created_at']