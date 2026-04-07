from rest_framework import generics, status, permissions, throttling
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework_simplejwt.views import TokenObtainPairView
from django.contrib.auth import update_session_auth_hash
from django.utils import timezone

# استيراد الموديلات والسيريالايزرز
from django.shortcuts import get_object_or_404
from .models import CustomUser, Favorite, Notification
from .serializers import (
    NotificationSerializer,
    UserProfileSerializer,
    ChangePasswordSerializer,
    FavoriteSerializer,
    OTPSerializer,
    MyTokenObtainPairSerializer,
    UserRegistrationSerializer as BaseUserRegistrationSerializer,
)

class UserRegistrationSerializer(BaseUserRegistrationSerializer):
    def create(self, validated_data):
        user = super().create(validated_data)
        # Create notification for admin
        admin_users = CustomUser.objects.filter(is_staff=True)
        for admin in admin_users:
            Notification.objects.create(
                user=admin,
                title="مستخدم جديد",
                message=f"قام {user.name} (@{user.username}) بالتسجيل في المنصة."
            )
        return user


from rest_framework import viewsets
from rest_framework.decorators import action

class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    """
    نقطة نهاية (API) مخصصة للإشعارات الداخلية:
    - عرض قائمة الإشعارات (الأحدث أولاً).
    - تمييز إشعار معين كـ 'مقروء'.
    - جلب عدد الإشعارات غير المقروءة (لأيقونة الجرس).
    """
    permission_classes = [IsAuthenticated]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        # الحماية: المستخدم يرى إشعاراته فقط
        return Notification.objects.filter(user=self.request.user).order_by('-created_at')

    @action(detail=True, methods=['post'])
    def mark_as_read(self, request, pk=None):
        """تمييز إشعار واحد كمقروء"""
        notification = self.get_object()
        notification.is_read = True
        notification.save()
        return Response({'detail': 'تم تحديث حالة الإشعار إلى مقروء.'}, status=status.HTTP_200_OK)

    @action(detail=False, methods=['get'])
    def unread_count(self, request):
        """إرجاع عدد الإشعارات الجديدة (غير المقروءة)"""
        count = self.get_queryset().filter(is_read=False).count()
        return Response({'unread_count': count}, status=status.HTTP_200_OK)

    @action(detail=False, methods=['post'])
    def mark_all_as_read(self, request):
        """تمييز كافة الإشعارات كمقروءة بضغطة واحدة"""
        self.get_queryset().filter(is_read=False).update(is_read=True)
        return Response({'detail': 'تم تمييز جميع الإشعارات كمقروءة.'}, status=status.HTTP_200_OK)
# -------------------------------------------------------------------
# -------------------------------------------------------------------
# سياسة أمان: Throttling (تحديد معدل الطلبات)
# تمنع هذه السياسة طلب أكثر من 5 رموز OTP في الساعة لنفس المستخدم
# -------------------------------------------------------------------
class OTPThrottle(throttling.AnonRateThrottle):
    rate = '5/h'

# -------------------------------------------------------------------
# 1. التسجيل (Registration using Cache to Avoid Unverified DB saving)
# -------------------------------------------------------------------
from django.core.cache import cache
import random
from utils import send_custom_email_otp # الدالة المركزية والمخصصة لإرسال الإيميل
from django.conf import settings

class RegisterView(generics.CreateAPIView):
    """
    إنشاء مستخدم جديد ولكن (في الذاكرة فقط) ولا يحفظ في القاعدة بيانات
    حتى يتم التحقق من الكود المرسل لبريده. 
    خلال 15 دقيقة يتم حذف بياناته المؤقتة تلقائياً!
    """
    queryset = CustomUser.objects.all()
    permission_classes = (AllowAny,)
    serializer_class = UserRegistrationSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated_data = serializer.validated_data
        
        email = validated_data.get('email')
        otp = str(random.randint(100000, 999999))
        
        # حفظ البيانات في الكاش بصيغة (Key=reg_email) لمدة 900 ثانية = 15 دقيقة
        cache.set(f'reg_{email}', {
            'user_data': validated_data,
            'otp': otp
        }, timeout=900)
        
        if getattr(settings, 'DEBUG', False):
            print(f"[DEBUG LOG] EMAIL OTP for {email} is: {otp}")
            
        # إرسال البريد إلكترونياً (عبر الدالة المركزية)
        send_custom_email_otp(email, otp, context="register")

        return Response({
            "detail": "تم إرسال رمز التحقق إلى بريدك. يرجى تأكيده الآن (لم يتم حفظ حسابك في القاعدة حتى تستكمل هذه الخطوة)."
        }, status=status.HTTP_201_CREATED)

