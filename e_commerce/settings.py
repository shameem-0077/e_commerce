import environ
import os
from pathlib import Path
import sentry_sdk
from sentry_sdk.integrations.django import DjangoIntegration
import logging

# Initialize environment variables
env = environ.Env()


# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Read the .env file
environ.Env.read_env(os.path.join(BASE_DIR, '.env'))

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = env('SECRET_KEY')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env.bool("DEBUG", default=False)

ALLOWED_HOSTS = env.list("ALLOWED_HOSTS")


USE_X_FORWARDED_HOST = True
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',
    'django.contrib.sites',
    'django.contrib.sitemaps',

    'mptt',
    'oauth2_provider',
    'rest_framework',
    'django_filters',
    'corsheaders',
    'django_ckeditor_5',
    'django_q',
    'django_prometheus',
    'widget_tweaks',
    'django_summernote',
    'django_user_agents',
    'django_select2',
    'crispy_forms',
    'crispy_bootstrap4',
    'mailqueue',
    'storages',
    'axes',

    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'allauth.socialaccount.providers.google',
    'allauth.socialaccount.providers.facebook',

    'drf_yasg',
    'core',
    'users',
    'cms',
    'products',
    'carts',
    'ratings',
    'wishlists',
    'orders',
]

SITE_ID = 1

MIDDLEWARE = [
    'django_prometheus.middleware.PrometheusBeforeMiddleware',
    'django_user_agents.middleware.UserAgentMiddleware',
    'django.middleware.security.SecurityMiddleware',
    "django.middleware.gzip.GZipMiddleware",
    'django.contrib.sessions.middleware.SessionMiddleware',
    "corsheaders.middleware.CorsMiddleware",
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    "querycount.middleware.QueryCountMiddleware",

    "allauth.account.middleware.AccountMiddleware",
    "core.middlewares.RequestMiddleware",
    # "core.middlewares.RestrictSwaggerIPMiddleware",
    "core.middlewares.RequestLoggingMiddleware",
    'axes.middleware.AxesMiddleware',
    'django_prometheus.middleware.PrometheusAfterMiddleware',
]

AUTHENTICATION_BACKENDS  = [
    # Django
    'axes.backends.AxesStandaloneBackend',
    'django.contrib.auth.backends.ModelBackend',
    'users.backends.ActiveUserModelBackend',

    # `allauth` specific authentication methods, such as login by email
    'allauth.account.auth_backends.AuthenticationBackend',
]


ROOT_URLCONF = 'e_commerce.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, "templates")],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                # `allauth` needs this from django
                'django.template.context_processors.request',
            ],
        },
    },
]

WSGI_APPLICATION = 'e_commerce.wsgi.application'

SOCIALACCOUNT_PROVIDERS = {
    'google': {
        'SCOPE': [
            'profile',
            'email',
        ],
    }
}

# SOCIALACCOUNT_ADAPTER = 'adarc_computers.adapters.CustomSocialAccountAdapter'

GOOGLE_CALLBACK_URL = 'http://localhost:8000/api/v1/users/google/auth-callback/'
FACEBOOK_CALLBACK_URL = 'http://localhost:8000/api/v1/users/facebook/auth-callback/'

CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap4"
CRISPY_TEMPLATE_PACK = "bootstrap4"

# MAILQUEUE_CELERY = True
MAILQUEUE_QUEUE_UP = True
MAILQUEUE_LIMIT = 50
MAILQUEUE_STORAGE = True

# Database
if not DEBUG:
    DATABASES = {
        'default': {
            'ENGINE': 'django_prometheus.db.backends.postgresql',
            'NAME': env('POSTGRES_DB'),
            'USER': env('POSTGRES_USER'),
            'PASSWORD': env('POSTGRES_PASSWORD'),
            'HOST': env('POSTGRES_HOST'),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django_prometheus.db.backends.postgresql',
            'NAME': env('LOCAL_POSTGRES_DB'),
            'USER': env('LOCAL_POSTGRES_USER'),
            'PASSWORD': env('LOCAL_POSTGRES_PASSWORD'),
            'HOST': env('LOCAL_POSTGRES_HOST'),
        }
    }


SWAGGER_SETTINGS = {
    'SECURITY_DEFINITIONS': {
        'Bearer': {
            'type': 'apiKey',
            'name': 'Authorization',
            'in': 'header',
            'description': 'Bearer <token>',
        }
    },
}

SUMMERNOTE_THEME = 'bs4'

