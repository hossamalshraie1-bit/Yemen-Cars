from rest_framework import viewsets, permissions, status, filters
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.decorators import action
from django.db.models import Count # مضاف لتحسين أداء عد السيارات
from .models import Showroom
from .serializers import (
    ShowroomListSerializer, 
    ShowroomDetailSerializer, 
    ShowroomCreateSerializer, 
    ShowroomUpdateSerializer
)
from .permissions import IsShowroomManagerOrAdmin

class ShowroomViewSet(viewsets.ModelViewSet):
    """
    إدارة المعارض بدقة عالية وأداء محسن.
    """
    filter_backends = [filters.SearchFilter]
    search_fields = ['name']

    def get_queryset(self):
        qs = Showroom.objects.annotate(
            cars_count_attr=Count('cars')
        ).prefetch_related('managers').all()
        
        user = self.request.user
        if user.is_authenticated and user.is_superuser:
            return qs
        if user.is_authenticated and user.showroom:
            # يمكن للمدير رؤية معرضه حتى لو لم يوافق عليه بعد، ويرى المعارض المعتمدة الأخرى
            from django.db.models import Q
            return qs.filter(Q(is_approved=True) | Q(id=user.showroom.id))
        return qs.filter(is_approved=True)

    def get_serializer_class(self):
        """اختيار السيريالايزر المناسب بناءً على العملية"""
        if self.action == 'list':
            return ShowroomListSerializer
        if self.action == 'retrieve':
            return ShowroomDetailSerializer
        if self.action == 'create':
            return ShowroomCreateSerializer
        if self.action in ['update', 'partial_update']:
            return ShowroomUpdateSerializer
        return ShowroomDetailSerializer

    def get_permissions(self):
        """تخصيص الصلاحيات لكل طلب"""
        if self.action in ['list', 'retrieve']:
            permission_classes = [permissions.AllowAny]
        elif self.action == 'create':
            permission_classes = [permissions.IsAdminUser]
        elif self.action in ['update', 'partial_update']:
            permission_classes = [permissions.IsAuthenticated, IsShowroomManagerOrAdmin]
        elif self.action in ['destroy', 'approve']:
            permission_classes = [permissions.IsAdminUser]
        else:
            permission_classes = [permissions.IsAuthenticated]
            
        return [permission() for permission in permission_classes]

    def update(self, request, *args, **kwargs):
        """تخصيص الرد لزيادة وضوح الأمان للمستخدم"""
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)

        msg = "تم تحديث بيانات المعرض بنجاح."
        if not request.user.is_superuser:
            msg += " (ملاحظة: حقول الهوية محمية ولا يمكن تعديلها إلا عبر الإدارة)."

        return Response({
            "message": msg,
            "status": "success",
            "data": serializer.data
        }, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdminUser])
    def approve(self, request, pk=None):
        """اعتماد المعرض من قبل المدير"""
        showroom = self.get_object()
        showroom.is_approved = True
        showroom.save()

        # إرسال إشعارات لجميع مدراء المعرض وتوثيقهم تلقائياً
        from users.models import Notification
        for manager in showroom.managers.all():
            manager.flag = True # توثيق حساب المدير أيضاً مع المعرض
            manager.save()
            
            Notification.objects.create(
                user=manager,
                title="تم اعتماد معرضك التجاري وتوثيق حسابك",
                message=f"تهانينا! لقد تمت الموافقة على اعتماد معرض '{showroom.name}' وتوثيق حسابك الشخصي كتاجر. يمكنك الآن البدء بإضافة السيارات."
            )
            Notification.objects.create(
                user=manager,
                title="مرحباً بشريكنا الجديد",
                message=f"نحن فخورون بانضمام معرض '{showroom.name}' إلى أسرة اليمن كارز. نتمنى لك تجارة رابحة وتجربة مميزة."
            )

        return Response({
            'detail': f'تم اعتماد معرض "{showroom.name}" بنجاح.',
            'data': ShowroomDetailSerializer(showroom, context={'request': request}).data
        }, status=status.HTTP_200_OK)

import logging
from rest_framework import permissions, status, throttling
from django.http import FileResponse

# 1. إعداد المسجل الأمني (Security Logger)
logger = logging.getLogger('security')

class IsPlatformSuperAdmin(permissions.BasePermission):
    """
    صلاحية صارمة: تسمح فقط للمدير العام للنظام (is_superuser) بالوصول.
    أي محاولة أخرى يتم تسجيلها كتحذير أمني.
    """
    def has_permission(self, request, view):
        is_authorized = bool(
            request.user and 
            request.user.is_authenticated and 
            request.user.is_superuser
        )
        
        if not is_authorized:
            user_id = request.user.id if request.user.is_authenticated else "Anonymous"
            ip = request.META.get('REMOTE_ADDR')
            logger.warning(
                f"UNAUTHORIZED ACCESS ATTEMPT | User: {user_id} | IP: {ip} | "
                f"Path: {request.path} | Method: {request.method}"
            )
        return is_authorized

class ServeShowroomDocumentView(APIView):
    """
    خدمة تحويل السجل التجاري (المشفر بـ Base64) إلى ملف حقيقي للتحميل.
    تسمح للمدراء فقط بتحميل الملف مباشرة وباسم (اسم المعرض + رقم السجل).
    """
    permission_classes = [IsPlatformSuperAdmin]
    throttle_classes = [throttling.UserRateThrottle]

    def get(self, request, pk):
        import base64
        from django.http import HttpResponse
        
        # 1. جلب بيانات المعرض
        showroom = get_object_or_404(Showroom, pk=pk)
        
        # 2. التأكد من وجود سجل تجاري مشفر
        if not showroom.crn_document_base64:
            return Response({"error": "لا يوجد سجل تجاري مرفوع لهذا المعرض."}, status=status.HTTP_404_NOT_FOUND)

        try:
            # 3. معالجة نص Base64 (إزالة البادئة data:image/webp;base64, إذا وجدت)
            b64_data = showroom.crn_document_base64
            if "," in b64_data:
                b64_data = b64_data.split(",")[1]
            
            # فك تشفير البيانات
            decoded_file = base64.b64decode(b64_data)
            
            # 4. تحديد اسم الملف (اسم المعرض + رقم السجل)
            # تنظيف الاسم من الرموز التي قد تسبب مشاكل في المتصفح
            safe_name = "".join(x for x in showroom.name if x.isalnum() or x in " -_")
            filename = f"{safe_name}_CRN_{showroom.crn}.webp"
            
            # 5. إرسال الاستجابة كملف للتحميل
            response = HttpResponse(decoded_file, content_type='image/webp')
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            
            # منع التخزين المؤقت للأمان
            response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
            
            logger.info(f"SECURE DOWNLOAD | Document Downloaded | Showroom: {pk} | Admin: {request.user.id}")
            return response
            
        except Exception as e:
            logger.critical(f"ERROR serving document to file | Showroom: {pk} | Error: {str(e)}")
            return Response(
                {"detail": "حدث خطأ أثناء معالجة ملف السجل التجاري."}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
