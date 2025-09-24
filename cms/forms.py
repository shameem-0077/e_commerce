import uuid
from django_summernote.widgets import SummernoteWidget, SummernoteInplaceWidget

from django import forms
from django.db.models import BooleanField, ExpressionWrapper, Q
from django.db import transaction
from django.urls import reverse

from products.models import (
    Product, ProductModel, ProductBrand, ProductReturnPolicy, ProductAttachment,
    Discount, ProductCommonData, ProductSpecificationValue, 
    ProductCategory, ProductBadge, ProductVariantOption, ProductVariantType
)
from orders.models import OrderItem, Order, ORDER_ITEM_CHOICES, ReturnReplacement, OrderItemStatusHistory
from ratings.models import ProductReview
from django.contrib.contenttypes.models import ContentType
from mptt.forms import TreeNodeChoiceField, TreeNodeMultipleChoiceField
from django_select2.forms import Select2Widget, ModelSelect2MultipleWidget
from django.core.exceptions import ValidationError

from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Row, Column, Field, Submit, Div, HTML, Button, Fieldset, Hidden
from crispy_forms.bootstrap import FormActions, TabHolder, Tab, Accordion, AccordionGroup, AppendedText, PrependedText, UneditableField, FieldWithButtons, StrictButton, Modal

from core.models import TaxRule, Banner, Country, Region, HomepageSection
import json

# Step definitions
STEP_BASIC = 1
STEP_PRICING = 2
STEP_IMAGES = 3
STEP_DETAILS = 4
STEP_SEO = 5
STEP_REVIEW = 6

# Fields organized by steps
STEP_FIELDS = {
    STEP_BASIC: ['name', 'model_name', 'sku', 'product_code', 'brand', 'categories', 'variant_options'],
    STEP_PRICING: ['base_currency', 'price', 'base_stock', 'badge'],
    STEP_IMAGES: ['images'],
    STEP_DETAILS: ['short_description', 'description', 'specification', 'common_points', 'return_policy'],
    STEP_SEO: ['meta_title', 'meta_description', 'meta_tags'],
    STEP_REVIEW: []  # Review step doesn't have specific fields
}

class SettingsForm(forms.Form):
    # Site Settings
    site_name = forms.CharField(
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-yellow-500 focus:ring-yellow-500 sm:text-sm'
        })
    )
    site_email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-yellow-500 focus:ring-yellow-500 sm:text-sm'
        })
    )

    # Contact Information
    contact_phone = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-yellow-500 focus:ring-yellow-500 sm:text-sm'
        })
    )
    contact_address = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-yellow-500 focus:ring-yellow-500 sm:text-sm',
            'rows': 3
        })
    )

    # Social Media
    facebook_url = forms.URLField(
        required=False,
        widget=forms.URLInput(attrs={
            'class': 'mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-yellow-500 focus:ring-yellow-500 sm:text-sm'
        })
    )
    twitter_url = forms.URLField(
        required=False,
        widget=forms.URLInput(attrs={
            'class': 'mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-yellow-500 focus:ring-yellow-500 sm:text-sm'
        })
    )
    instagram_url = forms.URLField(
        required=False,
        widget=forms.URLInput(attrs={
            'class': 'mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-yellow-500 focus:ring-yellow-500 sm:text-sm'
        })
    )
    linkedin_url = forms.URLField(
        required=False,
        widget=forms.URLInput(attrs={
            'class': 'mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-yellow-500 focus:ring-yellow-500 sm:text-sm'
        })
    )

    # Email Settings
    smtp_host = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-yellow-500 focus:ring-yellow-500 sm:text-sm'
        })
    )
    smtp_port = forms.IntegerField(
        required=False,
        min_value=1,
        max_value=65535,
        widget=forms.NumberInput(attrs={
            'class': 'mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-yellow-500 focus:ring-yellow-500 sm:text-sm'
        })
    )
    smtp_username = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-yellow-500 focus:ring-yellow-500 sm:text-sm'
        })
    )
    smtp_password = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.PasswordInput(attrs={
            'class': 'mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-yellow-500 focus:ring-yellow-500 sm:text-sm'
        })
    )

    def save(self):
        # Here you would implement the logic to save these settings
        # This could involve saving to a database, updating environment variables,
        # or writing to a configuration file
        pass

class BaseProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = '__all__'
        exclude = ['is_active', 'created_at', 'updated_at']


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True  # Enable multiple file selection

    def __init__(self, attrs=None):
        if attrs is None:
            attrs = {}
        attrs.update({"multiple": "multiple"})  # Add multiple attribute
        super().__init__(attrs)

class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(
            attrs={
                'class': 'sr-only mt-1 w-full px-4 py-3 text-sm text-gray-800 bg-white border-2 border-gray-300 rounded-lg transition-all duration-300 ease-in-out shadow-sm hover:shadow-md focus:outline-none focus:border-yellow-500 focus:ring-2 focus:ring-yellow-200',
                'accept': 'image/*',
                'data_step': 3,
                'allow_multiple_selected': True,  # Enable multiple file selection
                'id': 'id_images',
                'multiple': 'multiple'
            }
        ))  # Use the custom widget
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        """Ensure multiple files are handled properly."""
        single_file_clean = super().clean
        if isinstance(data, list) or isinstance(data, tuple):
            return [single_file_clean(d, initial) for d in data]
        return [single_file_clean(data, initial)]
    

