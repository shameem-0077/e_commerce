from django.conf import settings
from django.core.cache import cache

def load_system_settings():
    from core.models import SystemSetting
    system_settings = cache.get('system_settings')

    if not system_settings:
        system_settings = SystemSetting.objects.first()
        if system_settings:
            cache.set('system_settings', system_settings, timeout=3600)
    
    if system_settings:
        # Set dynamic settings
        settings.EMAIL_HOST = system_settings.email_smtp_host
        settings.EMAIL_PORT = system_settings.email_smtp_port
        settings.EMAIL_USE_TLS = system_settings.email_smtp_use_tls
        settings.EMAIL_HOST_USER = system_settings.email_smtp_user
        settings.EMAIL_HOST_PASSWORD = system_settings.email_smtp_password

        settings.SUCCESS_PAYMENT_REDIRECT_URL = system_settings.success_payment_redirect_url
        settings.FAILED_PAYMENT_REDIRECT_URL = system_settings.failed_payment_redirect_url
    else:
        raise ValueError("System settings are not configured.")
