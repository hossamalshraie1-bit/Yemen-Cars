import os
from pathlib import Path
from datetime import timedelta
import environ  # المكتبة المسؤولة عن قراءة ملف .env

# --- 1. تهيئة نظام البيئة (Environment Initialization) ---
env = environ.Env(
    # تعيين قيم افتراضية وأنواع البيانات
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, [])
)

# مسار المجلد الرئيسي للمشروع
BASE_DIR = Path(__file__).resolve().parent.parent

# قراءة ملف .env الموجود بجانب manage.py
environ.Env.read_env(os.path.join(BASE_DIR, '.env'))

# --- 2. الإعدادات الأساسية (الحصول عليها من .env) ---
# سحب المفتاح السري (Secret Key) من الملف المخفي
SECRET_KEY = env('SECRET_KEY')

# سحب حالة التطوير (Debug) - افتراضياً False للأمان
DEBUG = env.bool('DEBUG', default=False)

# سحب المضيفين المسموح لهم (Allowed Hosts)
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['127.0.0.1', 'localhost', '192.168.43.208', '*'])


# --- 3. تطبيقات المشروع (Installed Apps) ---
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # مكتبات الطرف الثالث
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist', # مضافة لدعم قائمة الحظر الأمنية
    'django_filters',
    'corsheaders', # إضافة المكتبة هنا

    # تطبيقاتنا
    'showrooms',
    'users',
    'cars',
    'reservation',
]

# --- 4. الوسائط (Middleware) ---
MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware', # يجب أن يكون في أعلى القائمة تماماً
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware', # مكتبة WhiteNoise لتقديم الملفات الساكنة في الإنتاج
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# ابحث عن هذه الأسطر واستبدلها بهذا الكود الاحترافي
if DEBUG:
    # في مرحلة التطوير: اسمح للجميع لتسهيل العمل على localhost
    CORS_ALLOW_ALL_ORIGINS = True
else:
    # في مرحلة الإنتاج: اسمح فقط للدومينات الموجودة في ملف .env
    CORS_ALLOW_ALL_ORIGINS = False
    CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])

# السماح بإرسال التوكنز والملفات (مهم لمشروعك)
CORS_ALLOW_CREDENTIALS = True

ROOT_URLCONF = 'Yemen_Cars1.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'Yemen_Cars1.wsgi.application'

# --- 5. قاعدة البيانات (Database) ---
# تدعم هذه الطريقة القوية كلاً من الإعدادات اليدوية أو رابط DATABASE_URL المباشر من Render
DATABASES = {
    'default': env.db('DATABASE_URL', default=f"postgres://{os.getenv('DB_USER')}:{os.getenv('DB_PASS')}@{os.getenv('DB_HOST')}:5432/{os.getenv('DB_NAME')}")
}

# في حالة عدم نجاح الربط التلقائي، يمكن استخدام مكتبة dj-database-url كبديل سريع
import dj_database_url
if os.getenv('DATABASE_URL'):
    DATABASES['default'] = dj_database_url.config(conn_max_age=600, ssl_require=True)

# --- 6. حماية كلمات المرور ---
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# --- 7. الإعدادات الإقليمية (Internationalization) ---
LANGUAGE_CODE = 'ar-sa' # تحويل لغة النظام للأدمن للعربية (اختياري)
TIME_ZONE = 'Asia/Aden' # ضبط التوقيت حسب اليمن لضمان دقة الـ OTP والطلبات
USE_I18N = True
USE_TZ = True

# --- 8. الملفات الساكنة والوسائط (Static & Media) ---
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# المجلد الآمن لصور الهوية (Secure Docs) - محمي من الوصول العام
SECURE_DOCS_ROOT = BASE_DIR / 'secure_docs'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# --- 9. إعدادات المستخدم المخصص (Custom User Model) ---
AUTH_USER_MODEL = 'users.CustomUser'

# --- إعدادات ربط الإشعارات (Notiflo SMS) ---
SMS_API_KEY = env('SMS_API_KEY', default='')
SMS_DEVICE_ID = env('SMS_DEVICE_ID', default='4')

# --- 10. إعدادات REST Framework ---
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated', 
    ),
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 10,
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle'
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '5/min',   # تحديد معدل الطلبات للزوار
        'user': '100/min', # تحديد معدل الطلبات للمستخدمين
    }
}

# --- 12. إعدادات الأمان السحابية والإنتاجية (محمية) ---
if not DEBUG:
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    X_FRAME_OPTIONS = 'DENY'
    # SECURE_SSL_REDIRECT = True # قم بتفعيلها إذا كان لديك SSL بعد إضافة النطاق

# --- 13. إعدادات البريد الإلكتروني (Email Setup) ---
# --- 13. إعدادات البريد الإلكتروني الجديدة (Google API Bridge) 🚀 ---
# رابط جسر جوجل لتخطي كافة أنواع الحظر (SMTP & Domain Checks)
GOOGLE_MAIL_BRIDGE_URL = env('GOOGLE_MAIL_BRIDGE_URL', default='')

# --- 14. إعدادات تخزين الصور (ImgBB API) لضمان الثبات في اليمن 🖼️ ---
IMGBB_API_KEY = env('IMGBB_API_KEY', default='b5f2026be01609bbde59ae8d34272259')

# إعدادات Gmail الأصلية (كمسار بديل فقط)
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 465
EMAIL_USE_SSL = True
EMAIL_TIMEOUT = 10
EMAIL_HOST_USER = env('EMAIL_HOST_USER', default='').strip()
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD', default='').strip().replace(' ', '')
DEFAULT_FROM_EMAIL = f"Yemen Cars <{EMAIL_HOST_USER}>"


# --- 11. إعدادات JWT المتقدمة والمؤمنة (Advanced SimpleJWT) ---
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=60),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=1),
    'ROTATE_REFRESH_TOKENS': True,      # تدوير التوكن عند كل تجديد (أمان عالي)
    'BLACKLIST_AFTER_ROTATION': True,   # إبطال التوكن القديم فوراً (أمان عالي)
    
    'ALGORITHM': 'HS256',
    # استخدام مفتاح خاص للـ JWT من الـ env أو استخدام مفتاح المشروع كبديل
    'SIGNING_KEY': env('JWT_SIGNING_KEY', default=SECRET_KEY),
    
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
    
    'AUTH_TOKEN_CLASSES': ('rest_framework_simplejwt.tokens.AccessToken',),
    'TOKEN_TYPE_CLAIM': 'token_type',
}

# --- 11. إعدادات سجلات الأمان (Security Logging) ---
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'security_file': {
            'level': 'INFO',
            'class': 'logging.FileHandler',
            'filename': os.path.join(BASE_DIR, 'logs/security.log'),
            'formatter': 'verbose',
        },
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'security': {
            'handlers': ['security_file', 'console'],
            'level': 'INFO',
            'propagate': True,
        },
    },
}

# التأكد من وجود مجلد اللوجات
if not os.path.exists(os.path.join(BASE_DIR, 'logs')):
    os.makedirs(os.path.join(BASE_DIR, 'logs'))