class ProductForm(forms.ModelForm):
    product_images = MultipleFileField(
        required=False,
        help_text="Upload one or more product images",
    )

    categories = forms.ModelMultipleChoiceField(
        queryset=ProductCategory.objects.all().order_by('tree_id', 'lft'),
        required=False,
        widget=forms.CheckboxSelectMultiple(attrs={'id': 'category-tree'}),
        label="Categories"
    )

    variant_options = forms.ModelMultipleChoiceField(
        queryset=ProductVariantOption.active_objects.all(),
        required=False,
        widget=forms.SelectMultiple(attrs={'id': 'variant-options-select'})
    )

    tax_rule = forms.ModelChoiceField(
        queryset=TaxRule.objects.all(),
        required=False,
        widget=forms.Select
    )

    badges = forms.ModelMultipleChoiceField(
        queryset=ProductBadge.active_objects.all(),
        required=False,
        widget=forms.SelectMultiple(
            attrs={
                'id': 'badges-select',
            }
        )
    )

    common_points = forms.ModelMultipleChoiceField(
        queryset=ProductCommonData.active_objects.all(),
        required=False,
        widget=forms.SelectMultiple(
            attrs={
                'id': 'common-points-select',
            }
        )
    )

    features = forms.ModelMultipleChoiceField(
        queryset=ProductSpecificationValue.active_objects.all(),
        required=False,
        widget=forms.SelectMultiple(
            attrs={
                'id': 'features-select',
            }
        )
    )


    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        country, _ = Country.objects.get_or_create(name='United Arab Emirates', defaults={'web_code': 'AE', 'currency': 'AED', 'phone_code': '+971', 'phone_number_length': 9})
        default_tax_rule, _ = TaxRule.objects.get_or_create(country=country, name='VAT 5%', defaults={'tax_percentage': 5})
        self.fields['tax_rule'].initial = default_tax_rule
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        self.helper.attrs = {
            'onsubmit': 'showLoader()',
        }
        
        self.helper.layout = Layout(
            TabHolder(
                Tab('Basic Information',
                    PrependedText('slug', '🔗', active=True),
                    PrependedText('name', '📝', active=True),
                    'sku',
                    'product_code',
                    'brand',
                    'ean_number',
                    HTML('<div class="border border-secondary rounded p-3 mb-3">'),  # start wrapper div with border
                    HTML('<input type="text" id="plugins4_q" placeholder="Search categories..." class="form-control mb-3 p-2">'),
                    HTML('<div id="plugins4"></div>'),
                    HTML('<div id="jstree-container"><div id="category-tree"></div></div>'),
                    HTML('<input type="hidden" id="category-hidden-init" value="{{ form.initial.categories|join:\",\" }}">'),
                    HTML('<div id="category-hidden-container">'),
                    HTML("""
                        {% for cat in form.initial.categories %}
                            <input type="hidden" name="categories" value="{{ cat }}">
                        {% endfor %}
                    """),
                    HTML("</div>"),
                    HTML('</div>'),
                    'is_active',
                    'is_featured',
                    'is_new_arrival',
                    'is_best_seller',
                    'is_best_deal',
                ),
                Tab('Pricing',
                    PrependedText('price', 'AED', active=True),
                    PrependedText('original_price', 'AED', active=True),
                    PrependedText('base_stock', '📦', active=True),
                    PrependedText('tax_rule', '⚖️', active=True),
                    PrependedText('discount', '🔖', active=True),
                    'badges',
                ),
                Tab('Product Images',
                    HTML('''
                        <div id="product-images-upload" class="space-y-4">

                            <!-- Upload New Images -->
                            <div>
                                <label class="block text-sm font-medium text-gray-700">Upload Product Images</label>
                                <input type="file" name="product_images" id="product_images_input" multiple 
                                    class="mt-1 block w-full text-sm text-gray-500 
                                    file:mr-4 file:py-2 file:px-4 
                                    file:rounded-full file:border-0 
                                    file:text-sm file:font-semibold 
                                    file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100">
                            </div>

                            <!-- Preview Selected Images -->
                            <div>
                                <label class="block text-sm font-medium text-gray-700">Preview</label>
                                <div id="image-preview" class="flex flex-wrap gap-4 mt-2">
                                    <!-- Preview images will be dynamically added -->
                                </div>
                            </div>

                            <!-- Already Uploaded Images (if any) -->
                            <div>
                                <label class="block text-sm font-medium text-gray-700">Already Uploaded</label>
                                <div id="uploaded-images" class="flex flex-wrap gap-4 mt-2">
                                    {% for image in form.instance.product_attachments.all|dictsort:"order_id" %}
                                        <div class="relative w-24 h-24 group" data-image-id="{{ image.id }}">
                                            <img src="{{ image.attachment.url }}" class="object-cover w-full h-full rounded shadow" alt="Product Image">
                                            
                                            <!-- Close button -->
                                            <button 
                                                type="button"
                                                class="remove-image-btn absolute -top-2 -right-2 w-6 h-6 bg-red-500 hover:bg-red-600 text-white rounded-full flex items-center justify-center text-xs transition-colors duration-200 shadow-lg"
                                                data-url-template="{% url 'cms:delete_product_attachment' attachment_id=image.id %}"
                                                data-image-id="{{ image.id }}"
                                                title="Remove image">
                                                ✕
                                            </button>
                                            
                                            <!-- Star button -->
                                            <button 
                                                type="button"
                                                class="set-primary-btn absolute inset-0 m-auto w-8 h-8 {% if image.is_primary %}bg-yellow-500 hover:bg-yellow-600{% else %}bg-gray-800 hover:bg-gray-900{% endif %} text-white rounded-full flex items-center justify-center text-sm transition-all duration-200 opacity-0 group-hover:opacity-100 shadow-lg"
                                                data-url-template="{% url 'cms:set_primary_attachment' attachment_id=image.id %}?{{ request.GET.urlencode }}"
                                                data-image-id="{{ image.id }}"
                                                title="{% if image.is_primary %}Primary Image{% else %}Set as Primary{% endif %}">
                                                {% if image.is_primary %}⭐{% else %}☆{% endif %}
                                            </button>
                                        </div>
                                    {% endfor %}
                                </div>
                            </div>

                            <!-- Hidden input for image order -->
                            <input type="hidden" name="image_order" id="image_order">

                        </div>
                    ''')
                ),

                Tab('Details',
                    'short_description',
                    'description',
                    'specification',
                    'common_points',
                    'features',
                    'return_policy',
                ),
                Tab('Variants',
                    'model_name',
                    # UneditableField('variant_options'),
                    'variant_options'
                ),
                Tab('SEO Information',
                    'meta_title',
                    'meta_description',
                    'meta_tags',
                ),
                Tab('View Product',
                    HTML("""
                        <iframe 
                            src="https://www.adarccomputer.com/product/{{ form.instance.slug }}"
                            style="width:100%; height:600px; border:1px solid #ccc; border-radius:8px;"
                        ></iframe>
                    """)
                ),
            ),
            
            FormActions(
                Submit('submit', 'Save Product', css_class='btn btn-primary mt-4'),
                HTML(f'<a href="{reverse("cms:product_management")}" class="btn btn-warning mt-4">Cancel</a>')
            )
        )

    class Meta:
        model = Product
        exclude = ['created_at', 'updated_at', 'entity_id', 'creator', 'updator', 'id']
    

    def clean(self):
        cleaned_data = super().clean()
        price = cleaned_data.get("price")
        original_price = cleaned_data.get("original_price")
        sku = cleaned_data.get("sku")

        # Validate only if both are present
        if original_price and price:
            if original_price <= price:
                self.add_error(
                    "original_price",
                    "Original price must be greater than the product price."
                )
        
        if not sku:
            self.add_error(
                "sku",
                "Please add sku"
            )

        return cleaned_data
    
    
    def save(self, commit=True, **kwargs):
        is_from_product_form = kwargs.pop("is_from_product_form", False)
        update_fields = kwargs.pop("update_fields", None)
        instance = super().save(commit=False)
        instance._is_from_product_form = is_from_product_form
        if commit:
            if update_fields:
                instance.save(update_fields=update_fields)
            else:
                instance.save()
            
            # Handle category relations
            instance.categories.clear()
            if self.cleaned_data.get('categories'):
                instance.categories.set(self.cleaned_data['categories'])
            
            # Handle variant options
            instance.variant_options.clear()
            if self.cleaned_data.get('variant_options'):
                instance.variant_options.set(self.cleaned_data['variant_options'])

            # Handle badges
            instance.badges.clear()
            if self.cleaned_data.get('badges'):
                instance.badges.set(self.cleaned_data['badges'])
            
            # Handle common points
            instance.common_points.clear()
            if self.cleaned_data.get('common_points'):
                instance.common_points.set(self.cleaned_data['common_points'])
            
            # Handle features
            instance.features.clear()
            if self.cleaned_data.get('features'):
                instance.features.set(self.cleaned_data['features'])
            
            # Handle image uploads and ordering
            if self.cleaned_data.get('product_images'):
                # Get the image order from the form data
                image_order = self.data.get("image_order", "").split(",")
                
                # Create a mapping of new image indices to track uploaded files
                new_image_counter = 0
                
                for index, image in enumerate(self.files.getlist('product_images')):
                    # Create the attachment first
                    attachment = ProductAttachment.objects.create(
                        product=instance,
                        attachment=image,
                        is_primary=False,  # Will be set based on order later
                        attachment_type='image',
                        order_id=0  # Temporary order, will be updated
                    )
                    
                    # Find the position of this new image in the order
                    for order_idx, image_id in enumerate(image_order):
                        if image_id == f"new_{new_image_counter}":
                            attachment.order_id = order_idx
                            break
                    
                    new_image_counter += 1
                    attachment.save(update_fields=["order_id"])
            
            # Apply final ordering to all images (both existing and new)
            image_order = self.data.get("image_order", "").split(",")
            
            for order_idx, image_id in enumerate(image_order):
                if image_id.startswith("new_"):
                    # This is a new image, already handled above
                    continue
                else:
                    # This is an existing image, update its order
                    try:
                        attachment = instance.product_attachments.filter(id=image_id).first()
                        if attachment:
                            attachment.order_id = order_idx
                            attachment.save(update_fields=["order_id"])
                    except Exception as err:
                        print(str(err), "error=====")
                        # Skip invalid image IDs
                        continue
            
            # Set the first image (order_id = 0) as primary
            primary_attachment = instance.product_attachments.filter(order_id=0).first()
            if primary_attachment:
                # Clear existing primary flags
                instance.product_attachments.update(is_primary=False)
                # Set new primary
                primary_attachment.is_primary = True
                primary_attachment.save(update_fields=["is_primary"])
        
        return instance
    
class ProductModelForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            Fieldset(
                'Basic Details',
                'name',
                'is_active'
            ),
            
            FormActions(
                Submit('submit', 'Save Model', css_class='btn btn-primary mt-4'),
                HTML(f'<a href="{reverse("cms:model_management")}" class="btn btn-warning mt-4">Cancel</a>')
            )
        )

    class Meta:
        model = ProductModel
        fields = ['name', 'is_active']

    def clean_name(self):
        name = self.cleaned_data.get('name')
        if not name:
            raise forms.ValidationError('Model name is required.')
        return name.strip()

class DiscountForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            Fieldset(
                'Basic Details',
                'name',
                'discount_percentage',
                'discount_amount',
                'start_date',
                'end_date',
                'is_active'
            ),
            
            FormActions(
                Submit('submit', 'Save Discount', css_class='btn btn-primary mt-4'),
                HTML(f'<a href="{reverse("cms:discount_management")}" class="btn btn-warning mt-4">Cancel</a>')
            )
        )
    class Meta:
        model = Discount
        fields = [
            'name', 'discount_percentage', 'discount_amount', 
            'start_date', 'end_date',
        ]

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        discount_type = cleaned_data.get('discount_type')
        discount_value = cleaned_data.get('discount_value')
        
        if start_date and end_date and start_date >= end_date:
            raise forms.ValidationError('End date must be after start date.')
        
        if discount_type == 'percentage':
            cleaned_data['discount_percentage'] = discount_value
        elif discount_type == 'fixed':
            cleaned_data['discount_amount'] = discount_value
        
        # if cleaned_data['discount_percentage'] and cleaned_data['discount_percentage'] > 100:
        #     raise forms.ValidationError('Percentage discount cannot be greater than 100%.')
        
        return cleaned_data

class CommonPointForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            Fieldset(
                'Section Details',
                'title',
                'icon',
                'is_active'
            ),
            
            FormActions(
                Submit('submit', 'Save Section', css_class='btn btn-primary mt-4'),
                HTML(f'<a href="{reverse("cms:homepage_section_management")}" class="btn btn-warning mt-4">Cancel</a>')
            )
        )
    class Meta:
        model = ProductCommonData
        fields = ['title', 'icon', 'is_active']

class ReturnPolicyForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            Fieldset(
                'Basic Details',
                'name',
                'conditions'
            ),
            Fieldset(
                'Return Policy Details',
                'accept_returns',
                'return_window_days',
                'return_conditions',
            ),
            Fieldset(
                'Replacement Policy Details',
                'accept_replacement',
                'replacement_window_days',
                'replacement_conditions',
            ),
            
            FormActions(
                Submit('submit', 'Save Section', css_class='btn btn-primary mt-4'),
                HTML(f'<a href="{reverse("cms:homepage_section_management")}" class="btn btn-warning mt-4">Cancel</a>')
            )
        )

    class Meta:
        model = ProductReturnPolicy
        fields = [
            'name', 'accept_returns', 'return_window_days', 'return_percentage',
            'accept_replacement', 'replacement_window_days', 'return_conditions',
            'replacement_conditions', 'conditions'
        ]

    def clean_name(self):
        name = self.cleaned_data.get('name')
        if not name:
            raise forms.ValidationError('Policy name is required.')
        return name.strip()

    def clean_return_percentage(self):
        return_percentage = self.cleaned_data.get('return_percentage')
        if return_percentage is not None and (return_percentage < 0 or return_percentage > 100):
            raise forms.ValidationError('Return percentage must be between 0 and 100.')
        return return_percentage

    def clean_return_window_days(self):
        return_window_days = self.cleaned_data.get('return_window_days')
        if return_window_days is not None and return_window_days < 0:
            raise forms.ValidationError('Return window days cannot be negative.')
        return return_window_days

    def clean_replacement_window_days(self):
        replacement_window_days = self.cleaned_data.get('replacement_window_days')
        if replacement_window_days is not None and replacement_window_days < 0:
            raise forms.ValidationError('Replacement window days cannot be negative.')
        return replacement_window_days

class SpecificationForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            Fieldset(
                'Basic Details',
                'title',
                'value'
            ),
            
            FormActions(
                Submit('submit', 'Save Section', css_class='btn btn-primary mt-4'),
                HTML(f'<a href="{reverse("cms:homepage_section_management")}" class="btn btn-warning mt-4">Cancel</a>')
            )
        )
    class Meta:
        model = ProductSpecificationValue
        fields = ['title', 'value']


class BannerForm(forms.ModelForm):
    start_date = forms.DateTimeField(
        required=False,
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'})
    )
    end_date = forms.DateTimeField(
        required=False,
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            TabHolder(
                Tab('Basic Information',
                    'title',
                    'redirect_url',
                    'description',
                ),
                Tab('Schedule information',
                    Field('start_date'),
                    Field('end_date')
                ),
                Tab('Banner Image',
                    'banner_image',
                    Field(
                        HTML('''
                            <div id="banner-image-upload" class="space-y-4">
                                <!-- Preview Selected Images -->
                                <div>
                                    <label class="block text-sm font-medium text-gray-700">Preview</label>
                                    <div id="banner-image-preview" class="flex flex-wrap gap-4 mt-2">
                                        <!-- Preview images will be dynamically added here with the same structure as uploaded images -->
                                    </div>
                                </div>

                                <!-- Already Uploaded Images (if any) -->
                                <div>
                                    <label class="block text-sm font-medium text-gray-700">Already Uploaded</label>
                                    <div id="banner-uploaded-images" class="flex flex-wrap gap-4 mt-2">
                                        {% if form.instance.banner_image %}
                                            <div class="relative w-24 h-24 group">
                                                <img src="{{ form.instance.banner_image.url }}" class="object-cover w-full h-full rounded shadow" alt="Banner Image">
                                                
                                                <!-- Close button (top-right corner) -->
                                                <button 
                                                    type="button"
                                                    class="remove-uploaded-banner-btn absolute -top-2 -right-2 w-6 h-6 bg-red-500 hover:bg-red-600 text-white rounded-full flex items-center justify-center text-xs transition-colors duration-200 shadow-lg"
                                                    title="Remove banner image">
                                                    ✕
                                                </button>
                                            </div>
                                        {% endif %}
                                    </div>
                                </div>

                            </div>
                        ''')
                    ),
                ),
                Tab('Display Settings',
                    'banner_type',
                    'position',
                    'priority',
                    'is_for_mobile',
                    'is_active',
                ),
            ),
            
            FormActions(
                Submit('submit', 'Save Banner', css_class='btn btn-primary mt-4'),
                HTML(f'<a href="{reverse("cms:product_management")}" class="btn btn-warning mt-4">Cancel</a>')
            )
        )

    class Meta:
        model = Banner
        fields = [
            'title', 'description', 'banner_image', 'start_date', 'end_date',
            'banner_type', 'position', 'priority', 'redirect_url', 'is_for_mobile', 'is_active'
        ]

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        
        if start_date and end_date and start_date >= end_date:
            raise forms.ValidationError('End date must be after start date.')
        
        return cleaned_data

    def clean_priority(self):
        priority = self.cleaned_data.get('priority')
        if priority is not None and priority < 0:
            raise forms.ValidationError('Priority cannot be negative.')
        return priority


