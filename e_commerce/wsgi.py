import os
# from core.settings_loader import load_system_settings

from django.core.wsgi import get_wsgi_application


# load_system_settings()
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'e_commerce.settings')

application = get_wsgi_application()
