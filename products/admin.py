from django_summernote.admin import SummernoteModelAdmin

from django.contrib import admin
from mptt.admin import MPTTModelAdmin, DraggableMPTTAdmin
from .admin_filters import DiscountFilter
from .models import *


class ProductAttachmentInline(admin.TabularInline):  # Use StackedInline for a vertical layout
    model = ProductAttachment
    exclude = ['slug', 'creator', 'updator']
    extra = 1  # Number of empty forms to display
 
@admin.register(Product)
class ProductAdmin(SummernoteModelAdmin):
    list_display = (
        "pk",
        "entity_id",
        "slug",
        "name",
        "product_code",
        "brand",
        "price",
        "is_active",
    )
    list_filter = ('is_active', DiscountFilter)
    search_fields = ("entity_id", "pk", "name", "slug", "product_code", "brand__name", "ean_number", 'categories__slug', )
    inlines = [ProductAttachmentInline]
    filter_horizontal = ("variant_options", "common_points",)
    readonly_fields = ("created_at", "updated_at",)


@admin.register(ProductAttachment)
class ProductAttachmentAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "product",
        "variant",
        "attachment_type",
        "is_active",
    )
    list_filter = ("is_primary", )


@admin.register(ProductVariantType)
class ProductVariantTypeAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "slug",
        "name",
    )


@admin.register(ProductVariantOption)
class ProductVariantOptionAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "slug",
        "variant_type",
        "value",
    )


@admin.register(ProductBrand)
class ProductBrandAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "entity_id",
        "slug",
        "name",
        "is_active",
    )


@admin.register(ProductReturnPolicy)
class ProductReturnPolicyAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "slug",
        "name",
        "return_window_days",
        "replacement_window_days",
        "return_window_days",
        "replacement_window_days",
        "is_active",
    )

@admin.register(Discount)
class DiscountAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "slug",
        "name",
        "discount_percentage",
        "discount_amount",
        "start_date",
        "end_date",
        "is_active",
    )


@admin.register(ProductView)
class ProductViewAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "user_profile",
        "session_id",
        "product",
        "is_active",
    )


@admin.register(ProductSpecificationValue)
class ProductSpecificationValueAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "title",
        "value",
    )


@admin.register(ProductCommonData)
class ProductCommonDataAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "title",
        "icon",
    )


@admin.register(ProductModel)
class ProductModelAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "slug",
        "name",
    )


@admin.register(ProductCategory)
class ProductCategoryAdmin(MPTTModelAdmin):
    list_display = (
        "pk",
        "entity_id",
        "level",
        "tree_id",
        "lft",
        "rght",
        "slug",
        "name",
        "parent",
        "is_active",
    )

    list_filter = ('level',)
    search_fields = ("name", "entity_id",)
    autocomplete_fields = ("parent",)


@admin.register(ProductCategoryView)
class ProductCategoryViewAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "product_category",
        "user_profile",
    )


