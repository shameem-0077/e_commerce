from django.contrib import admin
from .models import *

@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "user_profile",
        "unique_id",
    )


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "cart",
        "product",
        "quantity",
        "sku_code",
    )
