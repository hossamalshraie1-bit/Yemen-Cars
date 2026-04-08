from rest_framework import serializers
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.validators import RegexValidator
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import CustomUser, Favorite, Notification

# ---------------------------------------------------------
# 1. سيريالايزر تسجيل الدخول المطور (JWT + OTP Status)
# ---------------------------------------------------------
class MyTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    سيريالايزر تسجيل الدخول مع إضافة بيانات أمنية وحالة التفعيل للتوكن.
    """
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)

        # إضافة بيانات محمية داخل التوكن (Payload)
        token['name'] = user.name
        token['phone'] = user.phone
        token['is_verified'] = user.flag           # توثيق الإدارة (البطاقة)
        token['is_phone_verified'] = user.is_phone_verified # توثيق الهاتف (OTP)
        token['is_email_verified'] = user.is_email_verified # توثيق البريد
        token['is_staff'] = user.is_staff
        token['showroom_approved'] = user.showroom.is_approved if user.showroom else False
        token['is_pending_verification'] = user.is_pending_verification
        token['is_individual_pending'] = user.is_individual_pending
        token['is_showroom_pending'] = user.is_showroom_pending
        return token

    def validate(self, attrs):
        # التحقق مسبقاً من وجود الحساب وعدم تفعيله (لتقديم رسالة خطأ أوضح)
        username = attrs.get('username')
        password = attrs.get('password')
        user = authenticate(username=username, password=password)
        
        if user is None:
            # قد يكون الحساب معطلاً (غير مفعل)
            temp_user = CustomUser.objects.filter(username=username).first()
            if temp_user and not temp_user.is_active:
                raise serializers.ValidationError({"detail": "حسابك غير مفعل. يرجى تفعيل بريدك الإلكتروني أولاً."})
        
        # التحقق الافتراضي
        data = super().validate(attrs)
        
        # إضافة بيانات إضافية في الرد (Response) لتسهيل عمل الفرونت إند
        data['user'] = {
            'id': self.user.id,
            'name': self.user.name,
            'is_verified': self.user.flag,
            'is_phone_verified': self.user.is_phone_verified,
            'is_email_verified': self.user.is_email_verified,
            'is_staff': self.user.is_staff,
            'user_level': self.user.user_level,
            'showroom_approved': self.user.showroom.is_approved if self.user.showroom else False,
            'is_pending_verification': self.user.is_pending_verification,
            'is_individual_pending': self.user.is_individual_pending,
            'is_showroom_pending': self.user.is_showroom_pending,
        }
        
        # أمان إضافي
        if not self.user.is_email_verified:
            data['message'] = "يرجى تفعيل بريدك الإلكتروني لتتمكن من استخدام المنصة بشكل كامل."
        elif not self.user.is_phone_verified:
            data['message'] = "يرجى استكمال توثيق الهوية ورقم الهاتف لتتمكن من إضافة السيارات."
            
        return data

# ---------------------------------------------------------
# 2. سيريالايزر التسجيل (Registration + OTP Trigger)
# ---------------------------------------------------------
class UserRegistrationSerializer(serializers.ModelSerializer):
    """
    سيريالايزر إنشاء الحساب مع التحقق من قوة البيانات.
    """
    password = serializers.CharField(
        write_only=True, required=True, validators=[validate_password],
        style={'input_type': 'password'}
    )
    confirm_password = serializers.CharField(
        write_only=True, required=True, style={'input_type': 'password'}
    )
    
    class Meta:
        model = CustomUser
        fields = ('id', 'username', 'email', 'name', 'password', 'confirm_password')

    def validate_email(self, value):
        """تحقق من أن البريد الإلكتروني غير مسجل بالمنصة إطلاقاً"""
        user = CustomUser.objects.filter(email=value).exists()
        if user:
            raise serializers.ValidationError("هذا البريد الإلكتروني مسجل ومفعل بالفعل.")
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['confirm_password']:
            raise serializers.ValidationError({"password": "كلمتا المرور غير متطابقتين."})
        return attrs

    # لم نعد بحاجة لتجاوز (create) لحفظ الحسابات غير المفعلة
    # الدالة أصبح يتم تجاهلها لأننا لا نستخدم serializer.save في عملية التسجيل الكاش

# ---------------------------------------------------------
# 3. سيريالايزر التحقق من الـ OTP (الجديد كلياً)
# ---------------------------------------------------------
class OTPSerializer(serializers.Serializer):
    """
    سيريالايزر مخصص لاستقبال رقم الهاتف والرمز للتحقق.
    """
    phone = serializers.CharField(required=True)
    otp = serializers.CharField(required=True, max_length=6, min_length=6)

# ---------------------------------------------------------
# 4. سيريالايزر الملف الشخصي (Profile + Security Status)
# ---------------------------------------------------------
class UserProfileSerializer(serializers.ModelSerializer):
    """عرض وتعديل بيانات المستخدم مع حماية حقول الحالة"""
    id_card_image = serializers.ImageField(write_only=True, required=False)
    flag = serializers.BooleanField(read_only=True)
    is_phone_verified = serializers.BooleanField(read_only=True) # حماية حالة الهاتف
    is_email_verified = serializers.BooleanField(read_only=True) # حماية حالة الايميل
    showroom_name = serializers.CharField(source='showroom.name', read_only=True)
    showroom_approved = serializers.BooleanField(source='showroom.is_approved', read_only=True, default=False)
    is_pending_verification = serializers.BooleanField(read_only=True)
    is_individual_pending = serializers.BooleanField(read_only=True)
    is_showroom_pending = serializers.BooleanField(read_only=True)
    user_level = serializers.CharField(read_only=True)

    class Meta:
        model = CustomUser
        fields = (
            'id', 'username', 'email', 'name', 'phone', 
            'showroom', 'showroom_name', 'showroom_approved', 'is_pending_verification', 'is_individual_pending', 'is_showroom_pending', 'flag', 'is_phone_verified', 'is_email_verified', 'id_card_image', 'is_staff', 'user_level'
        )
        # منع المستخدم من تغيير اليوزرنيم أو الهاتف أو الإيميل بسهولة (يتطلب إجراءات أمنية)
        read_only_fields = ('username', 'email', 'phone') 

# ---------------------------------------------------------
# 4.1 سيريالايزر المدير (Admin View All + Edit All)
# ---------------------------------------------------------
class AdminUserSerializer(serializers.ModelSerializer):
    """سيريالايزر خاص بالمدراء للتحكم الكامل في كافة حقول المستخدم"""
    user_level = serializers.CharField(read_only=True)
    id_card_url = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = '__all__'
        extra_kwargs = {
            'password': {'write_only': True, 'required': False}
        }

    def get_id_card_url(self, obj):
        if obj.id_card_image:
             return f"/api/users/id-card/{obj.id}/"
        return None

    def create(self, validated_data):
        password = validated_data.pop('password', '1234') # كلمة سر افتراضية
        user = CustomUser.objects.create_user(**validated_data)
        user.set_password(password)
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        if password:
            instance.set_password(password)
        return super().update(instance, validated_data)

# ---------------------------------------------------------
# 5. سيريالايزر تغيير كلمة المرور (Security Check)
# ---------------------------------------------------------
class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True, validators=[validate_password])

    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError("كلمة المرور القديمة غير صحيحة.")
        return value

# ---------------------------------------------------------
# 6. سيريالايزر المفضلات (Ownership Enforcement)
# ---------------------------------------------------------
class FavoriteSerializer(serializers.ModelSerializer):
    car_name = serializers.CharField(source='car.name', read_only=True)
    car_image = serializers.SerializerMethodField()
    car_price = serializers.DecimalField(source='car.price', read_only=True, max_digits=12, decimal_places=2)

    class Meta:
        model = Favorite
        fields = ('id', 'car', 'car_name', 'car_image', 'car_price', 'created_at')
        read_only_fields = ('user', 'created_at')

    def get_car_image(self, obj):
        # 1. محاولة جلب الصورة الأولى للسيارة
        first_image = obj.car.images.first()
        if first_image:
            # 2. إعطاء الأولوية للرابط الخارجي (ImgBB) لإصلاح مشكلة عدم ظهور الصور
            if first_image.external_url:
                return first_image.external_url
            
            # 3. العودة للرابط المحلي كخيار ثاني
            request = self.context.get('request')
            if request and first_image.image:
                return request.build_absolute_uri(first_image.image.url)
            return first_image.image.url if first_image.image else None
        return None

    def create(self, validated_data):
        user = self.context['request'].user
        # منع تكرار نفس السيارة في المفضلة
        if Favorite.objects.filter(user=user, car=validated_data['car']).exists():
            raise serializers.ValidationError("السيارة موجودة بالفعل في مفضلتك.")
        return Favorite.objects.create(user=user, **validated_data)


class NotificationSerializer(serializers.ModelSerializer):
    """سيريالايزر لعرض الإشعارات داخل المنصة"""
    class Meta:
        model = Notification  # الآن سيتعرف بايثون على هذا الاسم بعد الاستيراد
        fields = ['id', 'title', 'message', 'car', 'is_read', 'created_at']
        read_only_fields = ['id', 'created_at']