import importlib
from datetime import datetime, date
import json
from google.oauth2 import service_account
from googleapiclient.discovery import build

from django.utils.text import slugify
from django.utils import timezone
from django.db.models import Q
from django.core.exceptions import FieldError
from django.conf import settings


def base_data(self, request, slug_string=None):
    if self._state.adding:
        if request.user.is_authenticated:
            self.creator = request.user
        # Set entity_id for new instances
        last_instance = self.__class__.objects.order_by('-entity_id').first()
        self.entity_id = (last_instance.entity_id + 1) if last_instance else 1
    else:
        if request.user.is_authenticated:
            self.updater = request.user
        self.updated_at = timezone.now()

    # set slug if there is slug string
    if slug_string and not self.slug:
        if not self.slug:
            slug = slugify(slug_string)
            counter = 1
            temp_slug = slug
            while self.__class__.objects.filter(slug=temp_slug).exclude(pk=self.pk).exists():
                temp_slug = f'{slug}-{counter}'
                counter += 1
            self.slug = temp_slug


def set_slug_data(self, slug_string):
    # set slug if there is slug string
    if self._state.adding:
        # Set entity_id for new instances
        if not self.entity_id:
            last_instance = self.__class__.objects.order_by('-entity_id').first()
            self.entity_id = (last_instance.entity_id + 1) if last_instance else 1
    if slug_string and not self.slug:
        if not self.slug:
            slug = slugify(slug_string)
            counter = 1
            temp_slug = slug
            while self.__class__.objects.filter(slug=temp_slug).exclude(pk=self.pk).exists():
                temp_slug = f'{slug}-{counter}'
                counter += 1
            self.slug = temp_slug


def generate_product_code():
    from products.models import Product

    last_product = Product.objects.select_for_update().order_by('-created_at').first()
    if not last_product:
        return "PROD0001"
    last_code = last_product.product_code
    product_number = int(last_code[4:]) + 1
    return f"PROD{product_number:04d}"


def generate_base_sku(product):

    # Combine to create SKU
    return slugify(f"BASE-{product.name}").upper()


def generate_sku_for_combinations(product, product_variants,):
    product_code_part = product.product_code if product.product_code else 'PRO'

    product_variants_sku = [product_variant.code for product_variant in product_variants]
    product_sku = ", ".join(product_variants_sku)

    # Combine to create SKU
    return slugify(f"{product_code_part}-{product_sku}").upper()


def generate_variant_code(variant_type, name=None):
    
    variant_code = variant_type.name.upper() if variant_type.name else "NA"
    name = name.upper() if name else "NA"

    # Combine to create SKU
    return slugify(f"{variant_code}-{name}").upper()


def parse_filter(filter_json, context=None):
    """
    context: dict, e.g., {'user': request.user}
    """

    def resolve_value(v):
        if v == "now":
            return timezone.now()
        if v == "__current_user__" and context and 'user' in context:
            user = context['user']
            if user.is_authenticated:
                    return user
            else:
                # Return something that won't break filter, e.g., None or raise error
                return None
        # add more custom value resolution here
        return v

    if not filter_json:
        return Q()

    if isinstance(filter_json, dict):
        if 'or' in filter_json:
            return Q(
                *[parse_filter(cond, context) for cond in filter_json['or']],
                _connector=Q.OR
            )
        elif 'and' in filter_json:
            return Q(
                *[parse_filter(cond, context) for cond in filter_json['and']],
                _connector=Q.AND
            )
        else:
            q_obj = Q()
            for k, v in filter_json.items():
                resolved_value = resolve_value(v)
                if resolved_value is None and 'user' in k:
                    # skip filter with user when user is anonymous
                    continue
                q_obj &= Q(**{k: resolved_value})
            return q_obj
    elif isinstance(filter_json, list):
        q_obj = Q()
        for cond in filter_json:
            q_obj &= parse_filter(cond, context)
        return q_obj

    return Q()


def import_serializer_from_path(path):
    """
    Import a serializer class dynamically from full import path.
    Example: 'yourapp.serializers.ProductSerializer'
    """
    module_path, class_name = path.rsplit('.', 1)
    module = importlib.import_module(module_path)
    serializer_class = getattr(module, class_name)
    return serializer_class


