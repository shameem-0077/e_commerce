import uuid
import random
import json

from django.db import models
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from datetime import timedelta
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from mptt.managers import TreeManager

from core.middlewares import RequestMiddleware
from core.functions import base_data, set_slug_data

from core.functions import FilterEngine


User = get_user_model()

class ActiveManager(models.Manager):
   
    def get_queryset(self):
        return super().get_queryset().filter(is_active=True)
    

class DeletedManager(models.Manager):
    
    def get_queryset(self):
        return super().get_queryset().filter(is_active=False)
    

class BaseModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    entity_id = models.IntegerField(null=True, blank=True, editable=False)
    slug = models.SlugField(max_length=255, unique=True, blank=True, null=True)
    creator = models.ForeignKey(
        User, related_name="%(class)s_created", on_delete=models.SET_NULL, null=True, blank=True
    )  
    updator = models.ForeignKey(
        User, related_name="%(class)s_updated", on_delete=models.SET_NULL, null=True, blank=True
    )  
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    # Custom managers
    objects = models.Manager()
    active_objects = ActiveManager() 
    deleted_objects = DeletedManager()

    class Meta:
        abstract = True
        ordering = ['-created_at']

    def soft_delete(self):
        self.is_active = False
        self.save()

    def restore(self):
        self.is_active = True
        self.save()


class Country(BaseModel):
    name = models.CharField(max_length=255)
    web_code = models.CharField(max_length=255)
    currency = models.CharField(max_length=5, null=True, blank=True)
    flag = models.FileField(upload_to="core/countries/flags/", blank=True, null=True)  # Emoji flag (2 characters)
    phone_code = models.CharField(max_length=128, null=True, blank=True)
    phone_number_length = models.PositiveBigIntegerField(null=True, blank=True)
    iso_code = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = 'core_country'
        verbose_name = _('Country')
        verbose_name_plural = _('Countries')
        ordering = ('name',)
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request

            base_data(self, request, self.name)
        except:
            pass

        super(Country, self).save(*args, **kwargs)

    def __str__(self):
        return self.name


class Region(BaseModel):
    country = models.ForeignKey("core.Country", on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    delivery_time = models.CharField(max_length=255, null=True, blank=True)
    is_default = models.BooleanField(default=False)
    
    class Meta:
        db_table = 'core_region'
        verbose_name = _('Region')
        verbose_name_plural = _('Regions')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request, self.name)
        except:
            set_slug_data(self, self.name)

        super(Region, self).save(*args, **kwargs)
    
    def __str__(self):
        return self.name
    

class SubRegion(BaseModel):
    region = models.ForeignKey("core.Region", on_delete=models.CASCADE)
    name = models.CharField(max_length=255)

    class Meta:
        db_table = 'core_sub_region'
        verbose_name = _('Sub region')
        verbose_name_plural = _('Sub regions/states')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request, self.name)
        except:
            pass

        super(SubRegion, self).save(*args, **kwargs)
    
    def __str__(self):
        return self.name


class OTPRecord(BaseModel):
    country = models.ForeignKey(Country, on_delete=models.CASCADE, null=True, blank=True)
    otp_code = models.CharField(max_length=6)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)
    phone_number = models.CharField(max_length=30, null=True, blank=True)
    email = models.EmailField(null=True, blank=True)

    class Meta:
        db_table = 'core_otp_record'
        verbose_name = _('Otp record')
        verbose_name_plural = _('Otp records')
        ordering = ("-created_at",)
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            if not self.expires_at:
                self.expires_at = timezone.now() + timedelta(minutes=5)  # OTP valid for 5 minutes by default
            base_data(self, request)
        except:
            pass

        super(OTPRecord, self).save(*args, **kwargs)
    
    def mark_as_used(self):
            # Mark OTP as used
            self.is_used = True
            self.save()

    @classmethod
    def generate_otp(cls, email=None, phone_number=None, country=None):
        if email:
            cls.objects.filter(email=email, is_used=False).update(is_used=True)
        elif phone_number:
            cls.objects.filter(phone_number=phone_number, is_used=False).update(is_used=True)

        otp_code = str(random.randint(100000, 999999))
        
        otp_record = cls.objects.create(
            country=country,
            otp_code=otp_code,
            phone_number=phone_number,
            email=email
        )
        
        return otp_record

    def __str__(self):
        return self.otp_code