SUMMERNOTE_CONFIG = {
    # Using SummernoteWidget - iframe mode, default
    # 'iframe': True,

    # Or, you can set it to `False` to use SummernoteInplaceWidget by default - no iframe mode
    # In this case, you have to load Bootstrap/jQuery sources and dependencies manually.
    # Use this when you're already using Bootstrap/jQuery based themes.
    'iframe': False,

    # You can put custom Summernote settings
    'summernote': {
        # As an example, using Summernote Air-mode
        'airMode': False,

        # Change editor size
        'width': '100%',
        'height': '480',

        # Use proper language setting automatically (default)
        'lang': None,

        # Toolbar customization
        # https://summernote.org/deep-dive/#custom-toolbar-popover
        'toolbar': [
            ['style', ['style']],
            ['font', ['bold', 'underline', 'clear']],
            ['fontname', ['fontname']],
            ['color', ['color']],
            ['para', ['ul', 'ol', 'paragraph']],
            ['table', ['table']],
            ['insert', ['link', 'picture', 'video']],
            ['view', ['fullscreen', 'codeview', 'help']],
        ],

        # Or, explicitly set language/locale for editor
        # 'lang': 'ko-KR',

        # You can also add custom settings for external plugins
        
        'codemirror': {
            'mode': 'htmlmixed',
            'lineNumbers': 'true',
            # You have to include theme file in 'css' or 'css_for_inplace' before using it.
            'theme': 'monokai',
        },
    },

    # Require users to be authenticated for uploading attachments.
    # 'attachment_require_authentication': True,

    # Set `upload_to` function for attachments.
    # 'attachment_upload_to': my_custom_upload_to_func(),

    # Set custom storage class for attachments.
    # 'attachment_storage_class': 'my.custom.storage.class.name',

    # Set custom model for attachments (default: 'django_summernote.Attachment')
    # 'attachment_model': 'my.custom.attachment.model', # must inherit 'django_summernote.AbstractAttachment'

    # You can completely disable the attachment feature.
    # 'disable_attachment': False,

    # Set to `False` to return attachment paths in relative URIs.
    'attachment_absolute_uri': True,

    

    # You can add custom css/js for SummernoteWidget.
    # 'css': (
    # ),
    # 'js': (
    # ),

    # You can also add custom css/js for SummernoteInplaceWidget.
    # !!! Be sure to put {{ form.media }} in template before initiate summernote.
    # 'css_for_inplace': (
    # ),
    # 'js_for_inplace': (
    # ),

    # Codemirror as codeview
    # If any codemirror settings are defined, it will include codemirror files automatically.
    # 'css': (
    #     '//cdnjs.cloudflare.com/ajax/libs/codemirror/5.29.0/theme/monokai.min.css',
    # ),

    # Lazy initialization
    # If you want to initialize summernote at the bottom of page, set this as True
    # and call `initSummernote()` on your page.
    # 'lazy': True,

    # To use external plugins,
    # Include them within `css` and `js`.
    # 'js': {
    #     '/some_static_folder/summernote-ext-print.js',
    #     '//somewhere_in_internet/summernote-plugin-name.js',
    # },
}


#localhost:5173 my react app url
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS")
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS")

customColorPalette = [
    {
        'color': 'hsl(4, 90%, 58%)',
        'label': 'Red'
    },
    {
        'color': 'hsl(340, 82%, 52%)',
        'label': 'Pink'
    },
    {
        'color': 'hsl(291, 64%, 42%)',
        'label': 'Purple'
    },
    {
        'color': 'hsl(262, 52%, 47%)',
        'label': 'Deep Purple'
    },
    {
        'color': 'hsl(231, 48%, 48%)',
        'label': 'Indigo'
    },
    {
        'color': 'hsl(207, 90%, 54%)',
        'label': 'Blue'
    },
]

CKEDITOR_UPLOAD_PATH = "uploads/"

CKEDITOR_5_CONFIGS = {
    "default": {
        "toolbar": ["bold", "italic"],
    },
    "extends": {
        "language": "en",
        "toolbar": [
            "heading", "|",
            "bold", "italic", "underline", "strikethrough", "code", "subscript", "superscript", "|",
            "blockQuote", "codeBlock", "|",
            "link", "imageUpload", "mediaEmbed", "insertTable", "htmlEmbed", "|",
            "alignment", "fontColor", "fontBackgroundColor", "highlight", "|",
            "undo", "redo", "|",
            "bulletedList", "numberedList", "todoList", "|",
            "outdent", "indent", "|",
            "removeFormat", "sourceEditing", "fullScreen", "|",
            "specialCharacters", "horizontalLine", "findAndReplace", "selectAll", "style", "|"
        ],
        "image": {
            "toolbar": [
                "imageTextAlternative", "imageStyle:full", "imageStyle:side",
                "linkImage", "resizeImage"
            ]
        },
        "table": {
            "contentToolbar": [
                "tableColumn", "tableRow", "mergeTableCells",
                "tableProperties", "tableCellProperties"
            ],
            "tableToolbar": ["toggleTableCaption"]
        },
        "mediaEmbed": {
            "previewsInData": True,
        },
        "extraPlugins": [
            # This is optional; django-ckeditor-5 handles most plugin imports internally
        ],
    }
}



