# your_app/backends.py
from django.contrib.auth.backends import ModelBackend

class ActiveUserModelBackend(ModelBackend):
    def user_can_authenticate(self, user):
        """Deny login if user is inactive"""
        return user.is_active
