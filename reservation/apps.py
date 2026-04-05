from django.apps import AppConfig

class ReservationConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'reservation'

    def ready(self):
        # استدعاء ملف السجنالز عند تشغيل التطبيق
        import reservation.signals