# Password validation
# https://docs.djangoproject.com/en/5.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.1/topics/i18n/

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True

REST_FRAMEWORK = {
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "200/min",   # max 10 requests per minute for anonymous
        "user": "200/min",   # max 20 requests per minute per user
    },
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.DjangoModelPermissionsOrAnonReadOnly',
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'oauth2_provider.contrib.rest_framework.OAuth2Authentication',  # django-oauth-toolkit >= 1.0.0
    ),
}

AWS_ACCESS_KEY_ID = env("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = env("AWS_SECRET_ACCESS_KEY")
AWS_STORAGE_BUCKET_NAME = env("AWS_STORAGE_BUCKET_NAME")
AWS_S3_REGION_NAME = env("AWS_S3_REGION_NAME")
AWS_REGION = env("AWS_REGION")
AWS_S3_CUSTOM_DOMAIN = env("AWS_S3_CUSTOM_DOMAIN")

if DEBUG:
    # Local development
    STATIC_URL = "/static/"
    MEDIA_URL = "/media/"
else:
    # Production - use S3
    STATIC_URL = f"https://{AWS_S3_CUSTOM_DOMAIN}/static/"
    MEDIA_URL = f"https://{AWS_S3_CUSTOM_DOMAIN}/media/"

    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.s3boto3.S3Boto3Storage",
            "OPTIONS": {
                "bucket_name": AWS_STORAGE_BUCKET_NAME,
                "region_name": AWS_S3_REGION_NAME,
                "access_key": AWS_ACCESS_KEY_ID,
                "secret_key": AWS_SECRET_ACCESS_KEY,
                "location": "media",
                "custom_domain": AWS_S3_CUSTOM_DOMAIN,
            },
        },
        "staticfiles": {
            "BACKEND": "storages.backends.s3boto3.S3Boto3Storage",
            "OPTIONS": {
                "access_key": AWS_ACCESS_KEY_ID,
                "secret_key": AWS_SECRET_ACCESS_KEY,
                "bucket_name": AWS_STORAGE_BUCKET_NAME,
                "region_name": AWS_S3_REGION_NAME,
                "location": "static",
                "custom_domain": AWS_S3_CUSTOM_DOMAIN,
            },
        },
    }

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


EMAIL_BACKEND = 'django_ses.SESBackend'
AWS_SES_REGION_NAME = env("AWS_SES_REGION_NAME")
AWS_SES_REGION_ENDPOINT = env("AWS_SES_REGION_ENDPOINT")
EMAIL_HOST = env("EMAIL_HOST")  # or your SES region endpoint
EMAIL_PORT = 587
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL")
EMAIL_HOST_USER = env("EMAIL_HOST_USER")  # Your email address
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD")  #passkey

EMAIL_ACCOUNTS = {
    "no-reply": {
        "EMAIL": "no-reply@adarccomputer.com",
        "PASSWORD": "smtp-password-1"
    },
    "sales": {
        "EMAIL": "sales@adarccomputer.com",
        "PASSWORD": "xocv yzau skst jkmv"
    },
}


X_FRAME_OPTIONS = 'SAMEORIGIN'

if not DEBUG:
    MERCHANT_IDENTIFIER = env("MERCHANT_IDENTIFIER")
    PAYFORT_ACCESS_CODE = env("PAYFORT_ACCESS_CODE")
    SHA_REQUEST_PHRASE = env("SHA_REQUEST_PHRASE")
    SHA_RESPONSE_PHRASE = env("SHA_RESPONSE_PHRASE")
    PAYFORT_BASE_URL = env("PAYFORT_BASE_URL")
else:
    MERCHANT_IDENTIFIER = env("TEST_MERCHANT_IDENTIFIER")
    PAYFORT_ACCESS_CODE = env("TEST_PAYFORT_ACCESS_CODE")
    SHA_REQUEST_PHRASE = env("TEST_SHA_REQUEST_PHRASE")
    SHA_RESPONSE_PHRASE = env("TEST_SHA_RESPONSE_PHRASE")
    PAYFORT_BASE_URL = env("TEST_PAYFORT_BASE_URL")

