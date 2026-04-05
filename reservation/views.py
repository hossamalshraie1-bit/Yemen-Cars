from rest_framework import viewsets, permissions, status, filters
from rest_framework.response import Response
from rest_framework.decorators import action # إضافة للإجراءات المخصصة
from django_filters.rest_framework import DjangoFilterBackend
from .models import Reservation
from .serializers import ReservationSerializer, AdminReservationSerializer
from .permissions import IsOwner

class ReservationViewSet(viewsets.ModelViewSet):
    """
    إدارة طلبات توفير السيارات (CRUD):
    - مسموح فقط للمستخدمين المسجلين (IsAuthenticated).
    - لا يرى المستخدم إلا طلباته الخاصة.
    - لا يعدل أو يحذف إلا طلباته الخاصة (IsOwner).
    """
    serializer_class = ReservationSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwner]

    # --- الإضافة الجديدة: محرك البحث والفرز ---
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['status', 'type'] # يسمح للمستخدم بالبحث عن طلباته حسب الحالة
    ordering_fields = ['created_at']
    # ---------------------------------------

    def get_queryset(self):
        """تصفية قاعدة البيانات لتعيد فقط الطلبات التابعة للمستخدم الحالي."""
        return Reservation.objects.filter(user=self.request.user).order_by('-created_at')

    def perform_create(self, serializer):
        """ربط الطلب بالمستخدم الحالي أمنياً."""
        serializer.save(user=self.request.user)

    def create(self, request, *args, **kwargs):
        """تخصيص الرد عند الإضافة الناجحة."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        
        headers = self.get_success_headers(serializer.data)
        return Response({
            "message": "تم تسجيل طلب توفير السيارة بنجاح. سيتم إشعارك فور توفرها.",
            "data": serializer.data
        }, status=status.HTTP_201_CREATED, headers=headers)

    # --- الإضافة الجديدة: حماية التعديل بناءً على الحالة ---
    def perform_update(self, serializer):
        instance = self.get_object()
        if instance.status != 'active':
            from rest_framework.exceptions import ValidationError
            raise ValidationError("لا يمكن تعديل طلب تم إشعاره أو انتهت صلاحيته.")
        serializer.save()
    # --------------------------------------------------

    def update(self, request, *args, **kwargs):
        """تخصيص الرد عند التعديل."""
        response = super().update(request, *args, **kwargs)
        return Response({
            "message": "تم تحديث بيانات الطلب بنجاح.",
            "data": response.data
        }, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get'])
    def suggested_cars(self, request, pk=None):
        reservation = self.get_object()
        from cars.models import Car
        from cars.serializers import CarListSerializer
        from django.db.models import Q
        
        # خوارزمية المطابقة الذكية بناءً على عدة معايير (ماركة، فئة، موديل، لون)
        
        # القائمة الأساسية: سيارات متوفرة
        base_qs = Car.objects.filter(status='available').distinct()

        # 1. محاولة مطابقة الماركة والفئة معاً (أولوية قصوى)
        q1 = base_qs.filter(name__icontains=reservation.name, type__iexact=reservation.type)
        
        # 2. محاولة مطابقة سنة الموديل
        q2 = q1.filter(model=reservation.model) if q1.exists() else base_qs.filter(model=reservation.model)
        
        # 3. محاولة مطابقة اللون
        q3 = q2.filter(color__icontains=reservation.color) if q2.exists() else q2

        # تجميع النتائج: إذا وجدنا تطابقاً قوياً (q3) نأخذه، وإلا نتراجع للمستوى الأقل (q2) ثم (q1)
        if q3.exists():
            results = q3
        elif q2.exists():
            results = q2
        elif q1.exists():
            results = q1
        else:
            # إذا لم نجد تطابقاً مركباً، نبحث عن أي سيارة تطابق الماركة "أو" الفئة "أو" الموديل
            results = base_qs.filter(
                Q(name__icontains=reservation.name) | 
                Q(type__iexact=reservation.type) |
                Q(model__iexact=reservation.model)
            )

        # الاكتفاء بأفضل 4 خيارات
        suggested = results[:4]

        # استخدام CarListSerializer لعرض بيانات سريعة وصور
        serializer = CarListSerializer(suggested, many=True, context={'request': request})
        
        # إضافة نسبة التطابق لكل سيارة للعرض الذكي في الواجهة
        from reservation.signals import calculate_match_score
        data = serializer.data
        for i, car_obj in enumerate(suggested):
            data[i]['match_score'] = calculate_match_score(reservation, car_obj)
            
        return Response(data)

    def destroy(self, request, *args, **kwargs):
        """تخصيص الرد عند الحذف."""
        super().destroy(request, *args, **kwargs)
        return Response({
            "message": "تم حذف الطلب بنجاح."
        }, status=status.HTTP_200_OK)

class AdminReservationViewSet(viewsets.ModelViewSet):
    """
    إدارة طلبات توفير السيارات الخاصة بالمدير (Admin):
    - مسموح فقط للمدراء (IsAdminUser).
    - يستطيع العرض والتعديل والحذف وتغيير الحالة لأي طلب.
    """
    queryset = Reservation.objects.all().order_by('-created_at')
    serializer_class = AdminReservationSerializer
    permission_classes = [permissions.IsAdminUser]

    filter_backends = [DjangoFilterBackend, filters.OrderingFilter, filters.SearchFilter]
    filterset_fields = ['status', 'type', 'color']
    search_fields = ['name', 'model', 'user__name', 'user__email', 'user__phone']
    ordering_fields = ['created_at']

    def update(self, request, *args, **kwargs):
        """تخصيص الرد عند التعديل للإشعار بنجاح التحديث."""
        response = super().update(request, *args, **kwargs)
        return Response({
            "message": "تم تحديث الطلب بنجاح.",
            "data": response.data
        }, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        super().destroy(request, *args, **kwargs)
        return Response({
            "message": "تم حذف الطلب بنجاح."
        }, status=status.HTTP_200_OK)