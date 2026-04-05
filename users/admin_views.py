from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from users.models import CustomUser, Notification
from cars.models import Car
from showrooms.models import Showroom
from reservation.models import Reservation
from users.serializers import UserProfileSerializer, AdminUserSerializer
from cars.serializers import CarDetailSerializer, CarCreateUpdateSerializer
from showrooms.serializers import ShowroomDetailSerializer, ShowroomCreateSerializer

class AdminUserViewSet(viewsets.ModelViewSet):
    """إدارة المستخدمين وعمليات التوثيق"""
    queryset = CustomUser.objects.all().order_by('-date_joined')
    serializer_class = AdminUserSerializer
    permission_classes = [permissions.IsAdminUser]
    pagination_class = None  # تعطيل الترقيم لعرض كافة المستخدمين في لوحة المدير

    @action(detail=True, methods=['post'])
    def approve_identity(self, request, pk=None):
        """الموافقة على هوية المستخدم"""
        user = self.get_object()
        user.flag = True  # تمت الموافقة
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
        
        return Response({'status': 'Identity approved'})

    @action(detail=False, methods=['get'])
    def pending_verifications(self, request):
        """جلب المستخدمين الذين رفعوا هوياتهم وبانتظار الموافقة (تم تأكيد هاتفهم أولاً)"""
        users = CustomUser.objects.filter(flag=False, is_phone_verified=True).exclude(id_card_image__in=['', None])
        serializer = self.get_serializer(users, many=True)
        return Response(serializer.data)

class AdminShowroomViewSet(viewsets.ModelViewSet):
    """إدارة المعارض التجارية بشكل كامل"""
    queryset = Showroom.objects.all().order_by('-created_at')
    serializer_class = ShowroomCreateSerializer # استخدام سيريالايزر الإنشاء للتحكم الكامل
    permission_classes = [permissions.IsAdminUser]
    pagination_class = None # تعطيل الترقيم لعرض كافة المعارض في لوحة المدير

    @action(detail=True, methods=['post'])
    def approve_showroom(self, request, pk=None):
        """الموافقة على فتح المعرض"""
        showroom = self.get_object()
        showroom.is_approved = True
        showroom.save()

        # إرسال إشعارات لجميع مدراء المعرض وتوثيقهم تلقائياً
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

        return Response({'status': 'Showroom approved'})

    @action(detail=False, methods=['get'])
    def pending_showrooms(self, request):
        """جلب المعارض التي بانتظار الموافقة (يجب تأكيد هاتف المالك أولاً)"""
        showrooms = Showroom.objects.filter(is_approved=False, managers__is_phone_verified=True).distinct()
        serializer = ShowroomDetailSerializer(showrooms, many=True)
        return Response(serializer.data)

class AdminCarViewSet(viewsets.ModelViewSet):
    """إدارة سيارات المنصة (إضافة، تعديل، حذف) من قبل الإدارة"""
    queryset = Car.objects.all().order_by('-created_at')
    permission_classes = [permissions.IsAdminUser]
    pagination_class = None # تعطيل الترقيم لعرض كافة السيارات في لوحة المدير

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return CarCreateUpdateSerializer
        return CarDetailSerializer

class AdminDashboardStatsView(viewsets.ViewSet):
    """إحصائيات لوحة تحكم المدير"""
    permission_classes = [permissions.IsAdminUser]

    def list(self, request):
        total_users = CustomUser.objects.count()
        total_showrooms = Showroom.objects.count()
        total_cars = Car.objects.count()
        total_reservations = Reservation.objects.count()
        
        pending_users = CustomUser.objects.filter(flag=False, is_phone_verified=True).exclude(id_card_image__in=['', None]).count()
        pending_showrooms = Showroom.objects.filter(is_approved=False, managers__is_phone_verified=True).distinct().count()

        return Response({
            'total_users': total_users,
            'total_showrooms': total_showrooms,
            'total_cars': total_cars,
            'total_reservations': total_reservations,
            'pending_verifications': pending_users + pending_showrooms,
        })