FAILED_PAYMENT_REDIRECT_URL = "http://adarccomputer.com/failedPayment/" if DEBUG else "https://adarccomputer.com/failedPayment/"
SUCCESS_PAYMENT_REDIRECT_URL = "http://adarccomputer.com/successPayment/" if DEBUG else "https://adarccomputer.com/successPayment/"

SESSION_ENGINE = "django.contrib.sessions.backends.db"  # Store sessions in DB
SESSION_COOKIE_AGE = 86400  # 1 day
SESSION_SAVE_EVERY_REQUEST = True  # Save session on every request
SESSION_EXPIRE_AT_BROWSER_CLOSE = False  # Keep session even if browser closes

SESSION_COOKIE_SECURE = True   # ✅ Required for HTTPS
SESSION_COOKIE_SAMESITE = "None"  # ✅ Required for cross-origin cookies
CSRF_COOKIE_SECURE = True      # ✅ Required for HTTPS
CSRF_COOKIE_SAMESITE = "None"  # ✅ Same for CSRF token
SESSION_COOKIE_HTTPONLY = True

CELERY_BROKER_URL = 'redis://redis:6379/0'  # You can change it based on your broker (e.g., RabbitMQ)
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_BACKEND = 'redis://redis:6379/0'  # Or your preferred backend


sentry_sdk.init(
    dsn="https://94e9fe25a11c593f0f25a555fdd48adb@o4509111464820736.ingest.us.sentry.io/4509113725091840",
    integrations=[DjangoIntegration()],
    traces_sample_rate=1.0,
    send_default_pii=True
)

Q_CLUSTER = {
    'name': 'adarc_computers',
    'workers': 8,
    'recycle': 500,
    'timeout': 60,
    'compress': True,
    'save_limit': 250,
    'queue_limit': 500,
    'cpu_affinity': 1,
    'label': 'Django Q',
    'bulk': 5,
    'sqs': {
        'aws_region': AWS_REGION,  # optional
        'aws_access_key_id': AWS_ACCESS_KEY_ID,  # optional
        'aws_secret_access_key': AWS_SECRET_ACCESS_KEY  # optional
    }
}

CACHES = {
    'default': {
        'BACKEND': 'django_prometheus.cache.backends.filebased.FileBasedCache',
        'LOCATION': '/var/tmp/django_cache',
    }
}

OAUTH2_PROVIDER = {
    "ACCESS_TOKEN_EXPIRE_SECONDS": 1000,
    "ROTATE_REFRESH_TOKEN": True,
}

SQS_QUEUE_URL=env("SQS_QUEUE_URL")

if not DEBUG:
    LOGGING = {
        "version": 1,
        "disable_existing_loggers": False,

        "formatters": {
            "verbose": {
                "format": "[{asctime}] {levelname} {name} {message}",
                "style": "{",
            },
            "simple": {
                "format": "{levelname} {message}",
                "style": "{",
            },
        },

        "handlers": {
            "file": {
                "level": "INFO",
                "class": "logging.FileHandler",
                "filename": os.path.join(BASE_DIR, "django.log"),
                "formatter": "verbose",
            },
            "error_file": {
                "level": "ERROR",
                "class": "logging.FileHandler",
                "filename": os.path.join(BASE_DIR, "errors.log"),
                "formatter": "verbose",
            },
            "console": {
                "level": "DEBUG",
                "class": "logging.StreamHandler",
                "formatter": "simple",
            },
            "mail_admins": {
                "level": "ERROR",
                "class": "core.logging_handlers.CustomAdminEmailHandler",
            },
        },

        "loggers": {
            "django": {
                "handlers": ["console", "file"],
                "level": "INFO",
                "propagate": True,
            },
            "django.request": {
                "handlers": [
                    "file",
                    "error_file",
                    "mail_admins"
                ],
                "level": "ERROR",
                "propagate": False,
            },
            "adarccomputers": {  # custom app logger
                "handlers": [
                    "file",
                    "error_file",
                    "mail_admins"
                ],
                "level": "DEBUG",
                "propagate": False,
            },
        },
    }

GOOGLE_SERVICE_ACCOUNT_FILE = os.path.join(BASE_DIR, "merchant-center-1696065470712-ad00820d74aa.json")
GOOGLE_SCOPES = ["https://www.googleapis.com/auth/content"]
GOOGLE_MERCHANT_ID = env.int("GOOGLE_MERCHANT_ID")

FRONTEND_URL = "https://www.adarccomputer.com"

LOGIN_URL = '/cms/login/'

AXES_FAILURE_LIMIT = 6       # 5 wrong logins
AXES_COOLOFF_TIME = 1        # unblock after 1 hour

OTP_VERIFICATION_ENABLED = env.bool("OTP_VERIFICATION_ENABLED")
