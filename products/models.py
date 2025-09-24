from decimal import Decimal
from django_resized import ResizedImageField

from django.core.exceptions import ValidationError
from django.utils import timezone
from django.db import models
from django.db.models import Q, Sum, Count
from django.utils.translation import gettext_lazy as _
from django.conf import settings
from mptt.models import MPTTModel, TreeForeignKey

from django_ckeditor_5.fields import CKEditor5Field
from mptt.managers import TreeManager

from core.middlewares import RequestMiddleware
from core.models import BaseModel, ActiveCategoryManager
from core.functions import base_data, generate_product_code, set_slug_data, generate_variant_code


class Product(BaseModel):
    name = models.CharField(max_length=328, null=True, blank=True)
    model_name = models.ForeignKey("products.ProductModel", on_delete=models.SET_NULL, null=True, blank=True)
    meta_title = models.CharField(max_length=328, null=True, blank=True)
    meta_description = models.TextField(null=True, blank=True)
    short_description = CKEditor5Field(null=True, blank=True, config_name='extends')
    description = CKEditor5Field(null=True, blank=True, config_name='extends')
    product_code = models.CharField(max_length=255, null=True, blank=True)
    brand = models.ForeignKey("products.ProductBrand", on_delete=models.SET_NULL, null=True, blank=True)
    categories = models.ManyToManyField("products.ProductCategory", blank=True)
    badges = models.ManyToManyField("products.ProductBadge", blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text="The price of the product (excl. tax)")
    base_stock = models.PositiveIntegerField(default=0, null=True, blank=True, help_text="The stock of the product")
    sku = models.CharField(max_length=128, unique=True, null=True, blank=True, help_text="The stock keeping unit of the product")
    return_policy = models.ForeignKey("products.ProductReturnPolicy", on_delete=models.SET_NULL, null=True, blank=True)
    is_featured = models.BooleanField(default=False)
    base_currency = models.CharField(max_length=5, default="AED", null=True, blank=True)
    variant_options = models.ManyToManyField("products.ProductVariantOption", blank=True)
    common_points = models.ManyToManyField("products.ProductCommonData", blank=True)
    meta_tags = models.TextField(null=True, blank=True)
    specification = CKEditor5Field(null=True, blank=True, config_name='extends')
    is_draft = models.BooleanField(default=True)
    country_of_manufacture = models.ForeignKey("core.Country", on_delete=models.SET_NULL, null=True, blank=True)
    tax_rule = models.ForeignKey("core.TaxRule", on_delete=models.SET_NULL, null=True, blank=True)
    features = models.ManyToManyField("products.ProductSpecificationValue", blank=True, related_name="product_features")
    
    ean_number = models.CharField(max_length=255, null=True, blank=True)
    is_new_arrival = models.BooleanField(default=False)
    is_best_seller = models.BooleanField(default=False)
    is_best_deal = models.BooleanField(default=False)
    discount = models.ForeignKey("products.Discount", on_delete=models.SET_NULL, null=True, blank=True)
    original_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    tags = models.JSONField(default=list, null=True, blank=True)

    class Meta:
        db_table = 'products_product'
        verbose_name = _('Product')
        verbose_name_plural = _('Products')
        ordering = ('-created_at',)
        
    
    def save(self, request=None, *args, **kwargs):
        # self._is_from_product_form = kwargs.pop("is_from_product_form", False)
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            if not self.product_code:
                self.product_code = generate_product_code()
            base_data(self, request, self.name if self.name else "New Product")
        except:
            set_slug_data(self, self.name)

        super(Product, self).save(*args, **kwargs)

    def get_price(self, count=None):
        if count:
            return self.price * count
        return self.price
    
    def get_stock(self):
        return self.base_stock if self.base_stock else 0
    
    def get_discount_value(self):
        if self.get_is_on_offer():
            discounted_price = self.get_discounted_price()
            return round(Decimal(discounted_price) - Decimal(self.price), 2)
        return 0

    def get_discount_price(self, actual_price=None, count=None):
        discounted_price = self.get_discounted_price()
        if count:
            return discounted_price * count
        return discounted_price

    def get_current_price(self, actual_price=None, count=None):
        final_price = self.get_discounted_price_with_tax()
        if count:
            return final_price * count
        return final_price

    def get_is_on_offer(self):
        now = timezone.now()
        discount = getattr(self, "discount", None)

        if discount and discount.is_active:
            if discount.start_date and discount.end_date:
                return discount.start_date <= now <= discount.end_date
            elif discount.start_date:
                return discount.start_date <= now
            elif discount.end_date:
                return now <= discount.end_date
            else:
                # if both are None, just consider it active
                return True
        elif self.original_price:
            return True
        else:
            return False
    
    def get_sku(self):
        return self.sku
    
    def get_tax_rate(self):
        return self.tax_rule.tax_percentage if self.tax_rule else Decimal('0')

    def get_tax_amount(self):
        if self.price is None or self.get_tax_rate() == Decimal('0'):
            return Decimal('0')
        return (self.price * self.get_tax_rate()) / Decimal('100')

    def get_price_with_tax(self):
        price = self.price or Decimal('0.00')
        return price + self.get_tax_amount()

    def get_discounted_price(self):
        """Get the base price after applying any active discounts"""
        now = timezone.now()
        discount = getattr(self, "discount", None)

        if discount and discount.is_active:
            # Check validity based on available dates
            valid = False
            if discount.start_date and discount.end_date:
                valid = discount.start_date <= now <= discount.end_date
            elif discount.start_date:
                valid = discount.start_date <= now
            elif discount.end_date:
                valid = now <= discount.end_date
            else:
                valid = True  # no dates → always valid

            if valid:
                if discount.discount_percentage:
                    return Decimal(self.price) * Decimal(1 - discount.discount_percentage / 100)
                elif discount.discount_amount:
                    return max(0, Decimal(self.price) - Decimal(discount.discount_amount))
            else:
                return self.price
        elif self.original_price:
            return self.price
        else:
            return self.price

    def get_discounted_price_with_tax(self):
        """Get the final price including both discount and tax"""
        discounted_price = self.get_discounted_price()
        if discounted_price is None:
            return Decimal('0')
        tax_rate = self.get_tax_rate()
        if tax_rate == Decimal('0'):
            return discounted_price
        tax_amount = (discounted_price * tax_rate) / Decimal('100')
        return discounted_price + tax_amount
    
    def get_primary_image(self):
        return self.product_attachments.filter(is_primary=True).first()
    
    def get_absolute_url(self):
        return f"product/{self.slug}"

    @property
    def in_stock(self):
        return self.base_stock > 0

    def __str__(self) -> str:
        return self.name