# -------------------------------------------------------------------
# 2. نظام التحقق (البريد والهوية) - Verification Endpoints
# -------------------------------------------------------------------
class RequestEmailOTPView(APIView):
    """إعادة إرسال رمز تحقق البريد (للأشخاص في الكاش أو للريسيت باسوورد)"""
    permission_classes = [AllowAny]
    throttle_classes = [OTPThrottle]

    def post(self, request):
        email = request.data.get('email')
        if not email:
            return Response({"error": "يرجى إدخال البريد الإلكتروني."}, status=status.HTTP_400_BAD_REQUEST)
        
        # التحقق إذا كان مسجلاً مؤقتاً في الكاش (التسجيل الجديد)
        cached_data = cache.get(f'reg_{email}')
        if cached_data:
            otp = str(random.randint(100000, 999999))
            cached_data['otp'] = otp
            cache.set(f'reg_{email}', cached_data, timeout=900)
            
            if getattr(settings, 'DEBUG', False):
                print(f"[DEBUG LOG] NEW RESENT EMAIL OTP for {email} is: {otp}")
            
            # إرسال إيميل يحمل طابع (إعادة إرسال رمز)
            send_custom_email_otp(email, otp, context="resend")
            
            return Response({"detail": "تم إرسال رمز جديد إلى بريدك وهو صالح لمدة 15 دقيقة إضافية."}, status=status.HTTP_200_OK)
            
        # التحقق إذا كان المستخدم مسجلاً أساساً في قاعدة البيانات (نسيان كلمة المرور)
        user = CustomUser.objects.filter(email=email).first()
        if user:
            user.generate_and_send_email_otp()
            return Response({"detail": "تم إرسال رمز جديد إلى بريدك."}, status=status.HTTP_200_OK)
            
        return Response({"error": "هذا البريد الإلكتروني غير مسجل، أو تم حذفه تلقائياً لانتهاء الوقت."}, status=status.HTTP_404_NOT_FOUND)

class VerifyEmailOTPView(APIView):
    """التحقق من البريد الإلكتروني (عند إنشاء الحساب الفعلي، أو استعادة حسابه)"""
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email')
        otp = request.data.get('otp')
        if not email or not otp:
            return Response({"error": "البريد الإلكتروني والرمز مطلوبان."}, status=status.HTTP_400_BAD_REQUEST)
            
        # تحقق هل هو في الكاش (قيد التسجيل ولم يتم حفظه بعد)
        cached_data = cache.get(f'reg_{email}')
        if cached_data:
            if cached_data['otp'] == otp:
                # الرمز صحيح: هنا فقط! نقوم بالحفظ الفعلي في قاعدة البيانات
                user_data = cached_data['user_data']
                user = CustomUser.objects.create_user(
                    username=user_data['username'],
                    email=user_data['email'],
                    password=user_data['password'],
                    name=user_data.get('name', ''),
                    is_active=True # أصبح مفعل
                )
                user.is_email_verified = True
                user.save()
                
                # إضافة إشعار ترحيبي
                Notification.objects.create(
                    user=user,
                    title="مرحباً بك في Yemen Cars",
                    message=f"أهلاً بك {user.name}! نحن سعداء بانضمامك إلينا. حسابك الآن نشط بالكامل."
                )
                
                # مسح من الكاش لتنظيف الذاكرة
                cache.delete(f'reg_{email}')
                
                return Response({"detail": "تم تأكيد الرمز وحفظ وتفعيل حسابك بنجاح!", "is_email_verified": True}, status=status.HTTP_200_OK)
            return Response({"error": "رمز التحقق غير صحيح."}, status=status.HTTP_400_BAD_REQUEST)
            
        # إذا لم يكن في الكاش، فهذا يعني أنه يحاول التفعيل عبر الداتا بيز (فورغيت باسوورد)
        user = CustomUser.objects.filter(email=email).first()
        if user:
            success, message = user.verify_email_otp(otp)
            if success:
                return Response({"detail": message, "is_email_verified": True}, status=status.HTTP_200_OK)
            return Response({"error": message}, status=status.HTTP_400_BAD_REQUEST)
            
        # غير موجود في القاعدة وغير موجود في الكاش
        return Response({"error": "لا يوجد طلب تسجيل بهذا البريد أو انتهت صلاحية الكود وتم حذف الطلب تلقائياً، يرجى التسجيل من جديد."}, status=status.HTTP_404_NOT_FOUND)

