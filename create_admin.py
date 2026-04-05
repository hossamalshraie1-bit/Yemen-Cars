import os
import django

# ضبط البيئة
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "Yemen_Cars1.settings")
django.setup()

from django.contrib.auth import get_user_model

User = get_user_model()

# بيانات المسؤول
username = "Hossam"        # اختر اسم المستخدم
email = "hsamalshray86@gmail.com"  # البريد الإلكتروني
password = "772893790!"    # كلمة مرور قوية

# التحقق إذا المستخدم موجود مسبقًا
if not User.objects.filter(username=username).exists():
    User.objects.create_superuser(username=username, email=email, password=password)
    print("✅ Superuser تم إنشاؤه بنجاح!")
else:
    print("⚠️ Superuser موجود مسبقًا.")