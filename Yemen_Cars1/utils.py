import sys
import requests # لإرسال طلبات الـ API
from io import BytesIO
from PIL import Image
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.conf import settings # للوصول لمفاتيح الـ .env من ملف الإعدادات
from django.core.mail import send_mail # مهام البريد الإلكتروني

# --- 1. دالة ضغط الصور (التي أنشأناها سابقاً) ---
def compress_image(image_field, quality=70, max_width=1200):
    if not image_field:
        return None
    img = Image.open(image_field)
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    if img.width > max_width:
        output_size = (max_width, int((max_width / img.width) * img.height))
        img = img.resize(output_size, Image.LANCZOS)
    output = BytesIO()
    img.save(output, format='WebP', quality=quality, optimize=True)
    output.seek(0)
    return InMemoryUploadedFile(
        output, 'ImageField', 
        f"{image_field.name.split('.')[0]}.webp", 
        'image/webp', sys.getsizeof(output), None
    )

# --- 2. دالة إرسال الـ SMS الحقيقية (الجديدة) ---
def send_sms_gateway(phone, message):
    """
    تقوم هذه الدالة بإرسال رسالة SMS حقيقية عبر API خارجي.
    تم تجهيزها للعمل مع منصة Notiflo بالصيغة الموصى بها.
    """
    import json # تأكدنا من استيراد مكتبة json للتعامل مع devices
    
    # جلب المفتاح الحقيقي ورقم الجهاز من إعدادات Django (والتي تسحبها من .env)
    api_key = getattr(settings, 'SMS_API_KEY', '')
    device_id = getattr(settings, 'SMS_DEVICE_ID', '4')
    
    # رابط الـ API الخاص بـ Notiflo لإرسال الـ SMS
    api_url = "https://app.notiflo.com/services/send.php" 
    
    # هيكل البيانات الذي يتم إرساله إلى Notiflo كما هو موصى به تماماً
    payload = {
        "key": api_key,
        "number": phone,
        "message": message,
        "option": "0",
        "devices": json.dumps([str(device_id)]), # يأخذ رقم الجهاز من البيئة المخفية
        "type": "sms",
        "prioritize": "1"
    }

    try:
        # في بيئة التطوير (DEBUG=True)، سنكتفي بالطباعة لتوفير الرصيد
        # ولكن بما أنك وضعت المفتاح الحقيقي، يمكنك إزالة هذا الشرط لاحقاً لتجربة الإرسال المباشر حتى في التطوير
        if getattr(settings, 'DEBUG', False):
            print(f"\n--- [DEBUG SMS - NOTIFLO] ---\nTO: {phone}\nMSG: {message}\n------------------\n")
            # return True # قم بتعليق هذا السطر أو حذفه إذا أردت إرسال الرسالة فعلياً أثناء التطوير
            
        # إرسال الطلب (Data بدلاً من Json كما يطلب الـ API الخاص بهم ليكون Form Data)
        response = requests.post(api_url, data=payload, timeout=10)
        
        # طباعة الرد الوارد من المنصة لأغراض التتبع والديباج
        res_data = response.json()
        print(f"Notiflo Response: {res_data}")
        
        if response.status_code == 200:
            return True
        return False

    except Exception as e:
        print(f"خطأ في إرسال الـ SMS عبر Notiflo: {str(e)}")
        return False

# --- 3. دالة إرسال الإيميلات المخصصة (جديدة) ---
def send_custom_email_otp(email, otp, context="register"):
    """
    إرسال بريد إلكتروني مخصص لرمز التحقق حسب السياق (تسجيل جديد، إعادة إرسال، أو استعادة كلمة المرور).
    """
    if context == "register":
        subject = 'رمز التحقق لتفعيل حسابك - Yemen Cars'
        title = "تفعيل الحساب الجديد"
        text = "أهلاً بك،<br>لقد طلبت إنشاء حساب جديد. الرمز الخاص بك هو:"
    elif context == "resend":
        subject = 'رمز تحقق جديد - Yemen Cars'
        title = "إعادة إرسال رمز التحقق"
        text = "أهلاً بك،<br>بناءً على طلبك، قمنا بتوليد رمز تحقق جديد لك. الرمز الخاص بك هو:"
    elif context == "reset_password":
        subject = 'رمز استعادة كلمة المرور - Yemen Cars'
        title = "استعادة كلمة المرور"
        text = "أهلاً بك،<br>لقد تلقينا طلباً لاستعادة كلمة المرور الخاصة بحسابك. الرمز الخاص بك هو:"
        
    plain_message = f'''أهلاً بك في منصة Yemen Cars.

رمز التحقق الخاص بك هو: {otp}

هذا الرمز صالح لمدة 15 دقيقة فقط، يرجى عدم مشاركته مع أحد.

مع تحيات فريق Yemen Cars.
'''

    html_message = f"""
    <div dir="rtl" style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; text-align: right; color: #333; background-color: #f9f9f9; padding: 30px; border-radius: 10px; border: 1px solid #e0e0e0; max-width: 500px; margin: auto; box-shadow: 0 4px 6px rgba(0,0,0,0.05);">
        <div style="text-align: center; margin-bottom: 20px;">
            <h2 style="color: #1a73e8; margin: 0;">منصة Yemen Cars</h2>
        </div>
        <div style="background-color: #e8f0fe; color: #1a73e8; padding: 10px; border-radius: 5px; text-align: center; margin-bottom: 20px; font-weight: bold; font-size: 18px;">
            {title}
        </div>
        <p style="font-size: 16px; line-height: 1.6;">{text}</p>
        
        <div style="background-color: #1a73e8; color: #ffffff; font-size: 28px; font-weight: bold; text-align: center; padding: 15px; margin: 25px 0; border-radius: 8px; letter-spacing: 8px;">
            {otp}
        </div>
        
        <p style="font-size: 14px; color: #d93025; font-weight: bold;">⚠️ تحذير: هذا الرمز صالح لمدة 15 دقيقة فقط. يرجى عدم مشاركته مع أي شخص.</p>
        
        <hr style="border: 0; border-top: 1px solid #e0e0e0; margin: 20px 0;">
        <p style="font-size: 13px; color: #666;">مع أطيب التحيات،<br><b>فريق عمل Yemen Cars</b></p>
    </div>
    """

    # --- ضبط إرسال الإيميل عبر Resend API (لضمان تخطي حظر السيرفرات السحابية) ---
    resend_api_key = getattr(settings, 'RESEND_API_KEY', '')
    resend_from_email = getattr(settings, 'RESEND_FROM_EMAIL', 'onboarding@resend.dev')
    
    api_url = "https://api.resend.com/emails"
    headers = {
        "Authorization": f"Bearer {resend_api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "from": resend_from_email,
        "to": [email],
        "subject": subject,
        "html": html_message
    }

    try:
        # إرسال الطلب عبر الويب (API) بدلاً من الـ SMTP الممنوع في أغلب السيرفرات
        response = requests.post(api_url, headers=headers, json=payload, timeout=15)
        res_data = response.json()
        print(f"Resend API Response: {res_data}")
        
        if response.status_code in [200, 201, 202, 204]:
            return True
        else:
            # إذا فشل، نرفع الخطأ لكي يعرف النظام بذلك
            raise Exception(f"Resend Error: {res_data}")

    except Exception as e:
        # طباعة الخطأ في سجلات السيرفر
        print(f"CRITICAL ERROR: Failed to send email via Resend to {email}. Error: {str(e)}")
        raise e