from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

from users.functions import revoke_oauth2_tokens
from .models import Profile
from carts.models import Cart


# @receiver(post_save, sender=Profile)
# def create_user_cart_and_wishlist(sender, instance, created, **kwargs):
#     if created:
#         cart, created = Cart.objects.get_or_create(user_profile=instance)

@receiver(post_save, sender=User)
def handle_password_change(sender, instance, **kwargs):
    if kwargs.get('update_fields') and 'password' in kwargs.get('update_fields') or instance.is_active == False:
        revoke_oauth2_tokens(instance)