class ProductModel(BaseModel):
    name = models.CharField(max_length=255, unique=True)  # e.g., "iPhone 14", "Galaxy S23"

    class Meta:
        db_table = 'products_product_model'
        verbose_name = _('Product model')
        verbose_name_plural = _('Product models')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request, self.name)
        except:
            pass

        super(ProductModel, self).save(*args, **kwargs)
    
    def __str__(self) -> str:
        return self.name

class ProductAttachment(BaseModel):
    ATTACHMENT_TYPE_CHOICES = (
        ('image', "Image"),
        ('video', 'Video'),
        ("document", "Document")
    )
    product = models.ForeignKey("products.Product", on_delete=models.CASCADE, related_name="product_attachments", db_index=True)
    variant = models.ForeignKey("products.ProductVariantOption", on_delete=models.CASCADE, null=True, blank=True)
    # attachment = ResizedImageField(force_format="WEBP", quality=100, upload_to="products/product-attachments/")
    attachment = models.FileField(upload_to="products/product-attachments/", max_length=323)
    attachment_type = models.CharField(max_length=255, choices=ATTACHMENT_TYPE_CHOICES, db_index=True)
    is_primary = models.BooleanField(default=False, db_index=True)
    order_id = models.IntegerField(default=0)

    class Meta:
        db_table = 'products_product_attachment'
        verbose_name = _('Product attachment')
        verbose_name_plural = _('Product attachments')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request)
        except:
            pass

        super(ProductAttachment, self).save(*args, **kwargs)
    
    def __str__(self) -> str:
        return self.product.name


