from rest_framework import permissions

class IsVerifiedUser(permissions.BasePermission):
    """صلاحية تمنع المستخدم من إضافة سيارة إلا إذا كان flag=True (هويته مثبتة) وبريده وهاتفه مفعلان"""
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        user = request.user
        return bool(user and user.is_authenticated and user.flag and user.is_phone_verified and user.is_email_verified)

class IsOwnerOrShowroomManager(permissions.BasePermission):
    """صلاحية تمنع التعديل والحذف إلا للمالك أو مدير المعرض"""
    def has_object_permission(self, request, view, obj):

        # المدير العام لديه كل الصلاحيات
        if request.user.is_superuser:
            return True

        if request.method in permissions.SAFE_METHODS:
            return True
        
        # إذا كان المستخدم هو المالك الشخصي للسيارة
        if obj.owner == request.user:
            return True
            
        # إذا كان المستخدم مديراً للمعرض الذي يمتلك السيارة
        if obj.showroom and request.user.showroom == obj.showroom:
            return True

        # car = obj if isinstance(obj, Car) else obj.car

        # return car.owner == request.user or (car.showroom and car.showroom == request.user.showroom)
            
        return False