class FilterEngine:
    """Engine to convert filter conditions to Django QuerySet filters"""
    
    def __init__(self, filter_group):
        self.filter_group = filter_group
    
    def apply_to_queryset(self, queryset):
        """Apply filter group conditions to queryset"""
        if not self.filter_group:
            return None
        
        if not self.filter_group.is_active:
            return queryset
            
        conditions = self.filter_group.conditions.filter(is_active=True).order_by('order')
        if not conditions:
            return queryset
        
        # Build Q objects for each condition
        q_objects = []
        for condition in conditions:
            q_obj = self._build_q_object(condition)
            if q_obj:
                q_objects.append(q_obj)
        
        if not q_objects:
            print("No q_objects")
            return queryset
        
        # Combine Q objects based on operator
        if self.filter_group.operator == 'OR':
            combined_q = q_objects[0]
            for q_obj in q_objects[1:]:
                combined_q |= q_obj
        else:  # AND
            combined_q = q_objects[0]
            for q_obj in q_objects[1:]:
                combined_q &= q_obj
        
        try:
            return queryset.filter(combined_q)
        except FieldError as e:
            # Log error and return original queryset
            print(f"FilterEngine error: {e}")
            return queryset
    
    def _build_q_object(self, condition):
        """Build Q object from a filter condition"""
        field_name = condition.field_name
        operator = condition.operator
        value = condition.get_parsed_value()
        
        # Handle special operators
        if operator == 'isnull':
            lookup = f"{field_name}__isnull"
            return Q(**{lookup: value in [True, 'true', '1', 1]})
        
        elif operator == 'range':
            if isinstance(value, list) and len(value) == 2:
                lookup = f"{field_name}__range"
                return Q(**{lookup: value})
        
        elif operator == 'in':
            if isinstance(value, list):
                lookup = f"{field_name}__in"
                return Q(**{lookup: value})
        
        elif operator.startswith('related_'):
            # Handle related field queries
            base_operator = operator.replace('related_', '')
            lookup = f"{field_name}__{base_operator}"
            return Q(**{lookup: value})
        
        else:
            # Standard operators
            lookup = f"{field_name}__{operator}" if operator != 'exact' else field_name
            
            # Type conversion
            converted_value = self._convert_value(value, condition.field_type)
            return Q(**{lookup: converted_value})
        
        return None
    
    def _convert_value(self, value, field_type):
        """Convert value to appropriate Python type"""
        if value is None or value == '':
            return None
            
        try:
            if field_type == 'int':
                return int(value)
            elif field_type == 'float':
                return float(value)
            elif field_type == 'bool':
                return value in [True, 'true', '1', 1, 'yes', 'on']
            elif field_type == 'date':
                if isinstance(value, str):
                    return datetime.strptime(value, '%Y-%m-%d').date()
                return value
            elif field_type == 'datetime':
                if isinstance(value, str):
                    return datetime.strptime(value, '%Y-%m-%d %H:%M:%S')
                return value
            else:
                return str(value)
        except (ValueError, TypeError):
            return value


class ModelIntrospector:
    """Utility to inspect Django models and return field information"""
    
    @staticmethod
    def get_model_fields(model_class, max_depth=2, current_depth=0):
        """Get all filterable fields from a model"""
        fields = []
        
        if current_depth >= max_depth:
            return fields
        
        for field in model_class._meta.get_fields():
            field_info = {
                'name': field.name,
                'verbose_name': getattr(field, 'verbose_name', field.name),
                'type': ModelIntrospector._get_field_type(field),
                'choices': getattr(field, 'choices', None),
                'related_model': getattr(field, 'related_model', None),
            }
            
            fields.append(field_info)
            
            # Add related fields (one level deep)
            if (hasattr(field, 'related_model') and field.related_model and 
                current_depth < max_depth - 1):
                
                related_fields = ModelIntrospector.get_model_fields(
                    field.related_model, max_depth, current_depth + 1
                )
                
                for related_field in related_fields:
                    related_field['name'] = f"{field.name}__{related_field['name']}"
                    related_field['verbose_name'] = f"{field_info['verbose_name']} → {related_field['verbose_name']}"
                    fields.append(related_field)
        
        return fields
    
    @staticmethod
    def _get_field_type(field):
        """Determine field type for filtering"""
        field_type = type(field).__name__
        
        if 'Char' in field_type or 'Text' in field_type:
            return 'char'
        elif 'Integer' in field_type or 'BigInteger' in field_type:
            return 'int'
        elif 'Float' in field_type or 'Decimal' in field_type:
            return 'float'
        elif 'Boolean' in field_type:
            return 'bool'
        elif 'Date' in field_type and 'Time' in field_type:
            return 'datetime'
        elif 'Date' in field_type:
            return 'date'
        elif 'ForeignKey' in field_type:
            return 'fk'
        elif 'ManyToMany' in field_type:
            return 'm2m'
        elif hasattr(field, 'choices') and field.choices:
            return 'choice'
        else:
            return 'char'  # Default fallback


def get_gmc_service():
    credentials = service_account.Credentials.from_service_account_file(
        settings.GOOGLE_SERVICE_ACCOUNT_FILE, scopes=settings.GOOGLE_SCOPES
    )
    service = build("content", "v2.1", credentials=credentials)
    return service


def bulk_upload_products():
    from products.models import Product

    service = get_gmc_service()
    results = []
    products = Product.active_objects.all()
    for product in products:
        attachments = list(product.product_attachments.all())
        primary_attachment = next((att for att in attachments if att.is_primary), None)
        additional_image_links = [
            att.attachment.url for att in attachments if not att.is_primary and att.attachment
        ]
        product_data = {
            "offerId": product.sku,  # unique ID
            "title": (product.name)[:150],
            "description": (product.meta_description or "")[:5000],
            "link": f"https://www.adarccomputer.com/product/{product.slug}/",
            "imageLink": primary_attachment.attachment.url if primary_attachment else "",
            "additionalImageLinks": additional_image_links,
            "availability": "in stock" if (product.base_stock or 0) > 0 else "out of stock",
            "condition": "new",
            "channel": "online",
            "contentLanguage": "en",     # REQUIRED
            "targetCountry": "AE",       # REQUIRED (example: AE for UAE)
            "price": {
                "value": str(product.get_current_price()),
                "currency": "AED",
            },
            "brand": product.brand.name if product.brand else "Generic",
        }
        try:
            request = service.products().insert(
                merchantId=settings.GOOGLE_MERCHANT_ID,
                body=product_data
            )
            response = request.execute()
            results.append(response)
        except Exception as e:
            results.append({"error": str(e), "product": product.sku})
    return results