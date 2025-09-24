from django.contrib import admin
from .models import ProductReview
# Register your models here.

@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "product",
        "profile",
        "rating",
        "is_approved",
        "is_active",
    )