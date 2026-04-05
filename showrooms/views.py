from rest_framework import viewsets, permissions, status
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
    خدمة توريد مستندات السجل التجاري بشكل آمن كلياً (Production-Grade).
    المتطلبات:
    - Authorization Header: Bearer <token>
    - User Status: is_superuser = True
    """
    permission_classes = [IsPlatformSuperAdmin]
    throttle_classes = [throttling.UserRateThrottle] # حماية من هجمات الإغراق Enumeration

    def get(self, request, pk):
        ip = request.META.get('REMOTE_ADDR')
        
        # 1. جلب الكائن مع إخفاء الأخطاء التفصيلية (404 للجميع في حال عدم وجود الصلاحية أو الملف)
        showroom = get_object_or_404(Showroom, pk=pk)

        # 2. التأكد من وجود ملف السجل
        if not showroom.crn_document:
            logger.error(f"FILE MISSING | Showroom: {pk} | Request by: {request.user.id} | IP: {ip}")
            return Response(status=status.HTTP_404_NOT_FOUND)

        # 3. تسجيل الوصول الناجح للأغراض الرقابية (Audit Log)
        logger.info(f"SECURE ACCESS | Document Served | Showroom: {pk} | Admin: {request.user.id} | IP: {ip}")

        try:
            # 4. إرسال الملف بشكل آمن كتحميل (Attachment)
            # نفتح الملف برمجياً لمنع الوصول المباشر عبر الروابط العامة
            file_handle = showroom.crn_document.open()
            
            response = FileResponse(
                file_handle,
                content_type='application/octet-stream', # فرض التعامل كملف خام للأمان
                as_attachment=True,
                filename=f"showroom_crn_{showroom.id}.png" # إخفاء الاسم الأصلي للملف على الخادم
            )
            
            # منع التخزين المؤقت للملفات الحساسة
            response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
            return response
            
        except Exception as e:
            logger.critical(f"SERVER ERROR serving file | Showroom: {pk} | Error: {str(e)}")
            return Response(
                {"detail": "حدث خطأ أثناء معالجة الطلب."}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