class Banner(BaseModel):
    BANNER_TYPE_CHOICES = [
        ('slider', 'Slider'),
        ('single', 'Single'),
        ('grid', 'Grid'),
    ]

    POSITION_CHOICES = [
        ('top', 'Top'),
        ('middle', 'Middle'),
        ('bottom', 'Bottom'),
    ]

    title = models.CharField(max_length=532, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    banner_image = models.FileField(upload_to="banners/")
    start_date = models.DateTimeField(blank=True, null=True)
    end_date = models.DateTimeField(null=True, blank=True)

    banner_type = models.CharField(max_length=10, choices=BANNER_TYPE_CHOICES, null=True, blank=True)
    position = models.CharField(max_length=10, choices=POSITION_CHOICES, null=True, blank=True)
    priority = models.PositiveIntegerField(default=0)

    redirect_url = models.TextField(null=True, blank=True)
    is_for_mobile = models.BooleanField(default=False)

    class Meta:
        ordering = ['position', 'priority']
        db_table = 'core_banner'
        verbose_name = _('Banner')
        verbose_name_plural = _('Banners')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request, self.title)
        except:
            pass

        super(Banner, self).save(*args, **kwargs)
    

class ReturnReason(BaseModel):
    description = models.CharField(max_length=328)

    class Meta:
        db_table = 'core_return_reason'
        verbose_name = _('Return reason')
        verbose_name_plural = _('Return reasons')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request, self.name)
        except:
            pass

        super(ReturnReason, self).save(*args, **kwargs)


class SystemSetting(BaseModel):
    system_name = models.CharField(max_length=328, null=True, blank=True)
    site_email = models.EmailField(null=True, blank=True)
    site_phone = models.CharField(max_length=328, null=True, blank=True)
    site_address = models.TextField(null=True, blank=True)
    site_logo = models.FileField(upload_to="core/system_settings/logo/", null=True, blank=True)
    site_favicon = models.FileField(upload_to="core/system_settings/favicon/", null=True, blank=True)

    facebook_url = models.URLField(null=True, blank=True)
    twitter_url = models.URLField(null=True, blank=True)
    instagram_url = models.URLField(null=True, blank=True)
    linkedin_url = models.URLField(null=True, blank=True)
    youtube_url = models.URLField(null=True, blank=True)

    email_smtp_host = models.CharField(max_length=328, null=True, blank=True)
    email_smtp_port = models.IntegerField(null=True, blank=True)
    email_smtp_user = models.CharField(max_length=328, null=True, blank=True)
    email_smtp_password = models.CharField(max_length=328, null=True, blank=True)
    email_smtp_use_tls = models.BooleanField(default=True)

    low_stock_alert = models.BooleanField(default=True)
    low_stock_threshold = models.IntegerField(null=True, blank=True)

    success_payment_redirect_url = models.URLField(null=True, blank=True)
    failed_payment_redirect_url = models.URLField(null=True, blank=True)
    cash_on_delivery_limit_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    class Meta:
        db_table = 'core_system_setting'
        verbose_name = _('System setting')
        verbose_name_plural = _('System settings')

    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request, self.system_name)
        except:
            pass

        if SystemSetting.objects.exclude(pk=self.pk).exists():
            raise ValueError("Only one instance of this model can exist.")

        super(SystemSetting, self).save(*args, **kwargs)

    def __str__(self):
        return self.system_name


class TaxRule(BaseModel):
    country = models.ForeignKey("core.Country", on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    tax_percentage = models.DecimalField(max_digits=5, decimal_places=2)  # e.g., 18.00 means 18%

    class Meta:
        db_table = 'core_tax_rule'
        verbose_name = _('Tax rule')
        verbose_name_plural = _('Tax rules')

    def __str__(self):
        return f"{self.country} - {self.name} - {self.tax_percentage}%"


class HomepageSection(BaseModel):
    SERIALIZER_MAP = [
        ('api.v1.core.serializers.ListBannersSerializer', 'ListBannersSerializer'),
        ('api.v1.products.serializers.ListProductsSerializer', 'ListProductsSerializer'),
        ('api.v1.products.serializers.ListBrandsSerializer', 'ListBrandsSerializer'),
        ('api.v1.products.serializers.ListCategoriesSerializer', 'ListCategoriesSerializer'),
    ]

    title = models.CharField(max_length=255)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    serializer_class = models.CharField(max_length=255, choices=SERIALIZER_MAP)
    filter_config = models.ForeignKey("core.FilterGroup", on_delete=models.SET_NULL, null=True, blank=True)
    limit = models.PositiveIntegerField(default=10)
    ordering = models.PositiveIntegerField(default=0)
    order_by = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        ordering = ['ordering']
        db_table = 'core_homepage_section'
        verbose_name = _('Homepage section')
        verbose_name_plural = _('Homepage sections')
    

    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request, self.title)
        except:
            set_slug_data(self, self.title)

        super(HomepageSection, self).save(*args, **kwargs)

    def __str__(self):
        return self.title