class SubmitIdentityView(APIView):
    """
    رفع صورة الهوية ورقم الهاتف للتوثيق الإداري (يتم بعد التسجيل والمصادقة).
    ترسل هذه العملية OTP للهاتف مباشرة.
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        user = request.user
        name = request.data.get('name')
        phone = request.data.get('phone')
        id_card_image = request.FILES.get('id_card_image')

        if not phone or not id_card_image:
            return Response({"error": "رقم الهاتف وصورة الهوية مطلوبان."}, status=status.HTTP_400_BAD_REQUEST)
        
        if name:
            user.name = name

        # التحقق من أن رقم الهاتف غير مستخدم في حساب آخر
        if CustomUser.objects.filter(phone=phone).exclude(id=user.id).exists():
            return Response({"error": "رقم الهاتف مستخدم بالفعل بحساب أخر."}, status=status.HTTP_400_BAD_REQUEST)

        user.phone = phone
        user.id_card_image = id_card_image
        user.is_phone_verified = False # إعادة تعيين لضمان التوثيق
        user.flag = False # إعادة تعيين لكي يراجعها الأدمن مرة أخرى
        user.save() # سيقوم الموديل تلقائياً بالتحويل لـ Base64 وحفظها

        # إرسال رمز التحقق للهاتف
        user.generate_and_send_otp()

        return Response({
            "detail": "تم حفظ بيانات الهوية. يرجى تأكيد رقم هاتفك لإرسال الطلب للإدارة."
        }, status=status.HTTP_200_OK)

class SubmitShowroomIdentityView(APIView):
    """
    تقديم طلب لفتح معرض جديد مع توثيق هوية المالك.
    الهوية والمعرض يبقيان قيد الانتظار حتى موافقة الإدارة (المدير العام).
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        from showrooms.models import Showroom
        user = request.user
        
        # بيانات الهوية المشتركة
        name = request.data.get('name')
        phone = request.data.get('phone')
        id_card_image = request.FILES.get('id_card_image')

        # بيانات المعرض
        showroom_name = request.data.get('showroom_name')
        location = request.data.get('location')
        crn = request.data.get('crn')
        crn_document = request.FILES.get('crn_document')
        showroom_image = request.FILES.get('showroom_image')
        phone1 = request.data.get('phone1')
        phone2 = request.data.get('phone2', '')

        if not all([phone, id_card_image, showroom_name, location, crn, crn_document, showroom_image, phone1]):
            return Response({
                "error": "جميع بيانات المعرض (الاسم، الموقع، السجل التجاري كملف ورقم، وصورة المعرض) بالإضافة للهوية مطلوبة."
            }, status=status.HTTP_400_BAD_REQUEST)

        # التحقق من أن رقم الهاتف غير مستخدم
        if CustomUser.objects.filter(phone=phone).exclude(id=user.id).exists():
            return Response({"error": "رقم الهاتف مستخدم مسبقاً."}, status=status.HTTP_400_BAD_REQUEST)

        # التحقق من أن السجل التجاري غير مستخدم
        if Showroom.objects.filter(crn=crn).exists():
            return Response({"error": "رقم السجل التجاري موجود مسبقاً."}, status=status.HTTP_400_BAD_REQUEST)

        # إنشاء المعرض بحالة (غير موافق عليه)
        # ملاحظة: نستخدم crn_document_file لكي يعالجه الموديل ويحوله لـ Base64
        showroom = Showroom(
            name=showroom_name,
            location=location,
            crn=crn,
            image=showroom_image,
            phone1=phone1,
            phone2=phone2,
            is_approved=False
        )
        # نمرر الملف للموديل بشكل مؤقت ليقوم بحفظه كـ Base64
        showroom.crn_document_file = crn_document
        showroom.save()

        user.showroom = showroom
        user.phone = phone
        if name:
            user.name = name
        user.id_card_image = id_card_image
        user.is_phone_verified = False
        user.flag = False
        user.save()

        # إرسال رمز التحقق للهاتف
        user.generate_and_send_otp()

        return Response({
            "detail": "تم التسجيل بنجاح. يرجى تأكيد هاتفك ليتم مراجعة طلبك من قبل الإدارة."
        }, status=status.HTTP_200_OK)


