from django.contrib import admin
from django.urls import path
from django.http import JsonResponse
from django.contrib.contenttypes.models import ContentType

from .models import *
from .functions import ModelIntrospector

# admin.site.register(Country)
# admin.site.register(Region)
# admin.site.register(OTPRecord)


@admin.register(OTPRecord)
class OTPRecordAdmin(admin.ModelAdmin):
    list_display = ('otp_code', 'email', 'is_used', 'created_at',)

@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = ("pk", "title", "banner_image", "start_date", "end_date", "is_active", )


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_display = ("pk", "name", "web_code", "currency", 'flag',)


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    list_display = ("pk", "country", "name",)


@admin.register(SubRegion)
class SubRegionAdmin(admin.ModelAdmin):
    list_display = ("pk", "region", "name",)


@admin.register(SystemSetting)
class SystemSettingAdmin(admin.ModelAdmin):
    list_display = ("pk", "system_name", "site_email", "site_phone", "site_address", "site_logo", "site_favicon",)

    fieldsets = (
        ('General Settings', {
            'fields': ('system_name', 'site_email', 'site_phone', 'site_address', 'site_logo', 'site_favicon')
        }),
        ('Social Media', {
            'fields': ('facebook_url', 'twitter_url', 'instagram_url', 'linkedin_url', 'youtube_url')
        }),
        ('Email Settings', {
            'fields': ('email_smtp_host', 'email_smtp_port', 'email_smtp_user', 'email_smtp_password', 'email_smtp_use_tls')
        }),
        ('Stock Settings', {
            'fields': ('low_stock_alert', 'low_stock_threshold')
        }),
        ('Payment Settings', {
            'fields': ('cash_on_delivery_limit_amount', 'success_payment_redirect_url', 'failed_payment_redirect_url')
        }),
    )


@admin.register(TaxRule)
class TaxRuleAdmin(admin.ModelAdmin):
    list_display = ("pk", "country", "name", "tax_percentage")


@admin.register(HomepageSection)
class HomepageSectionAdmin(admin.ModelAdmin):
    list_display = ("pk", "title", "content_type", "serializer_class", "limit", "ordering", "order_by", "is_active")
    

class FilterConditionInline(admin.StackedInline):
    model = FilterCondition
    extra = 1
    fields = ['field_name', 'field_verbose_name', 'field_type', 'operator', 'value', 'order', 'is_active']
    ordering = ['order']


@admin.register(FilterGroup)
class FilterGroupAdmin(admin.ModelAdmin):
    list_display = ['name', 'content_type', 'operator', 'condition_count', 'is_active', 'created_at']
    list_filter = ['content_type', 'operator', 'is_active', 'created_at']
    search_fields = ['name', 'description']
    inlines = [FilterConditionInline]
    
    def condition_count(self, obj):
        return obj.conditions.count()
    condition_count.short_description = 'Conditions'
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('get-model-fields/', self.get_model_fields_view, name='get_model_fields'),
        ]
        return custom_urls + urls
    
    def get_model_fields_view(self, request):
        """AJAX endpoint to get fields for a selected model"""
        content_type_id = request.GET.get('content_type_id')
        
        if not content_type_id:
            return JsonResponse({'error': 'No content type provided'}, status=400)
        
        try:
            content_type = ContentType.objects.get(id=content_type_id)
            model_class = content_type.model_class()
            
            fields = ModelIntrospector.get_model_fields(model_class)
            
            return JsonResponse({
                'fields': fields,
                'model_name': model_class.__name__
            })
            
        except ContentType.DoesNotExist:
            return JsonResponse({'error': 'Content type not found'}, status=404)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)


@admin.register(FilterCondition)
class FilterConditionAdmin(admin.ModelAdmin):
    list_display = ['__str__', 'filter_group', 'field_name', 'operator', 'is_active']
    list_filter = ['filter_group', 'field_type', 'operator', 'is_active']
    search_fields = ['field_name', 'field_verbose_name', 'value']