class FilterGroup(BaseModel):
    """Main filter group that applies to a specific model"""
    
    OPERATOR_CHOICES = [
        ('AND', 'All conditions must match (AND)'),
        ('OR', 'Any condition can match (OR)'),
    ]
    
    name = models.CharField(max_length=200, help_text="Descriptive name for this filter")
    description = models.TextField(blank=True, help_text="Optional description")
    
    # Which model this filter applies to
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    
    # How to combine conditions (AND/OR)
    operator = models.CharField(max_length=3, choices=OPERATOR_CHOICES, default='AND')
    
    class Meta:
        verbose_name = "Filter Group"
        verbose_name_plural = "Filter Groups"
        ordering = ['-created_at']
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request, self.name)
        except:
            set_slug_data(self, self.name)

        super(FilterGroup, self).save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.name} ({self.content_type.model})"
    
    def get_model_class(self):
        """Get the actual model class this filter applies to"""
        return self.content_type.model_class()
    
    def apply_filter(self, queryset=None):
        """Apply this filter group to a queryset"""
        engine = FilterEngine(self)
        
        if queryset is None:
            model_class = self.get_model_class()
            queryset = model_class.objects.all()
            
        return engine.apply_to_queryset(queryset)


class FilterCondition(BaseModel):
    """Individual filter condition within a group"""
    
    FIELD_TYPES = [
        ('char', 'Text'),
        ('int', 'Number'),
        ('float', 'Decimal'),
        ('bool', 'Yes/No'),
        ('date', 'Date'),
        ('datetime', 'Date & Time'),
        ('choice', 'Choice Field'),
        ('fk', 'Related Object'),
        ('m2m', 'Multiple Related Objects'),
    ]
    
    OPERATORS = [
        # Text operators
        ('exact', 'Equals'),
        ('iexact', 'Equals (ignore case)'),
        ('contains', 'Contains'),
        ('icontains', 'Contains (ignore case)'),
        ('startswith', 'Starts with'),
        ('endswith', 'Ends with'),
        
        # Number/Date operators  
        ('gt', 'Greater than'),
        ('gte', 'Greater than or equal'),
        ('lt', 'Less than'),
        ('lte', 'Less than or equal'),
        ('range', 'Between'),
        
        # Boolean/Null operators
        ('isnull', 'Is empty'),
        ('in', 'In list'),
        
        # Related field operators
        ('related_exact', 'Related field equals'),
        ('related_in', 'Related field in list'),
    ]
    
    filter_group = models.ForeignKey(FilterGroup, on_delete=models.CASCADE, related_name='conditions')
    
    # Field information
    field_name = models.CharField(max_length=100, help_text="Model field name (supports __ for relations)")
    field_type = models.CharField(max_length=20, choices=FIELD_TYPES)
    field_verbose_name = models.CharField(max_length=200, help_text="Human readable field name")
    
    # Condition
    operator = models.CharField(max_length=20, choices=OPERATORS)
    value = models.TextField(help_text="Filter value (JSON for complex values)")
    
    # Meta
    order = models.PositiveIntegerField(default=0, help_text="Order of conditions")
    
    class Meta:
        verbose_name = "Filter Condition"
        verbose_name_plural = "Filter Conditions"
        ordering = ['order', 'id']
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request, self.field_name)
        except:
            set_slug_data(self, self.field_name)

        super(FilterCondition, self).save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.field_verbose_name} {self.get_operator_display()} {self.get_value_display()}"
    
    def get_value_display(self):
        """Get human readable value"""
        try:
            if self.field_type in ['choice', 'fk', 'm2m', 'in']:
                parsed = json.loads(self.value)
                if isinstance(parsed, list):
                    return ", ".join(str(v) for v in parsed)
                return str(parsed)
            return self.value
        except (json.JSONDecodeError, TypeError):
            return self.value
    
    def get_parsed_value(self):
        """Get parsed value for querying"""
        try:
            return json.loads(self.value)
        except (json.JSONDecodeError, TypeError):
            return self.value
    
    def clean(self):
        """Validate the condition"""
        super().clean()
        
        # Validate field exists on model
        model_class = self.filter_group.get_model_class()
        if not self._field_exists_on_model(model_class, self.field_name):
            raise ValidationError(f"Field '{self.field_name}' does not exist on {model_class.__name__}")
    
    def _field_exists_on_model(self, model_class, field_path):
        """Check if field path exists on model (handles relations)"""
        try:
            parts = field_path.split('__')
            current_model = model_class
            
            for part in parts:
                field = current_model._meta.get_field(part)
                if hasattr(field, 'related_model') and field.related_model:
                    current_model = field.related_model
            
            return True
        except:
            return False


class ActiveCategoryManager(TreeManager):
    def get_queryset(self):
        return super().get_queryset().filter(is_active=True)