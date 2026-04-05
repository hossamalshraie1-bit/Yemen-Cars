from django.db import models
from django.utils import timezone
import datetime

class Reservation(models.Model):
    """
    موديل طلبات توفير السيارات المحدث.
    يدعم نظام الأرشفة (Soft Update) بدلاً من الحذف.
    """
    
    # تعريف حالات الطلب
    STATUS_CHOICES = (
        ('active', 'نشط - يبحث عن سيارة'),
        ('notified', 'تم العثور وإرسال إشعار'),
        ('expired', 'منتهي الصلاحية (مر أكثر من 3 أشهر)'),
    )

    # 1. العلاقة مع المستخدم
    user = models.ForeignKey(
        'users.CustomUser', 
        on_delete=models.CASCADE, 
        related_name='car_requests',
        verbose_name="User"
    )

    # 2. مواصفات السيارة المطلوبة
    name = models.CharField(max_length=255, verbose_name="Car Name/Brand")
    type = models.CharField(max_length=100, verbose_name="Car Type")
    model = models.CharField(max_length=100, verbose_name="Model Year")
    color = models.CharField(max_length=50, verbose_name="Color")
    
    # 3. حقول الحالة والتوقيت (التعديلات الجديدة)
    status = models.CharField(
        max_length=10, 
        choices=STATUS_CHOICES, 
        default='active',
        verbose_name="Status"
    )
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Request Date")
    notified_at = models.DateTimeField(null=True, blank=True, verbose_name="Notification Sent At")

    def __str__(self):
        return f"Request by {self.user.username}: {self.name} ({self.status})"

    @property
    def is_expired(self):
        """
        تحقق برمجياً: إذا مر 90 يوم والطلب لا يزال 'نشط'، فهو منتهي.
        """
        if not self.created_at:
            return False
            
        if self.status == 'notified': # إذا تم الإشعار فلا يعتبر منتهياً
            return False
            
        expiration_date = self.created_at + datetime.timedelta(days=90)
        return timezone.now() > expiration_date

    def save(self, *args, **kwargs):
        """
        تحديث الحالة تلقائياً إلى 'expired' عند الحفظ إذا مر عليه 90 يوم ولم يتم إشعاره.
        """
        if self.status == 'active' and self.is_expired:
            self.status = 'expired'
        super().save(*args, **kwargs)

    class Meta:
        verbose_name = "Car Request"
        verbose_name_plural = "Car Requests"
        ordering = ['-created_at']