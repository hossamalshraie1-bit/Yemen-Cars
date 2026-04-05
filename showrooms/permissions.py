from rest_framework import permissions

class IsSuperUserOrReadOnly(permissions.BasePermission):
    """المدير العام له كامل الصلاحيات، البقية للقراءة فقط"""
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_superuser)

class IsShowroomManagerOrAdmin(permissions.BasePermission):
    """
    يسمح بالتعديل فقط إذا كان المستخدم:
    1. مدير عام للنظام (Superuser).
    2. أو هو المدير المعين لهذا المعرض تحديداً.
    """
    def has_object_permission(self, request, view, obj):
        # القراءة مسموحة للجميع
        if request.method in permissions.SAFE_METHODS:
            return True
        
        # المدير العام له صلاحية مطلقة
        if request.user.is_superuser:
            return True
            
        # مدير المعرض يمكنه تعديل معرضه الخاص فقط
        # (نقارن المعرض الحالي بالمعرض المرتبط ببروفايل المستخدم)
        return bool(request.user.showroom == obj)