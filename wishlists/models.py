from django.db import models

from django.utils.translation import gettext_lazy as _
from core.middlewares import RequestMiddleware
from core.functions import base_data
from core.models import BaseModel


class Wishlist(BaseModel):
    user_profile = models.OneToOneField("users.Profile", on_delete=models.CASCADE)

    class Meta:
        db_table = 'wishlists_wishlist'
        verbose_name = _('Wishlist')
        verbose_name_plural = _('Wishlists')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request)
        except:
            pass

        super(Wishlist, self).save(*args, **kwargs)
    
    def __str__(self) -> str:
        username = self.user_profile.user.first_name
        return f"wishlist-{username}"


class WishlistItem(BaseModel):
    wishlist = models.ForeignKey(Wishlist, on_delete=models.CASCADE)
    product = models.ForeignKey("products.Product", on_delete=models.CASCADE)
    sku_code = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = 'wishlists_wishlistitem'
        verbose_name = _('Wishlist item')
        verbose_name_plural = _('Wishlist items')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request)
        except:
            pass

        super(WishlistItem, self).save(*args, **kwargs)
    
    def __str__(self) -> str:
        return f"{str(self.pk)}"
