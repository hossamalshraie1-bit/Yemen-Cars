from rest_framework import serializers
from django.utils import timezone
import datetime
from .models import Reservation

class ReservationSerializer(serializers.ModelSerializer):
    """
    السيريالايزر الشامل لطلبات توفير السيارات.
    تمت إضافة حقول الحالة وتاريخ الإشعار لدعم نظام الأرشفة.
    """
    # حقل محسوب لإظهار الأيام المتبقية للمستخدم في JSON
    days_to_expire = serializers.SerializerMethodField()
    
    # حقل المستخدم للقراءة فقط لضمان عدم التلاعب (يُؤخذ من التوكن)
    user_name = serializers.CharField(source='user.name', read_only=True)

    # --- الإضافة الجديدة الناقصة ---
    # إظهار حالة الطلب بنص مفهوم (نشط، تم الإشعار، منتهي)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    # ----------------------------

    class Meta:
        model = Reservation
        fields = (
            'id', 'user_name', 'name', 'type', 
            'model', 'color', 'created_at', 
            'status', 'status_display', 'notified_at', # تم إضافة هذه الحقول الناقصة
            'days_to_expire'
        )
        # تم إضافة status و notified_at لقائمة القراءة فقط لحمايتها من التعديل اليدوي
        read_only_fields = ('id', 'created_at', 'status', 'notified_at')

    # --- التحقق من صحة البيانات (كما هي بدون تعديل) ---

    def validate_model(self, value):
        """التأكد من أن سنة الموديل منطقية (ليست في المستقبل البعيد مثلاً)"""
        current_year = timezone.now().year
        try:
            year = int(value)
            if year < 1900 or year > current_year + 1:
                raise serializers.ValidationError("سنة الموديل غير منطقية.")
        except ValueError:
            raise serializers.ValidationError("سنة الموديل يجب أن تكون رقماً.")
        return value

    def validate_name(self, value):
        """التحقق من طول اسم السيارة"""
        if len(value) < 2:
            raise serializers.ValidationError("اسم السيارة قصير جداً.")
        return value

    # --- الحقول المحسوبة (كما هي بدون تعديل) ---

    def get_days_to_expire(self, obj):
        """حساب عدد الأيام المتبقية للطلب بناءً على سياسة الـ 90 يوماً"""
        if not obj.created_at:
            return 90
            
        expiration_date = obj.created_at + datetime.timedelta(days=90)
        remaining = expiration_date - timezone.now()
        
        days = remaining.days
        return max(days, 0) # لضمان عدم ظهور أرقام سالبة

    # --- معالجة الحفظ (Security) ---

    def create(self, validated_data):
        """ربط الطلب بالمستخدم الحالي أمنياً"""
        # جلب المستخدم من سياق الطلب (Request Context)
        request = self.context.get('request')
        if request and hasattr(request, "user"):
            validated_data['user'] = request.user
        
        # التأكد من أن المستخدم لم يتجاوز حداً معيناً من الطلبات (مثلاً 5 طلبات نشطة) للأمان
        # تم تعديل الفلتر هنا ليشمل الطلبات 'active' فقط ليكون المنطق أكثر دقة
        active_requests_count = Reservation.objects.filter(user=request.user, status='active').count()
        if active_requests_count >= 5:
            raise serializers.ValidationError(
                {"detail": "لقد وصلت للحد الأقصى من الطلبات النشطة (5 طلبات)."}
            )
        return super().create(validated_data)

class AdminReservationSerializer(ReservationSerializer):
    """
    سيريالايزر خاص بمدراء النظام، يعرض معلومات التواصل الخاصة بصاحب الطلب
    ويسمح بتعديل حقل الحالة status.
    """
    user_email = serializers.CharField(source='user.email', read_only=True)
    user_phone = serializers.CharField(source='user.phone_number', read_only=True)

    class Meta(ReservationSerializer.Meta):
        fields = ReservationSerializer.Meta.fields + ('user_email', 'user_phone')
        # إزالة الحقول التي نريد أن يستطيع المدير تعديلها من read_only_fields
        read_only_fields = ('id', 'created_at', 'notified_at')