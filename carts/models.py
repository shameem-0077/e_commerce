from django.db import models

from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError
from core.middlewares import RequestMiddleware
from core.functions import base_data
from core.models import BaseModel


class Cart(BaseModel):
    user_profile = models.ForeignKey("users.Profile", on_delete=models.CASCADE, null=True, blank=True)
    unique_id = models.CharField(max_length=255, unique=True, null=True, blank=True)

    class Meta:
        db_table = 'carts_cart'
        verbose_name = _('Cart')
        verbose_name_plural = _('Carts')
    
    def clean(self):
        if not self.user_profile and not self.unique_id:
            raise ValidationError('user_profile or unique_id is required')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request)
        except:
            pass

        super(Cart, self).save(*args, **kwargs)
    
    def __str__(self) -> str:
        username = self.user_profile.user.first_name if self.user_profile else f"Anonymous {self.unique_id}"
        return f"{str(self.pk)}-{username}"


class CartItem(BaseModel):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE)
    product = models.ForeignKey("products.Product", on_delete=models.CASCADE)
    quantity = models.IntegerField(default=0)
    sku_code = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = 'carts_cartitem'
        verbose_name = _('Cart item')
        verbose_name_plural = _('Cart items')
    

    def total_amount(self):
        """Release reserved stock back to the product if order is canceled/expired."""
        return self.product.get_current_price() * self.quantity
    
    def total_tax(self):
        """Release reserved stock back to the product if order is canceled/expired."""
        return self.product.get_tax_amount() * self.quantity
    
    def total_discount(self):
        """Release reserved stock back to the product if order is canceled/expired."""
        return self.product.get_discount_value() * self.quantity
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request)
        except:
            pass

        super(CartItem, self).save(*args, **kwargs)
    
    def __str__(self) -> str:
        return f"{str(self.pk)}"
