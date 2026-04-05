from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from cars.models import Car
from .models import Reservation
from users.models import Notification  # الخطوة 1: استيراد موديل الإشعارات الجديد

@receiver(post_save, sender=Car)
def match_car_with_requests(sender, instance, created, **kwargs):
    """
    تنبيه: تعمل عند إضافة سيارة جديدة للبحث عن طلبات مطابقة بنسبة ذكاء > 80%.
    """
    if created and instance.status == 'available':
        from reservation.models import Reservation
        # البحث عن كافة الطلبات النشطة
        active_requests = Reservation.objects.filter(status='active')

        for request in active_requests:
            score = calculate_match_score(request, instance)
            if score >= 80:
                # تحديث حالة الطلب وإرسال إشعار احترافي
                request.status = 'notified'
                request.notified_at = timezone.now()
                request.save()
                create_smart_notification(request.user, instance, score)

@receiver(post_save, sender=Reservation)
def match_request_with_existing_cars(sender, instance, created, **kwargs):
    """
    تعمل عند إنشاء طلب جديد للبحث في السيارات الموجودة مسبقاً بنسبة > 80%.
    """
    if created:
        from cars.models import Car
        available_cars = Car.objects.filter(status='available')
        
        best_match = None
        highest_score = 0
        
        for car in available_cars:
            score = calculate_match_score(instance, car)
            if score >= 80 and score > highest_score:
                highest_score = score
                best_match = car
        
        if best_match:
            instance.status = 'notified'
            instance.notified_at = timezone.now()
            instance.save()
            create_smart_notification(instance.user, best_match, highest_score)
        else:
            # إشعار تأكيد الاستلام العادي لو لم يجد مطابقة فورية
            Notification.objects.create(
                user=instance.user,
                title="تم استلام طلبك بنجاح",
                message=f"لقد استلمنا طلبك لسيارة ({instance.name} {instance.model}). سنقوم بفحص كافة السيارات الجديدة المضافة للمنصة وإشعارك فور توفر طلبك بنسبة مطابقة عالية.",
            )

def calculate_match_score(reservation, car):
    """
    خوارزمية حساب نسبة التطابق (ذكاء اصطناعي مبسط):
    1. الماركة (Name): 35 نقطة
    2. النوع (Type): 25 نقطة
    3. الموديل (Year): 25 نقطة (تطابق تام) أو 15 نقطة (+/- سنة)
    4. اللون (Color): 15 نقطة
    المجموع الكلي: 100 نقطة.
    """
    score = 0
    
    # 1. الماركة
    if reservation.name.lower() in car.name.lower() or car.name.lower() in reservation.name.lower():
        score += 35
        
    # 2. النوع
    if reservation.type.lower() == car.type.lower():
        score += 25
        
    # 3. الموديل
    try:
        res_year = int(reservation.model)
        car_year = int(car.model)
        if res_year == car_year:
            score += 25
        elif abs(res_year - car_year) <= 1:
            score += 15
    except: pass
    
    # 4. اللون
    if reservation.color.lower() in car.color.lower() or car.color.lower() in reservation.color.lower():
        score += 15
        
    return score

def create_smart_notification(user, car, score):
    """
    إنشاء إشعار احترافي يحتوي على تفاصيل السيارة ورابطها.
    """
    # صياغة الرسالة مع رابط وتفاصيل
    message = (
        f"أبشر! وجدنا سيارة تطابق طلبك بنسبة {score}%.\n"
        f"المواصفات: {car.name} موديل {car.model} ({car.color}).\n"
        f"السعر: {car.price} $\n"
        f"انقر هنا لمشاهدة كافة التفاصيل والصور الخاص بالسيارة."
    )
    
    Notification.objects.create(
        user=user,
        title="أبشر! توفر طلبك الآن",
        message=message,
        car=car # ربط السيارة للإحالة المباشرة في الفرونت إند
    )
    print(f"--- [تم إرسال إشعار مطابقة ذكية ({score}%) للمستخدم: {user.username}] ---")

@receiver(post_save, sender=Reservation)
def notify_on_reservation_creation(sender, instance, created, **kwargs):
    # تم دمج المنطق في match_request_with_existing_cars للأداء
    pass