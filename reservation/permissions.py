from rest_framework import permissions

class IsOwner(permissions.BasePermission):
    """
    تسمح فقط لصاحب الطلب بالوصول إليه وتعديله أو حذفه.
    """
    def has_object_permission(self, request, view, obj):
        # التأكد من أن المستخدم المرتبط بالطلب هو نفسه المستخدم الحالي
        return obj.user == request.user