class CategoryForm(forms.ModelForm):
    parent = forms.ModelMultipleChoiceField(
        queryset=ProductCategory.objects.all().order_by('tree_id', 'lft'),
        required=False,
        widget=forms.CheckboxSelectMultiple(attrs={'id': 'category-tree'}),
        label="Categories"
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            TabHolder(
                Tab('Basic Information',
                    'name',
                    Field(
                        HTML('<h1>Parent Category</h1>'),
                        HTML('<div class="border border-secondary rounded p-3 mb-3">'),  # start wrapper div with border
                        HTML('<input type="text" id="plugins4_q" placeholder="Search categories..." class="form-control mb-3 p-2">'),
                        HTML('<div id="plugins4"></div>'),
                        HTML('<div id="jstree-container"><div id="category-tree"></div></div>'),
                        HTML('<input type="hidden" id="category-hidden-init" value="{{ form.initial.parent|default_if_none:"" }}">'),
                        HTML('<div id="category-hidden-container">'),
                        HTML("""
                            {% if form.initial.parent %}
                                <input type="hidden" name="parent" value="{{ form.initial.parent.id }}">
                            {% endif %}
                        """),
                        HTML("</div>"),
                        HTML('</div>'),  # end wrapper div
                    ),
                ),
                Tab('Icons',
                    'icon',
                    Field(
                        HTML('''
                            <div id="icon-image-upload" class="space-y-4">
                                <!-- Preview Selected Images -->
                                <div>
                                    <label class="block text-sm font-medium text-gray-700">Preview</label>
                                    <div id="image-preview" class="flex flex-wrap gap-4 mt-2">
                                        <!-- Preview images will be dynamically added here with the same structure as uploaded images -->
                                    </div>
                                </div>

                                <!-- Already Uploaded Images (if any) -->
                                <div>
                                    <label class="block text-sm font-medium text-gray-700">Already Uploaded</label>
                                    <div id="uploaded-images" class="flex flex-wrap gap-4 mt-2">
                                        {% if form.instance.icon %}
                                            <div class="relative w-24 h-24 group">
                                                <img src="{{ form.instance.icon.url }}" class="object-cover w-full h-full rounded shadow" alt="Category Icon">
                                            </div>
                                        {% endif %}
                                    </div>
                                </div>

                            </div>
                        ''')
                    ),
                    'small_icon',
                    Field(
                        HTML('''
                            <div id="small-icon-image-upload" class="space-y-4">
                                <!-- Preview Selected Images -->
                                <div>
                                    <label class="block text-sm font-medium text-gray-700">Preview</label>
                                    <div id="small-icon-image-preview" class="flex flex-wrap gap-4 mt-2"></div>
                                </div>

                                <!-- Already Uploaded Images (if any) -->
                                <div>
                                    <label class="block text-sm font-medium text-gray-700">Already Uploaded</label>
                                    <div id="small-uploaded-images" class="flex flex-wrap gap-4 mt-2">
                                        {% if form.instance.small_icon %}
                                            <div class="relative w-24 h-24 group">
                                                <img src="{{ form.instance.small_icon.url }}" class="object-cover w-full h-full rounded shadow" alt="Category Small Icon">
                                            </div>
                                        {% endif %}
                                    </div>
                                </div>

                            </div>
                        ''')
                    ),
                ),
                Tab('SEO details',
                    'meta_title',
                    'meta_description',
                    'meta_keywords',
                ),
                Tab('Feature details',
                    'is_featured',
                    'enable_shop_by_category',
                    'enable_in_highlight',
                    'enable_in_side_menu',
                    'enable_in_top_menu',
                    'is_active',
                ),
            ),

            FormActions(
                Submit('submit', 'Save Category', css_class='btn btn-primary mt-4'),
                HTML(f'<a href="{reverse("cms:product_management")}" class="btn btn-warning mt-4">Cancel</a>')
            )
        )

    class Meta:
        model = ProductCategory
        fields = [
            'name',
            'parent',
            'icon',
            'small_icon',

            'meta_title',
            'meta_description',
            'meta_keywords',

            'is_featured',
            'enable_shop_by_category',
            'enable_in_highlight',
            'enable_in_side_menu',
            'enable_in_top_menu',
            'is_active',
        ]
    
    def clean_parent(self):
        parent = self.cleaned_data.get('parent')
        if parent and parent.count() > 1:
            raise forms.ValidationError("Only one parent category is allowed.")
        return parent.first() if parent else None


class ProductBrandForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            Fieldset("Basic details",
                'name',
                'icon',
                Field(
                    HTML('''
                        <div id="icon-image-upload" class="space-y-4">
                            <!-- Preview Selected Images -->
                            <div>
                                <label class="block text-sm font-medium text-gray-700">Preview</label>
                                <div id="icon-image-preview" class="flex flex-wrap gap-4 mt-2"></div>
                            </div>

                            <!-- Already Uploaded Images (if any) -->
                            <div>
                                <div id="icon-image" class="flex flex-wrap gap-4 mt-2">
                                    <div class="relative w-24 h-24">
                                        {% if form.instance.icon %}
                                            <img src="{{ form.instance.icon.url }}" class="object-cover w-full h-full rounded shadow" alt="Product Image" />
                                        {% endif %}
                                    </div>
                                </div>
                            </div>

                        </div>
                    ''')
                ),
            ),

            Fieldset("Feature details",
                'is_featured',
                'is_active',
            ),

            FormActions(
                Submit('submit', 'Save Brand', css_class='btn btn-primary mt-4'),
                HTML(f'<a href="{reverse("cms:product_management")}" class="btn btn-warning mt-4">Cancel</a>')
            )
        )


    class Meta:
        model = ProductBrand
        fields = ['name', 'icon', 'is_featured', 'is_active']

    def clean_name(self):
        name = self.cleaned_data.get('name')
        if not name:
            raise forms.ValidationError('Brand name is required.')
        return name.strip()


class CountryForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            Fieldset("Basic details",
                'name',
                'web_code',
                PrependedText('currency', 'AED'),
                'flag',
                'phone_code',
                'phone_number_length',
            ),

            FormActions(
                Submit('submit', 'Save Country', css_class='btn btn-primary mt-4'),
                HTML(f'<a href="{reverse("cms:country_management")}" class="btn btn-warning mt-4">Cancel</a>')
            )
        )
    class Meta:
        model = Country
        fields = ['name', 'web_code', 'currency', 'flag', 'phone_code', 'phone_number_length']


class RegionForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            Fieldset("Basic details",
                'name',
                'country',
                AppendedText('delivery_time', 'days'),
                'is_default',
            ),

            FormActions(
                Submit('submit', 'Save Region', css_class='btn btn-primary mt-4'),
                HTML(f'<a href="{reverse("cms:region_management")}" class="btn btn-warning mt-4">Cancel</a>')
            )
        )
    class Meta:
        model = Region
        fields = ['name', 'country', 'delivery_time', 'is_default']


class HomepageSectionForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            Fieldset(
                'Section Details',
                'title',
                'content_type',
                'serializer_class',
                'filter_config',
                'limit',
                'ordering',
                'is_active'
            ),
            
            FormActions(
                Submit('submit', 'Save Section', css_class='btn btn-primary mt-4'),
                HTML(f'<a href="{reverse("cms:homepage_section_management")}" class="btn btn-warning mt-4">Cancel</a>')
            )
        )
    class Meta:
        model = HomepageSection
        fields = ['title', 'content_type', 'serializer_class', 'filter_config', 'order_by', 'limit', 'ordering', 'is_active']


class ProductVariantOptionForm(forms.ModelForm):

    variant_type = forms.ModelChoiceField(
        queryset=ProductVariantType.objects.all(),
        required=True,
        widget=forms.Select
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            Fieldset(
                'Variant option Details',
                'variant_type',
                'value',
                'is_active'
            ),
            
            FormActions(
                Submit('submit', 'Save Variant option', css_class='btn btn-primary mt-4'),
                HTML(f'<a href="{reverse("cms:variant_management")}" class="btn btn-warning mt-4">Cancel</a>')
            )
        )
    class Meta:
        model = ProductVariantOption
        fields = ['variant_type', 'value', 'is_active']


class ProductVariantTypeForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            Fieldset(
                'Variant type Details',
                'name',
                'is_active'
            ),
            
            FormActions(
                Submit('submit', 'Save Variant type', css_class='btn btn-primary mt-4'),
                HTML(f'<a href="{reverse("cms:variant_type_management")}" class="btn btn-warning mt-4">Cancel</a>')
            )
        )

    class Meta:
        model = ProductVariantType
        fields = ['name', 'is_active']


class OrderItemStatusForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            Fieldset(
                'New Status',
                'status'
            ),
            
            FormActions(
                Submit('submit', 'Update Status', css_class='inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-yellow-600 hover:bg-yellow-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-yellow-500'),
                HTML(f'<a href="{reverse("cms:order_item_management")}" class="btn btn-warning mt-4">Cancel</a>')
            )
        )
    class Meta:
        model = OrderItem
        fields = ['status']


class OrderStatusForm(forms.ModelForm):
    estimated_delivery_date = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date'}),
        required=False
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            Field('carrier'),
            Field('tracking_number'),
            Field('estimated_delivery_date'),
            
            FormActions(
                Submit('submit', 'Update Order', css_class='inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-yellow-600 hover:bg-yellow-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-yellow-500'),
                HTML(f'<a href="{reverse("cms:order_management")}" class="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-yellow-600 hover:bg-yellow-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-yellow-500">Cancel</a>')
            )
        )
    class Meta:
        model = Order
        fields = ['carrier', 'tracking_number', 'estimated_delivery_date']


class ProductReviewForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            Fieldset(
                'Approve',
                'is_approved'
            ),

            FormActions(
                Submit('submit', 'Update Review', css_class='inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-yellow-600 hover:bg-yellow-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-yellow-500'),
                HTML(f'<a href="{reverse("cms:review_management")}" class="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-yellow-600 hover:bg-yellow-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-yellow-500">Cancel</a>')
            )
        )
    class Meta:
        model = ProductReview
        fields = ['is_approved']


class ReturnReplacementForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_tag = True
        self.helper.form_class = 'space-y-4'
        
        self.helper.layout = Layout(
            Fieldset(
                'Approve',
                'is_approved'
            ),

            FormActions(
                Submit('submit', 'Update Return/Replacement', css_class='inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-yellow-600 hover:bg-yellow-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-yellow-500'),
                HTML(f'<a href="{reverse("cms:return_window_management")}" class="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-yellow-600 hover:bg-yellow-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-yellow-500">Cancel</a>')
            )
        )
    class Meta:
        model = ReturnReplacement
        fields = ['is_approved']


