from rest_framework import viewsets, permissions, filters, status
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError # التعديل الصحيح للأمان والـ UX
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q # استيراد Q بشكل صحيح لمنع توقف السيرفر
from .models import Car, CarImage
from .serializers import (
    CarListSerializer, 
    CarDetailSerializer, 
    CarCreateUpdateSerializer,
    CarImageSerializer
)
from .permissions import IsVerifiedUser, IsOwnerOrShowroomManager

class CarViewSet(viewsets.ModelViewSet):
    """
    التحكم الكامل في السيارات (CRUD) مع نظام حماية متقدم.
    """
    def get_queryset(self):
        # نقوم بتحويل الموديل النصي إلى رقمي (Cast) لضمان دقة الترتيب (2025 قبل 2024)
        from django.db.models.functions import Cast
        from django.db.models import IntegerField
        
        queryset = Car.objects.annotate(
            model_int=Cast('model', output_field=IntegerField())
        ).select_related('owner', 'showroom').prefetch_related('images').all()
        
        user = self.request.user
        include_sold = self.request.query_params.get('include_sold') == 'true'
        
        # 1. إذا كنا نقوم بعملية على سيارة محددة (تعديل - حذف - تفاصيل)
        # نسمح للمالك برؤية سيارته حتى لو كانت مباعة بدلاً من رمي خطأ 404
        if self.action in ['retrieve', 'update', 'partial_update', 'destroy'] and user.is_authenticated:
            if user.is_superuser:
                return queryset
            user_showroom = getattr(user, 'showroom', None)
            return queryset.filter(Q(owner=user) | Q(showroom=user_showroom) | Q(status='available'))

        # 2. فلترة المعرض (Showroom Filter) للقوائم المطولة
        showroom_id = self.request.query_params.get('showroom')
        if showroom_id:
            if showroom_id == '1':
                queryset = queryset.filter(Q(showroom_id=1) | Q(showroom__isnull=True))
            else:
                queryset = queryset.filter(showroom_id=showroom_id)

        # 3. منطق إظهار السيارات المباعة في القوائم (Lists)
        if include_sold and user.is_authenticated:
            if user.is_superuser:
                pass
            else:
                user_showroom = getattr(user, 'showroom', None)
                queryset = queryset.filter(Q(owner=user) | Q(showroom=user_showroom))
        else:
            # في المنصة العامة، لا يظهر المباع لأي أحد أبداً
            queryset = queryset.filter(status='available')
        
        # 4. فلاتر إضافية (السعر، اللون)
        min_price = self.request.query_params.get('min_price')
        max_price = self.request.query_params.get('max_price')
        color = self.request.query_params.get('color')

        if min_price:
            queryset = queryset.filter(price__gte=min_price)
        if max_price:
            queryset = queryset.filter(price__lte=max_price)
            
        if color:
            main_colors = ["أبيض", "أسود", "أحمر", "رمادي"]
            if color == "غير ذلك":
                # جلب أي لون ليس من الألوان الأساسية الأربعة
                queryset = queryset.filter(~Q(color__in=main_colors))
            else:
                queryset = queryset.filter(color=color)

        return queryset.distinct()

    # محرك البحث والفلترة
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['type', 'model', 'is_negotiable', 'import_status']
    search_fields = ['name', 'description']
    ordering_fields = ['price', 'created_at', 'model', 'model_int']

    def get_serializer_class(self):
        """اختيار السيريالايزر المناسب بناءً على نوع العملية"""
        if self.action == 'list':
            return CarListSerializer
        if self.action == 'retrieve':
            return CarDetailSerializer
        return CarCreateUpdateSerializer

    def get_permissions(self):
        """تخصيص الصلاحيات لكل عملية برمجية"""
        if self.action in ['list', 'retrieve']:
            permission_classes = [permissions.AllowAny]
        elif self.action == 'create':
            permission_classes = [permissions.IsAuthenticated, IsVerifiedUser]
        else: # update, partial_update, destroy
            permission_classes = [permissions.IsAuthenticated, IsOwnerOrShowroomManager]
        return [permission() for permission in permission_classes]

    def perform_create(self, serializer):
        """
        منطق الحفظ الإجباري:
        يمنع صاحب المعرض من إضافة سيارة لغير معرضه، ويمنع المستخدم الشخصي من نسب سيارته لغيره.
        """
        user = self.request.user

        if user.is_superuser:
            # المدير العام له الحرية المطلقة في تحديد المالك أو المعرض
            serializer.save()
            return  # إصلاح المشكلة: العودة مباشرة وعدم الاستمرار للأسفل

        # 1. إذا كان المستخدم مديراً لمعرض (Showroom Manager)
        if user.showroom:
            # نقوم "بإجبار" النظام على ربط السيارة بمعرض هذا المستخدم حصراً
            # حتى لو حاول المستخدم إرسال ID معرض آخر في الـ JSON، سيتم تجاهله
            serializer.save(
                showroom=user.showroom, 
                owner=None, # السيارة تتبع المعرض وليس شخصاً
                import_status=serializer.validated_data.get('import_status', 'local') 
            )
            print(f"✅ تم ربط السيارة تلقائياً بمعرض: {user.showroom.name}")

        # 2. إذا كان مستخدماً عادياً (ليس لديه معرض)
        else:
            # نربط السيارة بالمستخدم نفسه كمالك شخصي
            serializer.save(
                owner=user, 
                showroom=None,
                import_status=serializer.validated_data.get('import_status', 'local')
            )
            print(f"✅ تم ربط السيارة تلقائياً بالمالك الشخصي: {user.username}")

class CarImageViewSet(viewsets.ModelViewSet):
    """إدارة صور السيارات (رفع وحذف) مع حماية الخصوصية"""
    queryset = CarImage.objects.all()
    serializer_class = CarImageSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrShowroomManager]

    # def get_queryset(self):
    #     """
    #     عزل البيانات: المستخدم لا يرى ولا يحذف إلا صور سياراته 
    #     أو صور سيارات المعرض الذي يديره.
    #     """
    #     user = self.request.user
    #     # استخدام Q للبحث المتقدم والأمن
    #     return CarImage.objects.filter(
    #         Q(car__owner=user) | Q(car__showroom=user.showroom)
    #     ).distinct()

    def get_queryset(self):
        user = self.request.user

        if user.is_superuser:
            return CarImage.objects.all()  # المدير يرى كل الصور

        return CarImage.objects.filter(
            Q(car__owner=user) | Q(car__showroom=user.showroom)
        ).distinct()

    # def perform_create(self, serializer):
    #     user = self.request.user
    #     car = serializer.validated_data.get('car')

    #     if not car:
    #         raise ValidationError("يجب تحديد السيارة")

    #     # تحقق من الصلاحية: هل المستخدم يملك السيارة أو يملك المعرض؟
    #     if not (car.owner == user or car.showroom == user.showroom):
    #         raise ValidationError("ليس لديك صلاحية إضافة صورة لهذه السيارة")

    #     serializer.save()

    def perform_create(self, serializer):
        user = self.request.user
        car = serializer.validated_data.get('car')

        if not car:
            raise ValidationError("يجب تحديد السيارة")

        # المدير العام يمتلك كل الصلاحيات
        if user.is_superuser:
            serializer.save()
            return  # نخرج مباشرة بعد الحفظ

        # تحقق من الصلاحية لبقية المستخدمين
        if not (car.owner == user or car.showroom == user.showroom):
            raise ValidationError("ليس لديك صلاحية إضافة صورة لهذه السيارة")

        serializer.save()