class ProductVariantType(BaseModel):
    name = models.CharField(max_length=128)

    class Meta:
        db_table = 'products_product_variant_type'
        verbose_name = _('Product variant type')
        verbose_name_plural = _('Product variant types')

    def save(self, request=None, *args, **kwargs):
        try:

            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request

            base_data(self=self, request=request, slug_string=self.name)
        except:
            pass

        super(ProductVariantType, self).save(*args, **kwargs)
    
    def __str__(self) -> str:
        return f"{self.name}"


class ProductVariantOption(BaseModel):
    variant_type = models.ForeignKey("products.ProductVariantType", on_delete=models.CASCADE)
    value = models.CharField(max_length=50)  # e.g., "Large", "Red", "Cotton"
    code = models.SlugField(max_length=255, unique=True, blank=True)
    class Meta:
        db_table = 'products_product_variant_option'
        verbose_name = _('Product variant option')
        verbose_name_plural = _('Product variant options')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            if not self.code:
                self.code = generate_variant_code(variant_type=self.variant_type, name=self.value)
            base_data(self, request, self.value)
        except:
            pass

        super(ProductVariantOption, self).save(*args, **kwargs)

    
    def __str__(self):
        return f"{self.variant_type.name}: {self.value}"


class ProductBrand(BaseModel):
    name = models.CharField(max_length=255)
    icon = models.FileField(upload_to="products/brands/")
    is_featured = models.BooleanField(default=False)

    class Meta:
        db_table = 'products_product_brand'
        verbose_name = _('Product brand')
        verbose_name_plural = _('Product brands')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request, self.name)
        except:
            set_slug_data(self, self.name)

        super(ProductBrand, self).save(*args, **kwargs)
    
    def __str__(self) -> str:
        return f"{self.name}"


class ProductReturnPolicy(BaseModel):
    name = models.CharField(max_length=255)
    accept_returns = models.BooleanField(default=False)
    return_window_days = models.IntegerField(default=0, null=True, blank=True)
    return_percentage = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    accept_replacement = models.BooleanField(default=False)
    replacement_window_days = models.IntegerField(default=0, null=True, blank=True)
    return_conditions = models.TextField(null=True, blank=True)
    replacement_conditions = models.TextField(null=True, blank=True)
    conditions = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'products_return_policy'
        verbose_name = _('Product return policy')
        verbose_name_plural = _('Product return policies')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request, self.name)
        except:
            pass

        super(ProductReturnPolicy, self).save(*args, **kwargs)
    
    def __str__(self) -> str:
        return f"{self.name}"


class Discount(BaseModel):
    name = models.CharField(max_length=255)
    discount_percentage = models.IntegerField(null=True, blank=True)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    start_date = models.DateTimeField(null=True, blank=True)
    end_date = models.DateTimeField(null=True, blank=True)


    class Meta:
        db_table = 'products_discount'
        verbose_name = _('Product discount')
        verbose_name_plural = _('Product discounts')
    
    def clean(self):
        if self.discount_percentage and self.discount_amount:
            raise ValidationError(_('Only one of discount_percentage or discount_amount can have a value, not both.'))

        if not self.discount_percentage and not self.discount_amount:
            raise ValidationError(_('One of discount_percentage or discount_amount must have a value.'))

    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request, self.name)
        except:
            pass

        super(Discount, self).save(*args, **kwargs)
    
    def __str__(self) -> str:
        return f"{self.name}"