class OrderItemStatusInlineForm(forms.ModelForm):
    common_statuses = forms.MultipleChoiceField(
        choices=OrderItem._meta.get_field("status").choices,
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label=""
    )

    additional_statuses = forms.MultipleChoiceField(
        choices=OrderItem._meta.get_field("status").choices,
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label=""
    )

    user_side_statuses = forms.MultipleChoiceField(
        choices=OrderItem._meta.get_field("status").choices,
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label=""
    )

    class Meta:
        model = OrderItem
        fields = ["common_statuses", "additional_statuses", "user_side_statuses"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        common_included_statuses = ["confirmed", "shipped", "out_for_delivery", "delivered", "closed", "arrived"]  # dynamically set
        additional_included_statuses = ["cancelled_by_seller", "cancel_approved", "cancel_rejected", "return_approved", "return_rejected", "replacement_approved", "replacement_rejected"]  # dynamically set
        user_side_included_statuses = ["cancel_requested", "return_requested", "replacement_requested"]  # dynamically set

        self.fields["common_statuses"].choices = [
            (v, l) for v, l in self.fields["common_statuses"].choices if v in common_included_statuses
        ]

        self.fields["additional_statuses"].choices = [
            (v, l) for v, l in self.fields["additional_statuses"].choices if v in additional_included_statuses
        ]

        self.fields["user_side_statuses"].choices = [
            (v, l) for v, l in self.fields["user_side_statuses"].choices if v in user_side_included_statuses
        ]

        self.helper = FormHelper()
        self.helper.form_method = "post"
        self.helper.form_tag = False
        self.helper.form_class = "status-update-form"

        self.helper.layout = Layout(
            HTML("""
                {% load custom_filters %}
                <div class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
                    {% for value, label in form.common_statuses.field.choices %}
                        {% with is_checked=form.instance|status_in_history:label %}
                        <label class="flex items-center p-3 border rounded-lg transition-colors duration-200 {% if is_checked %}bg-orange-100 border-gray-300 text-gray-500 cursor-not-allowed pointer-events-none{% else %}cursor-pointer bg-white hover:bg-blue-50 hover:border-blue-300{% endif %}">
                            <input type="checkbox" name="{{ form.common_statuses.html_name }}" value="{{ value }}"
                                   class="status-checkbox hidden"
                                   {% if value in form.common_statuses.value %}checked{% endif %}
                                   {% if is_checked %}disabled{% endif %}>
                            <span class="text-sm font-medium">{{ label }}</span>
                        </label>
                        {% endwith %}
                    {% empty %}
                        <div class="col-span-full text-center text-gray-500 py-4">No status choices available</div>
                    {% endfor %}
                </div>

                <hr />
                <h4 class="text-sm font-medium text-gray-700 mb-3">Additional status</h4>
                <div class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
                    {% for value, label in form.additional_statuses.field.choices %}
                        {% with is_checked=form.instance|status_in_history:label %}
                        <label class="flex items-center p-3 border rounded-lg transition-colors duration-200 {% if is_checked %}bg-orange-100 border-gray-300 text-gray-500 cursor-not-allowed pointer-events-none{% else %}cursor-pointer bg-white hover:bg-blue-50 hover:border-blue-300{% endif %}">
                            <input type="checkbox" name="{{ form.additional_statuses.html_name }}" value="{{ value }}"
                                   class="status-checkbox hidden"
                                   {% if value in form.additional_statuses.value %}checked{% endif %}
                                   {% if is_checked %}disabled{% endif %}>
                            <span class="text-sm font-medium">{{ label }}</span>
                        </label>
                        {% endwith %}
                    {% empty %}
                        <div class="col-span-full text-center text-gray-500 py-4">No status choices available</div>
                    {% endfor %}
                </div>

                <hr />
                <h4 class="text-sm font-medium text-gray-700 mb-3">User side status</h4>
                <div class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
                    {% for value, label in form.user_side_statuses.field.choices %}
                        {% with is_checked=form.instance|status_in_history:label %}
                        <label class="flex items-center p-3 border rounded-lg transition-colors duration-200 cursor-not-allowed pointer-events-none bg-orange-100 border-gray-300 text-gray-500 {% if is_checked %}bg-gray-100 border-gray-300 text-gray-500 cursor-not-allowed pointer-events-none{% else %}cursor-pointer bg-white hover:bg-blue-50 hover:border-blue-300{% endif %}">
                            <input type="checkbox" name="{{ form.user_side_statuses.html_name }}" value="{{ value }}"
                                   class="status-checkbox hidden"
                                   {% if value in form.user_side_statuses.value %}checked{% endif %}
                                   {% if is_checked %}disabled{% endif %}>
                            <span class="text-sm font-medium">{{ label }}</span>
                        </label>
                        {% endwith %}
                    {% empty %}
                        <div class="col-span-full text-center text-gray-500 py-4">No status choices available</div>
                    {% endfor %}
                </div>

                <script>
                document.addEventListener('DOMContentLoaded', function() {
                    const checkboxes = document.querySelectorAll('.status-checkbox');
                    checkboxes.forEach(checkbox => {
                        checkbox.addEventListener('change', function() {
                            const label = this.closest('label');
                            if (this.checked) {
                                label.className = label.className.replace(/bg-white|hover:bg-blue-50|hover:border-blue-300/g, '');
                                label.className += ' bg-blue-100 border-blue-400 text-blue-800';
                            } else {
                                label.className = label.className.replace(/bg-blue-100|border-blue-400|text-blue-800/g, '');
                                label.className += ' bg-white hover:bg-blue-50 hover:border-blue-300';
                            }
                        });
                    });
                });
                </script>
            """)
        )


class OrderItemStatusHistoryInlineForm(forms.ModelForm):


    class Meta:
        model = OrderItemStatusHistory
        fields = ["status"]
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.helper = FormHelper()
        self.helper.form_method = "post"
        self.helper.form_tag = False

        self.helper.layout = Layout(
            HTML(
                """
                <button 
                    type="button" 
                    data-toggle="modal" 
                    data-target="#deleteStatusModal" 
                    data-form-id="status-delete-form-{{ history.pk }}"
                    class="absolute inset-0 w-full h-full bg-red-500 text-white rounded-full opacity-0 group-hover:opacity-100 transition-opacity duration-200 flex items-center justify-center text-sm hover:bg-red-600"
                    title="Delete this status"
                >
                    <i class="fas fa-times"></i>
                </button>
                """
            )

        )
        