class RequestOTPView(APIView):
    """
    إعادة إرسال رمز التحقق في حال لم يصل للمستخدم أو انتهت صلاحيته.
    مؤمن بـ Throttle لمنع إرسال رسائل عشوائية مكلفة.
    """
    permission_classes = [AllowAny]
    throttle_classes = [OTPThrottle]

    def post(self, request):
        phone = request.data.get('phone')
        if not phone:
            return Response({"error": "يرجى إدخال رقم الهاتف."}, status=status.HTTP_400_BAD_REQUEST)
        
        user = CustomUser.objects.filter(phone=phone).first()
        if user:
            user.generate_and_send_otp()
            return Response({"detail": "تم إرسال رمز جديد إلى هاتفك (تحقق من التيرمينال)."}, status=status.HTTP_200_OK)
        
        return Response({"error": "رقم الهاتف هذا غير مسجل لدينا."}, status=status.HTTP_404_NOT_FOUND)

class VerifyOTPView(APIView):
    """
    استقبال الرمز من المستخدم وتفعيل حسابه.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        phone = request.data.get('phone')
        otp = request.data.get('otp')
        
        if not phone or not otp:
            return Response({"error": "رقم الهاتف والرمز مطلوبان."}, status=status.HTTP_400_BAD_REQUEST)

        user = CustomUser.objects.filter(phone=phone).first()
        if user:
            success, message = user.verify_otp(otp)
            if success:
                # التحقق مما إذا كان المستخدم يكمل توثيقاً (Phone Just Verified)
                # إذا كان لديه صورة هوية ولم يتم توثيقه بعد (flag=False)، نرسل إشعاراً للأدمن الآن
                if user.id_card_image and not user.flag:
                    # إشعار للمستخدم بتأكيد استلام الطلب
                    Notification.objects.create(
                        user=user,
                        title="تم إرسال طلب التوثيق",
                        message="لقد استلمنا طلب التوثيق الخاص بك بنجاح. سنقوم بمراجعته والرد عليك في أقرب وقت ممكن."
                    )
                    
                    admin_users = CustomUser.objects.filter(is_staff=True)
                    for admin in admin_users:
                        if user.showroom:
                            title = "طلب توثيق معرض تجاري جديد"
                            msg = f"قام المستخدم {user.name} بتقديم طلب توثيق لمعرضه الجديد \"{user.showroom.name}\"."
                        else:
                            title = "طلب توثيق بائع فردي جديد"
                            msg = f"قام المستخدم {user.name} بتقديم طلب توثيق كبائع فردي."

                        Notification.objects.create(
                            user=admin,
                            title=title,
                            message=msg
                        )
                
                return Response({"detail": message, "is_verified": True}, status=status.HTTP_200_OK)
            return Response({"error": message}, status=status.HTTP_400_BAD_REQUEST)
        
        return Response({"error": "رقم الهاتف غير موجود."}, status=status.HTTP_404_NOT_FOUND)

# -------------------------------------------------------------------
# 3. تسجيل الدخول (Login)
# -------------------------------------------------------------------
class MyTokenObtainPairView(TokenObtainPairView):
    """
    تسجيل الدخول وإصدار توكن JWT المطور.
    """
    serializer_class = MyTokenObtainPairSerializer

# -------------------------------------------------------------------
# 4. الملف الشخصي (Profile)
# -------------------------------------------------------------------
class UserProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = UserProfileSerializer

    def get_object(self):
        return self.request.user

# -------------------------------------------------------------------
# 5. تغيير كلمة المرور (Change Password)
# -------------------------------------------------------------------
class ChangePasswordView(generics.UpdateAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = ChangePasswordSerializer

    def get_object(self):
        return self.request.user

    def update(self, request, *args, **kwargs):
        self.object = self.get_object()
        serializer = self.get_serializer(data=request.data)

        if serializer.is_valid():
            if not self.object.check_password(serializer.data.get("old_password")):
                return Response({"old_password": ["Wrong password."]}, status=status.HTTP_400_BAD_REQUEST)
            
            self.object.set_password(serializer.data.get("new_password"))
            self.object.save()
            update_session_auth_hash(request, self.object)
            return Response({"detail": "Password has been changed successfully."}, status=status.HTTP_200_OK)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

# -------------------------------------------------------------------
# 5.1 استعادة كلمة المرور (Forgot Password)
# -------------------------------------------------------------------
class ForgotPasswordRequestView(APIView):
    """إرسال رمز إعادة تعيين كلمة المرور إلى البريد الإلكتروني"""
    permission_classes = [AllowAny]
    throttle_classes = [OTPThrottle]

    def post(self, request):
        email = request.data.get('email')
        if not email:
            return Response({"error": "يرجى إدخال البريد الإلكتروني."}, status=status.HTTP_400_BAD_REQUEST)
        
        user = CustomUser.objects.filter(email=email).first()
        if user:
            user.generate_and_send_email_otp()
            return Response({"detail": "تم إرسال رمز استعادة كلمة المرور إلى بريدك."}, status=status.HTTP_200_OK)
        return Response({"error": "هذا البريد الإلكتروني غير مسجل لدينا."}, status=status.HTTP_404_NOT_FOUND)

class ForgotPasswordResetView(APIView):
    """تأكيد الرمز وإدخال كلمة المرور الجديدة"""
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email')
        otp = request.data.get('otp')
        new_password = request.data.get('new_password')
        
        if not all([email, otp, new_password]):
            return Response({"error": "يرجى توفير البريد، الرمز، وكلمة المرور الجديدة."}, status=status.HTTP_400_BAD_REQUEST)

        user = CustomUser.objects.filter(email=email).first()
        if user:
            success, message = user.verify_email_otp(otp)
            if success:
                user.set_password(new_password)
                user.save()
                return Response({"detail": "تم تغيير كلمة المرور بنجاح. يمكنك تسجيل الدخول الآن."}, status=status.HTTP_200_OK)
            return Response({"error": message}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"error": "البريد الإلكتروني غير موجود."}, status=status.HTTP_404_NOT_FOUND)

# -------------------------------------------------------------------
# 6. إدارة المفضلة (Favorites)
# -------------------------------------------------------------------
# class FavoriteListView(generics.ListCreateAPIView):
#     permission_classes = (IsAuthenticated,)
#     serializer_class = FavoriteSerializer

#     def get_queryset(self):
#         return Favorite.objects.filter(user=self.request.user)

#     def perform_create(self, serializer):
#         serializer.save(user=self.request.user)

class FavoriteListView(generics.ListCreateAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = FavoriteSerializer

    def get_queryset(self):
        return Favorite.objects.filter(user=self.request.user).order_by('-created_at')

    def create(self, request, *args, **kwargs):
        # تمرير request context للـ serializer
        serializer = self.get_serializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            self.perform_create(serializer)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    # def create(self, request, *args, **kwargs):
    #     print("DATA RECEIVED:", request.data)  # هذا يطبع أي بيانات تصل من الـ frontend
    #     serializer = self.get_serializer(data=request.data, context={'request': request})
    #     if serializer.is_valid():
    #         self.perform_create(serializer)
    #         return Response(serializer.data, status=status.HTTP_201_CREATED)
    #     else:
    #         print("ERRORS:", serializer.errors)
    #         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class FavoriteDeleteView(generics.DestroyAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = FavoriteSerializer

    def get_queryset(self):
        return Favorite.objects.filter(user=self.request.user)

# -------------------------------------------------------------------
# 7. إدارة المستخدمين (Admin Only) - Full CRUD + Permissions
# -------------------------------------------------------------------
class AdminUserViewSet(viewsets.ModelViewSet):
    """
    إدارة المستخدمين من قبل مدير النظام (Admin Only).
    تسمح بعرض كافة المستخدمين، إضافتهم، تعديلهم، حذفهم، وتوثيقهم.
    """
    queryset = CustomUser.objects.all().order_by('-date_joined')
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAdminUser]

    @action(detail=True, methods=['post'])
    def verify(self, request, pk=None):
        """توثيق هوية المستخدم (تفعيل العلم flag)"""
        user = self.get_object()
        user.flag = True
        user.save()
        
        # إرسال إشعارات للمستخدم
        Notification.objects.create(
            user=user,
            title="تم توثيق حسابك بنجاح",
            message="تهانينا! لقد تم التحقق من هويتك بنجاح، يمكنك الآن البدء بإضافة سياراتك والوصول لكافة ميزات المنصة."
        )
        Notification.objects.create(
            user=user,
            title="مرحباً بك كعضو موثق",
            message="نرحب بك كعضو رسمي وموثق في اليمن كارز. نتمنى لك تجارة رابحة وتجربة مميزة معنا."
        )
        
        return Response({'detail': f'تم توثيق المستخدم {user.name} بنجاح.'}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'])
    def unverify(self, request, pk=None):
        """إلغاء توثيق هوية المستخدم"""
        user = self.get_object()
        user.flag = False
        user.save()
        return Response({'detail': f'تم إلغاء توثيق المستخدم {user.name}.'}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'])
    def promote(self, request, pk=None):
        """ترقية المستخدم إلى مدير (Staff)"""
        user = self.get_object()
        user.is_staff = True
        user.save()
        return Response({'detail': f'تم ترقية {user.name} إلى مدير النظام.'}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'])
    def demote(self, request, pk=None):
        """تخفيض المستخدم من مدير إلى عضو عادي"""
        user = self.get_object()
        if user.is_superuser:
            return Response({'detail': 'لا يمكن تخفيض صلاحيات المدير العام.'}, status=status.HTTP_403_FORBIDDEN)
        user.is_staff = False
        user.save()
        return Response({'detail': f'تم تخفيض صلاحيات {user.name} إلى عضو عادي.'}, status=status.HTTP_200_OK)

class ServeIDCardView(APIView):
    """
    سماح للمدراء فقط برؤية صور الهويات المخزنة في المجلد المحمي.
    يسمح بالتوكن في الرابط (Query Param) لأن المتصفحات لا ترسل الهيدر مع وسم الـ img
    """
    permission_classes = [permissions.AllowAny] # سيتم التحقق يدوياً بالأسفل

    def get(self, request, pk):
        from rest_framework_simplejwt.tokens import AccessToken
        from django.http import FileResponse
        
        # 1. جلب التوكن من الهيدر أو من الرابط
        token = request.query_params.get('token')
        if not token:
            auth_header = request.headers.get('Authorization')
            if auth_header and auth_header.startswith('Bearer '):
                token = auth_header.split(' ')[1]
        
        if not token:
            return Response({"error": "Unauthorized: No token provided"}, status=status.HTTP_401_UNAUTHORIZED)
            
        try:
            # 2. التحقق من التوكن وصلاحية المستخدم
            access_token = AccessToken(token)
            user_id = access_token.get('user_id')
            admin_user = CustomUser.objects.filter(id=user_id, is_staff=True).first()
            if not admin_user:
                return Response({"error": "Unauthorized: Admin access required"}, status=status.HTTP_401_UNAUTHORIZED)
        except Exception as e:
            return Response({"error": f"Invalid token: {str(e)}"}, status=status.HTTP_401_UNAUTHORIZED)

        # 3. إرسال الصورة
        user = get_object_or_404(CustomUser, pk=pk)
        if not user.id_card_image:
            return Response({"error": "No ID card image found"}, status=status.HTTP_404_NOT_FOUND)
            
        return FileResponse(user.id_card_image, content_type='image/jpeg')

class SystemStatsView(APIView):
    """
    إرجاع إحصائيات النظام لمدير المنصة بشكل مفصل للرسوم البيانية.
    """
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        from showrooms.models import Showroom
        from cars.models import Car
        from django.db.models.functions import TruncMonth
        from django.db.models import Count
        from django.utils import timezone
        from datetime import timedelta

        # الأساسيات
        users_count = CustomUser.objects.count()
        showrooms_count = Showroom.objects.count()
        cars_count = Car.objects.count()
        sold_cars_count = Car.objects.filter(status='sold').count()
        pending_verification = CustomUser.objects.filter(is_phone_verified=True, flag=False).count()
        pending_showrooms = Showroom.objects.filter(is_approved=False, managers__is_phone_verified=True).distinct().count()

        # 1. تحليل المخزون (Inventory Status) حسب النوع
        inventory_stats = Car.objects.values('type').annotate(count=Count('id')).order_by('-count')[:5]

        # 2. اتجاه الإضافة (Growth Trend) لأخر 6 أشهر
        six_months_ago = timezone.now() - timedelta(days=180)
        growth_stats = Car.objects.filter(created_at__gte=six_months_ago) \
            .annotate(month=TruncMonth('created_at')) \
            .values('month') \
            .annotate(count=Count('id')) \
            .order_by('month')

        return Response({
            'total_users': users_count,
            'total_showrooms': showrooms_count,
            'total_cars': cars_count,
            'sold_cars': sold_cars_count,
            'pending_verifications': pending_verification,
            'pending_showrooms': pending_showrooms,
            'total_pending': pending_verification + pending_showrooms,
            'inventory_by_type': list(inventory_stats),
            'monthly_growth': [
                {'month': s['month'].strftime('%b'), 'count': s['count']} for s in growth_stats
            ]
        })