class ProductView(BaseModel):
    user_profile = models.ForeignKey("users.Profile", on_delete=models.CASCADE, null=True, blank=True)
    product = models.ForeignKey("products.Product", on_delete=models.CASCADE)
    user_agent = models.JSONField(null=True, blank=True)
    session_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    count = models.IntegerField(default=1)

    class Meta:
        db_table = 'products_product_view'
        verbose_name = _('Product view')
        verbose_name_plural = _('Product views')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request)
        except:
            pass

        super(ProductView, self).save(*args, **kwargs)
    
    def __str__(self) -> str:
        return f"{self.product.name}"


class ProductSpecificationValue(BaseModel):
    title = models.CharField(max_length=255)
    value = models.CharField(max_length=255)

    class Meta:
        db_table = 'products_product_specification_value'
        verbose_name = _('Product specification value')
        verbose_name_plural = _('Product specification values')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request, f"{self.title}-{self.value}")
        except:
            set_slug_data(self, f"{self.title}-{self.value}")

        super(ProductSpecificationValue, self).save(*args, **kwargs)
    
    def __str__(self) -> str:
        return f"{self.title}-{self.value}"


class ProductCommonData(BaseModel):
    title = models.CharField(max_length=255)
    icon = models.FileField(upload_to="products/common-data/icons/", null=True, blank=True)

    class Meta:
        db_table = 'products_product_common_data'
        verbose_name = _('Product common data')
        verbose_name_plural = _('Product common datas')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request)
        except:
            pass

        super(ProductCommonData, self).save(*args, **kwargs)
    
    def __str__(self) -> str:
        return f"{self.title}"


class ProductBadge(BaseModel):
    name = models.CharField(max_length=255)
    icon = models.FileField(upload_to="products/badges/icons/", null=True, blank=True)
    
    class Meta:
        db_table = "products_product_badge"
        verbose_name = _('Product badge')
        verbose_name_plural = _('Product badges')
    
    def __str__(self) -> str:
        return f"{self.name}"
    

class ProductCategory(BaseModel, MPTTModel):
    parent = TreeForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='children')
    name = models.CharField(max_length=255)
    icon = models.FileField(upload_to="products/categories/", null=True, blank=True)
    small_icon = models.FileField(upload_to="products/categories/", null=True, blank=True)
    is_featured = models.BooleanField(default=False)
    enable_shop_by_category = models.BooleanField(default=False)
    enable_in_highlight = models.BooleanField(default=False)
    enable_in_side_menu = models.BooleanField(default=False)
    enable_in_top_menu = models.BooleanField(default=False)

    meta_title = models.TextField(null=True, blank=True)
    meta_description = models.TextField(null=True, blank=True)
    meta_keywords = models.TextField(null=True, blank=True)

    # Managers
    objects = TreeManager()            # full tree-aware manager
    active_objects = ActiveCategoryManager()  # filtered but still tree-aware

    class MPTTMeta:
        order_insertion_by = ['name']
    class Meta:
        db_table = 'products_product_category'
        verbose_name = _('Product category')
        verbose_name_plural = _('Product categories')

    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request, self.name)
        except:
            set_slug_data(self, self.name)

        super().save(*args, **kwargs)
    
    def get_absolute_url(self):
        ancestors = self.get_ancestors(include_self=True)
        return "/".join([a.slug for a in ancestors])

    def __str__(self):
        # Recursively build the hierarchy name
        names = [self.name]
        parent = self.parent
        while parent:
            names.append(parent.name)
            parent = parent.parent
        return " > ".join(reversed(names))


class ProductCategoryView(BaseModel):
    user_profile = models.ForeignKey("users.Profile", on_delete=models.CASCADE, null=True, blank=True)
    product_category = models.ForeignKey("products.ProductCategory", on_delete=models.CASCADE)
    user_agent = models.JSONField(null=True, blank=True)
    session_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    count = models.IntegerField(default=1)

    class Meta:
        db_table = 'products_product_category_view'
        verbose_name = _('Product category view')
        verbose_name_plural = _('Product category views')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request)
        except:
            pass

        super(ProductCategoryView, self).save(*args, **kwargs)
    
    def __str__(self) -> str:
        return f"{self.product_category.name}"  

