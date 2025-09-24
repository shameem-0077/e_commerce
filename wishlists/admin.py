from django.contrib import admin
from .models import *

@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "user_profile",
    )


@admin.register(WishlistItem)
class WishlistItemAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "wishlist",
        "product",
        "sku_code",
    )
