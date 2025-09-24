from datetime import timedelta
import openpyxl
import csv
import os
from mailqueue.models import MailerMessage

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.db.models import Sum, Count, Prefetch, Avg, F, FloatField, Q
from django.utils import timezone
from django.conf import settings as SETTINGS
from django.utils.html import escape
from django_q.tasks import async_task
from django.forms import modelformset_factory

from oauth2_provider.models import AccessToken, Application, RefreshToken
from oauthlib.common import generate_token

from orders.models import Order, Invoice, OrderItem, Transaction, ReturnReplacement, ORDER_ITEM_CHOICES, ORDER_STATUS_CHOICES, OrderItemStatusHistory
from products.models import (
    Product, ProductModel, ProductBrand, 
    ProductVariantOption, ProductReturnPolicy, ProductVariantType, 
    ProductCommonData, 
    ProductSpecificationValue, ProductCategory
)
from core.models import Banner, Country, Region, TaxRule, HomepageSection, FilterGroup, FilterCondition
from users.models import User, Profile
from carts.models import Cart, CartItem
from wishlists.models import Wishlist
from django.core.paginator import Paginator
from products.models import ProductAttachment
from django.http import JsonResponse, HttpResponse, HttpResponseRedirect
from users.forms import UserForm
from .forms import (
    SettingsForm, ProductForm, ProductModelForm,
      DiscountForm, CommonPointForm, ReturnPolicyForm,
        SpecificationForm, BannerForm, CategoryForm,
          ProductBrandForm, CountryForm, RegionForm,
            HomepageSectionForm, ProductVariantOptionForm,
            ProductVariantTypeForm, OrderItemStatusForm, OrderItemStatusInlineForm,
            OrderStatusForm, ProductReviewForm, ReturnReplacementForm, OrderItemStatusHistoryInlineForm
)
import json
from django.core.serializers.json import DjangoJSONEncoder
from uuid import UUID
from django.urls import reverse
from django.views.decorators.http import require_POST, require_http_methods
from products.models import Discount
from django.template.loader import render_to_string
from weasyprint import HTML
from django.db.models.functions import Coalesce
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from api.v1.orders.filters import OrderFilter, OrderItemFilter
from .filters import (
    ProductFilter, ProductCategoryFilter,
      ProductReviewFilter, ProductBrandFilter,
        RegionFilter)
from ratings.models import ProductReview
from orders.tasks import update_one_order_status
from core.functions import FilterEngine, import_serializer_from_path
from api.v1.orders.functions import (
    generate_order_invoice, calculate_order_amount,
      send_order_confirmation_email, send_order_shipped_email,
      send_order_items_cancelled_by_seller_email,
      send_order_cancellation_request_accepted_email,
      send_order_cancellation_request_rejected_email,
      send_order_item_return_request_accepted_email,
      send_order_item_return_request_rejected_email
    )


def admin_required(view_func):
    return user_passes_test(lambda u: u.is_staff or u.is_superuser)(login_required(view_func))

def is_admin(user):
    return user.is_staff or user.is_superuser

def admin_login(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        
        if user is not None and (user.is_staff or user.is_superuser):
            login(request, user)
            return redirect('cms:admin_dashboard')
        else:
            messages.error(request, 'Invalid credentials or insufficient permissions.')
    
    return render(request, 'cms/auth/admin_login.html')

@login_required
@admin_required
def admin_logout(request):
    logout(request)
    return redirect('cms:admin_login')

@login_required
@admin_required
def admin_dashboard(request):
    # Get current date and last week
    today = timezone.now()
    last_week = today - timedelta(days=7)
    
    # Calculate statistics
    total_orders = Order.active_objects.filter(current_status__in=['confirmed', 'shipped', 'arrived', 'out_for_delivery', 'delivered']).count()
    total_revenue = Order.active_objects.filter(current_status='delivered').aggregate(total=Sum('total_price'))['total'] or 0
    total_customers = Profile.active_objects.count()
    total_products = Product.active_objects.count()
    
    # Recent statisticsq
    recent_orders = Order.objects.filter(created_at__gte=last_week, current_status__in=['confirmed', 'shipped', 'arrived', 'out_for_delivery', 'delivered'])
    recent_revenue = recent_orders.aggregate(total=Sum('total_price'))['total'] or 0
    recent_customers = Profile.objects.filter(user__date_joined__gte=last_week).count()
    
    # Get top selling products
    top_products = Product.active_objects.annotate(
        order_count=Count('orderitem')
    ).order_by('-order_count')[:5]
    
    # Get recent orders
    recent_orders_list = Order.active_objects.order_by('-created_at')[:5]
    
    # Get cart statistics
    active_carts = Cart.active_objects.filter(is_active=True).count()
    total_wishlists = Wishlist.active_objects.count()
    
    context = {
        'total_orders': total_orders,
        'total_revenue': total_revenue,
        'total_customers': total_customers,
        'total_products': total_products,
        'recent_revenue': recent_revenue,
        'recent_orders': recent_orders.count(),
        'recent_customers': recent_customers,
        'top_products': top_products,
        'recent_orders_list': recent_orders_list,
        'active_carts': active_carts,
        'total_wishlists': total_wishlists,
    }
    
    return render(request, 'cms/main/admin_dashboard.html', context)

@login_required
@admin_required
def product_management(request):
    per_page = request.GET.get('per_page', 10)
    # Get all products with pagination
    primary_image_queryset = ProductAttachment.objects.filter(is_primary=True)
    products = Product.objects.all().prefetch_related(
        Prefetch('product_attachments', queryset=primary_image_queryset, to_attr='primary_images')
    ).order_by('-created_at')

    
    filter_set = ProductFilter(request.GET, queryset=products)
    if filter_set.is_valid():
        products = filter_set.qs
    
    paginator = Paginator(products, per_page)  # Show products per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'per_page': per_page,
        'filter_set': filter_set,
    }
    
    return render(request, 'cms/products/product_management.html', context)

@login_required
@admin_required
def product_edit(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    
    # Get selected categories for the product
    selected_categories = [cat.pk for cat in product.categories.all()]
    
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            form.save(is_from_product_form=True)
            messages.success(request=request, message="Product edited")
            return redirect(
                reverse('cms:product_edit', kwargs={'product_id': form.instance.pk}) + '?' + request.GET.urlencode()
            )
            
    else:
        form = ProductForm(instance=product)
        form.initial['categories'] = product.categories.values_list('id', flat=True)
        form.initial['tax_rule'] = TaxRule.active_objects.first()
    
    # Get root category for drilldown tree
    root_categories = ProductCategory.active_objects.filter(level=0)
    
    # Get selected categories for the product
    selected_categories = product.categories.values_list('id', flat=True)
    
    context = {
        'form': form,
        'product': product,
        'root_categories': root_categories,
        'selected_categories': selected_categories,
    }
    
    return render(request, 'cms/products/product_form.html', context)

@login_required
@admin_required
def product_delete(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    
    if request.method == 'POST':
        product.delete()
        messages.success(request=request, message='Product deleted successfully!')
        return redirect(
            reverse('cms:product_management')
        )
    
    context = {'product': product}
    return render(request, 'cms/products/product_delete.html', context)

class CustomJSONEncoder(DjangoJSONEncoder):
    def default(self, obj):
        if isinstance(obj, UUID):
            return str(obj)
        return super().default(obj)

@login_required
@admin_required
def product_create(request):    
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            form.save(is_from_product_form=True)
            return redirect(
                reverse('cms:product_edit', kwargs={'product_id': form.instance.pk}) + '?' + request.GET.urlencode()
            )
    else:
        form = ProductForm()
        form.initial['tax_rule'] = TaxRule.active_objects.first()
    
    # Get root category for drilldown tree
    root_categories = ProductCategory.active_objects.filter(level=0)
    
    # Get selected categories for the product
    selected_categories = []
    
    context = {
        'form': form,
        'product': None,
        'root_categories': root_categories,
        'selected_categories': selected_categories,
    }
    
    return render(request, 'cms/products/product_form.html', context)


# Category Management Views
@login_required
@admin_required
def category_management(request):
    per_page = request.GET.get('per_page', 10)
    
    # Base queryset
    categories = ProductCategory.active_objects.select_related(
        'parent',
        'parent__parent'
    ).all()
    
    filter_set = ProductCategoryFilter(request.GET, queryset=categories)
    if filter_set.is_valid():
        categories = filter_set.qs
    
    # Order the results
    categories = categories.order_by('parent__parent__name', 'parent__name', 'name')
    
    # Pagination
    paginator = Paginator(categories, per_page)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'filter_set': filter_set,
        'per_page': per_page,
    }
    return render(request, 'cms/categories/category_management.html', context)

@login_required
@admin_required
def category_create(request):
    """
    View for creating categories in the hierarchical structure.
    Categories can be created at any level (top, mid, or child) based on the parent selection.
    """
    if request.method == 'POST':
        form = CategoryForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                with transaction.atomic():
                    # Get form data
                    name = form.cleaned_data['name']
                    parent = form.cleaned_data['parent']
                    icon = form.cleaned_data['icon']
                    small_icon = form.cleaned_data['small_icon']
                    is_active = form.cleaned_data['is_active']
                    is_featured = form.cleaned_data['is_featured']
                    enable_shop_by_category = form.cleaned_data['enable_shop_by_category']
                    enable_in_highlight = form.cleaned_data['enable_in_highlight']
                    enable_in_side_menu = form.cleaned_data['enable_in_side_menu']

                    # Create the category
                    category = ProductCategory.objects.create(
                        name=name,
                        parent=parent,
                        icon=icon if icon else None,
                        small_icon=small_icon if small_icon else None,
                        is_active=is_active,
                        is_featured=is_featured,
                        enable_shop_by_category=enable_shop_by_category,
                        enable_in_highlight=enable_in_highlight,
                        enable_in_side_menu=enable_in_side_menu
                    )

                    return redirect(
                        reverse('cms:category_management')
                    )
                
            except Exception as e:
                form.add_error(None, str(e))
    else:
        form = CategoryForm()
    
    context = {
        'title': 'Create Category',
        'form': form,
        'category': None
    }
    return render(request, 'cms/categories/category_form.html', context)


@login_required
@admin_required
def category_edit(request, category_id):
    category = ProductCategory.objects.get(id=category_id)

    if request.method == 'POST':
        form = CategoryForm(request.POST, request.FILES, instance=category)
        if form.is_valid():
            form.save()
            redirect_url = reverse('cms:category_edit', kwargs={'category_id': form.instance.pk}) + '?' + request.GET.urlencode()
            message = 'Category updated successfully.'
            messages.success(request=request, message=message)
            return redirect(redirect_url)
    else:
        # Initialize form with existing data
        form = CategoryForm(instance=category)
    context = {
        'title': 'Edit Category',
        'form': form,
        'category': category,
    }
    return render(request, 'cms/categories/category_form.html', context)


@login_required
@admin_required
def category_delete(request, category_id):
    try:
        category = ProductCategory.active_objects.get(id=category_id)
    except ProductCategory.DoesNotExist:
        return redirect(
            reverse('cms:category_management') + '?' + request.GET.urlencode()
        )
        
    if request.method == 'POST':
        try:
            # Check if category has children
            has_children = ProductCategory.active_objects.filter(parent=category).exists()
            
            if has_children:
                messages.error(request, 'Cannot delete category with child categories. Please delete or reassign child categories first.')
                return redirect('cms:category_management')
            
            # Soft delete by setting is_active to False
            category.is_active = False
            category.save()
            messages.success(request, 'Category deleted successfully!')
            return redirect('cms:category_management')
                
        except Exception as e:
            messages.error(request, f'Error deleting category: {str(e)}')
            return redirect('cms:category_management')
    
    # For GET request, show confirmation page
    context = {
        'category': category,
        'is_top_level': category.parent is None,
        'is_mid_level': category.parent is not None and category.parent.parent is None,
        'is_child_level': category.parent is not None and category.parent.parent is not None
    }
    return render(request, 'cms/categories/category_delete.html', context)


# Model Management Views
@login_required
@admin_required
def model_management(request):
    models = ProductModel.active_objects.all().order_by('name')
    
    paginator = Paginator(models, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
    }
    return render(request, 'cms/models/model_management.html', context)


@login_required
@admin_required
def model_create(request):
    """
    View for creating a new product model
    """
    if request.method == 'POST':
        form = ProductModelForm(request.POST)
        if form.is_valid():
            try:
                model = form.save()
                return redirect(
                    reverse('cms:model_management')
                )
            except Exception as e:
                form.add_error(None, str(e))
    else:
        form = ProductModelForm()
    
    return render(request, 'cms/models/model_form.html', {
        'form': form,
        'model': None
    })


@login_required
@admin_required
def model_edit(request, model_id):
    """
    View for editing an existing product model
    """
    try:
        model = ProductModel.objects.get(id=model_id)
        if request.method == 'POST':
            form = ProductModelForm(request.POST, instance=model)
            if form.is_valid():
                try:
                    updated_model = form.save()
                    return redirect(
                        reverse('cms:model_management')
                    )
                    
                except Exception as e:
                    form.add_error(None, str(e))
            
        else:
            form = ProductModelForm(instance=model)
        
        return render(request, 'cms/models/model_form.html', {
            'form': form,
            'model': model
        })
    except ProductModel.DoesNotExist:
        messages.error(request=request, message='Model not found.')
        return redirect(
            reverse("cms:model_management")
        )


@login_required
@admin_required
def model_delete(request, model_id):
    model = get_object_or_404(ProductModel, id=model_id)
    
    if request.method == 'POST':
        try:
            model.is_active = False
            model.save()
            return redirect(
                reverse('cms:model_management')
            )
            
        except Exception as e:
            messages.error(request=request, message=str(e))
            return redirect(
                reverse('cms:model_management')
            )


@login_required
@admin_required
def variant_option_create(request):
    if request.method == 'POST':
        try:
            variant_type_id = request.POST.get('variant_type')
            value = request.POST.get('value')
            
            if not variant_type_id or not value:
                messages.error(request=request, message='Please provide both variant type and value.')
                return redirect(
                    reverse("cms:variant_option_create")
                )
            
            variant_type = ProductVariantType.objects.get(id=variant_type_id)
            variant_option = ProductVariantOption.objects.create(
                variant_type=variant_type,
                value=value
            )
            
            return redirect(
                    reverse("cms:variant_option_create")
                )
        except ProductVariantType.DoesNotExist:
            messages.error(request=request, message="not found")
        except Exception as e:
            messages.error(request=request, message=str(e))


# User Management Views
@login_required
@admin_required
def user_management(request):
    users = User.objects.all()
    return render(request, 'cms/users/user_management.html', {'users': users})


@login_required
@admin_required
def user_create(request):
    if request.method == 'POST':
        form = UserForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:user_management')
            )
    else:
        form = UserForm()
    return render(request, 'cms/users/user_form.html', {'form': form, 'title': 'Create User'})

@login_required
@admin_required
def user_edit(request, pk):
    user = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        form = UserForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:user_management')
            )
    else:
        form = UserForm(instance=user)
    return render(request, 'cms/users/user_form.html', {'form': form, 'title': 'Edit User'})


@login_required
@admin_required
def user_delete(request, pk):
    user = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        user.delete()
        return redirect(
            reverse('cms:user_management')
        )
        
    return render(request, 'cms/users/user_confirm_delete.html', {'user': user})


# Order Management Views
@login_required
@admin_required
def order_management(request):
    per_page = request.GET.get('per_page', 10)
    status_filter = request.GET.get('current_status', 'completed')
    # Base queryset excluding closed and processing orders
    base_orders = Order.active_objects.all().order_by('-created_at')
    
    # Apply status filter if not 'all'
    # if status_filter != 'all':
    #     orders = base_orders.filter(current_status=status_filter)
    # else:
    #     orders = base_orders
    
    filter_set = OrderFilter(request.GET, queryset=base_orders)
    if filter_set.is_valid():
        orders = filter_set.qs
    else:
        orders = base_orders

    paginator = Paginator(orders, per_page)  # Show products per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Calculate counts for each status tab
    status_counts = {}
    for status_code, status_display in ORDER_STATUS_CHOICES:
        status_counts[status_code] = {
            'display': status_display,
            'count': base_orders.filter(current_status=status_code).count()
        }
    
    # Add 'all' tab count
    status_counts['all'] = {
        'display': 'All Orders',
        'count': base_orders.count()
    }

    context = {
        'page_obj': page_obj,
        'filter_set': filter_set,
        'per_page': per_page,
        'status_filter': status_filter,
        'status_counts': status_counts,
        'ORDER_STATUS_CHOICES': ORDER_STATUS_CHOICES,
    }
    return render(request, 'cms/orders/order_management.html', context)


@login_required
@admin_required
def generate_invoice(request, pk):
    order = get_object_or_404(Order, pk=pk)
    
    # Check if invoice already exists
    invoice, created = Invoice.objects.get_or_create(
        order=order,
        defaults={
            'invoice_number': f'INV-{order.order_id}',
            'total_amount': order.total_with_tax,
            'status': 'paid'
        }
    )
    
    if not created:
        # Update existing invoice
        invoice.total_amount = order.total_with_tax
        invoice.save()
    
    # Redirect to invoice view
    return redirect('cms:invoice_view', pk=invoice.pk)


@login_required
@admin_required
def order_view(request, pk):
    order = get_object_or_404(Order, pk=pk)
    try:
        transaction = Transaction.active_objects.get(order=order)
    except:
        transaction = None
    try:
        invoice = Invoice.active_objects.get(order=order)
    except:
        invoice = None

    if request.method == 'POST':
        form = OrderStatusForm(request.POST, instance=order)
        if form.is_valid():
            form.save()
            messages.success(request=request, message="Order updated")
            return redirect(
                reverse('cms:order_view', kwargs={'pk': order.pk})
            )
        else:
            messages.error(request=request, message=form.errors)
            return redirect(
                reverse('cms:order_view', kwargs={'pk': order.pk})
            )
        
    else:
        form = OrderStatusForm(instance=order)
        OrderItemStatusFormSet = modelformset_factory(
            OrderItem,
            form=OrderItemStatusInlineForm,
            extra=0
        )
        formset = OrderItemStatusFormSet(queryset=order.orderitem_set.all())
        mails = MailerMessage.objects.filter(app=str(order.order_id))
        order_items = order.orderitem_set.all().order_by('-created_at')
        order_item_count = order_items.count()
        context = {
            'order': order,
            'form': form,
            'transaction': transaction,
            'invoice': invoice,
            "mails": mails,
            "order_items": order_items,
            "formset": formset,
            "order_item_count": order_item_count
        }
        return render(request, 'cms/orders/order_detail.html', context)


@login_required
@admin_required
def refresh_carrier_info(request, pk):
    order = get_object_or_404(Order, pk=pk)
    if request.method == "POST":
        try:
            update_one_order_status(order_id=order.order_id)
            # async_task("orders.tasks.update_one_order_status", order_id=order.order_id)
            messages.success(request=request, message="Fetched")
            return redirect(
                reverse('cms:order_view', kwargs={'pk': order.pk}) + '?' + request.GET.urlencode()
            )
        except Exception as e:
            messages.error(request=request, message=str(e))
            return redirect(
                reverse('cms:order_view', kwargs={'pk': order.pk}) + '?' + request.GET.urlencode()
            )
    else:
        messages.error(request=request, message="Method not allowed")
        return redirect(
            reverse('cms:order_view', kwargs={'pk': order.pk}) + '?' + request.GET.urlencode()
        )


# Settings View
@login_required
@admin_required
def settings(request):
    if request.method == 'POST':
        form = SettingsForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:settings')
            )
    else:
        form = SettingsForm()
    return render(request, 'cms/general/settings.html', {'form': form})


@login_required
@admin_required
def product_dashboard(request):
    # Get basic stats
    total_products = Product.active_objects.count()
    total_categories = ProductCategory.active_objects.count()
    total_models = ProductModel.active_objects.count()
    total_brands = ProductBrand.active_objects.count()
    
    # Get recent products
    primary_image_queryset = ProductAttachment.active_objects.filter(is_primary=True)
    recent_products = Product.active_objects.prefetch_related(
        Prefetch('product_attachments', queryset=primary_image_queryset, to_attr='primary_images')
    ).order_by('-created_at').order_by('-created_at')[:5]
    
    
    # Get low stock products
    low_stock_products = Product.active_objects.filter(base_stock__lte=10)[:5]
    
    # Generate dummy data for product views
    from datetime import datetime, timedelta
    import random
    
    # Generate dates for last 7 days
    dates = [(datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(6, -1, -1)]
    # Generate random view counts between 10 and 100
    counts = [random.randint(10, 100) for _ in range(7)]
    
    # Format data for Chart.js
    view_data = {
        'dates': json.dumps(dates),
        'counts': json.dumps(counts)
    }
    
    context = {
        'total_products': total_products,
        'total_categories': total_categories,
        'total_models': total_models,
        'total_brands': total_brands,
        'recent_products': recent_products,
        'low_stock_products': low_stock_products,
        'view_data': view_data
    }
    
    return render(request, 'cms/products/product_dashboard.html', context)


@login_required
@admin_required
def order_dashboard(request):
    context = {
        'total_orders': Order.active_objects.count(),
        'pending_orders': Order.active_objects.filter(current_status='completed').count(),
        'completed_orders': Order.active_objects.filter(current_status='delivered').count(),
        'recent_orders': Order.active_objects.filter(current_status="completed").order_by('-created_at')[:5],
        'total_revenue': sum(order.total_price for order in Order.active_objects.filter(current_status='delivered')),
    }
    return render(request, 'cms/orders/order_dashboard.html', context)


# Invoice Management Views
@login_required
@admin_required
def invoice_management(request):
    invoices = Invoice.objects.all().order_by('-created_at')
    paginator = Paginator(invoices, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
    }
    return render(request, 'cms/invoices/invoice_management.html', context)


@login_required
@admin_required
def invoice_view(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    order_items = invoice.order.active_order_items()
    context = {
        'invoice': invoice,
        'order_items': order_items,
    }
    return render(request, 'cms/invoices/invoice_detail.html', context=context)


@login_required
@admin_required
def invoice_download(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    
    # Get order items for the invoice
    order_items = invoice.order.active_order_items()
    
    # Render the HTML template
    html_string = render_to_string('cms/invoices/invoice_pdf.html', {
        'invoice': invoice,
        'order_items': order_items,
    })
    
    # Create a WeasyPrint HTML object
    html = HTML(string=html_string, base_url=request.build_absolute_uri('/'))
    
    # Generate PDF
    pdf = html.write_pdf()
    
    # Create the response
    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="invoice_{invoice.id}.pdf"'
    
    return response


@login_required
@admin_required
def add_model(request):
    if request.method == 'POST':
        name = request.POST.get('model_name')
        if name:
            ProductModel.objects.create(name=name)
            return redirect(
                reverse('cms:product_form')
            )
            
        else:
            messages.error(request=request, message='Model name is required')
            redirect(request.path)
    

@login_required
@admin_required
def update_product_stock(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            form.save(is_from_product_form=True, update_fields=['base_stock'])
            messages.success(request=request, message="Stock updated")
            return redirect(request.path)
        else:
            messages.error(request, "Invalid stock value. Please correct the errors.")
            return redirect(request.path)
    else:
        return redirect(request.META.get("HTTP_REFERER", reverse("cms:product_management")))


@login_required
@admin_required
def update_product_price(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            form.save(is_from_product_form=True, update_fields=['price'])
            messages.success(request=request, message="Price updated")
            return redirect(request.path)
        else:
            messages.error(request, "Invalid price value. Please correct the errors.")
            return redirect(request.path)
    else:
        return redirect(request.META.get("HTTP_REFERER", reverse("cms:product_management")))


@login_required
@admin_required
def toggle_product_status(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    if request.method == 'POST':
        product.is_active = not product.is_active
        product.save()
        messages.success(request=request, message="Status updated")
        return redirect(request.path)
    else:
        return redirect(request.META.get("HTTP_REFERER", reverse("cms:product_management")))



@login_required
@require_POST
@admin_required
def delete_product_attachment(request, attachment_id):
    attachment = ProductAttachment.objects.get(id=attachment_id)
    product_id = attachment.product.id
    attachment.delete()
    messages.success(request=request, message="Attachment deleted")
    return redirect(
        reverse('cms:product_edit', kwargs={'product_id': product_id}) + '?' + request.GET.urlencode()
    )
    


@login_required
@require_POST
@admin_required
def upload_product_attachment(request, product_id):
    try:
        product = Product.objects.get(id=product_id)
        attachment = request.FILES.get('attachment')
        attachment_type = request.POST.get('attachment_type', 'image')
        is_primary = request.POST.get('is_primary', 'false').lower() == 'true'

        if not attachment:
            return JsonResponse({
                'success': False,
                'error': 'No file uploaded'
            })

        # Create the attachment
        product_attachment = ProductAttachment.objects.create(
            product=product,
            attachment=attachment,
            attachment_type=attachment_type,
            is_primary=is_primary
        )

        # If this is primary, update other attachments
        if is_primary:
            ProductAttachment.objects.filter(
                product=product,
                is_primary=True
            ).exclude(id=product_attachment.id).update(is_primary=False)

        return JsonResponse({
            'success': True,
            'message': 'Attachment uploaded successfully',
            'attachment': {
                'id': product_attachment.id,
                'url': product_attachment.attachment.url,
                'is_primary': product_attachment.is_primary,
                'attachment_type': product_attachment.attachment_type
            }
        })
    except Product.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Product not found'
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


@login_required
@admin_required
def set_primary_attachment(request, attachment_id):
    attachment = ProductAttachment.objects.get(id=attachment_id)
    product = attachment.product
    if request.method == 'POST':
        try:
            # Update all attachments of this product to set is_primary=False
            ProductAttachment.objects.filter(product=product).update(is_primary=False)
            
            # Set the selected attachment as primary
            attachment.is_primary = True
            attachment.save()
            messages.success(request=request, message="Set as primary")
            return JsonResponse({
                "success": True,
                "redirect_url": reverse('cms:product_edit', kwargs={'product_id': product.pk}) + '?' + request.GET.urlencode()
            })
        except ProductAttachment.DoesNotExist:
            messages.error(request=request, message="Not found")
            return JsonResponse({
                "success": False
            })
        except Exception as e:
            messages.error(request=request, message=str(e))
            return JsonResponse({
                "success": False
            })
    else:
        return JsonResponse({
            "success": False,
            "redirect_url": reverse('cms:product_edit', kwargs={'product_id': product.pk}) + '?' + request.GET.urlencode()
        })


@login_required
@admin_required
def variant_management(request):
    variants = ProductVariantOption.objects.select_related('variant_type').all()
    
    context = {
        'variants': variants,
        'title': 'Variant Management'
    }
    return render(request, 'cms/varients/variant_management.html', context)


@login_required
@admin_required
def variant_create(request):
    """
    View for creating a new variant.
    """
    if request.method == 'POST':
        form = ProductVariantOptionForm(request.POST)
        if form.is_valid():
            variant = form.save()
            return redirect(
                reverse('cms:variant_management')
            )
    else:
        form = ProductVariantOptionForm()
        context = {
            'title': 'Create Variant',
            'form': form
        }
    return render(request, 'cms/varients/variant_form.html', context)


@login_required
@admin_required
def variant_edit(request, variant_id):
    variant = get_object_or_404(ProductVariantOption, id=variant_id)
    
    if request.method == 'POST':
        form = ProductVariantOptionForm(request.POST, instance=variant)
        if form.is_valid():
            variant = form.save()
            messages.success(request=request, message="ProductVariantOption updated")
            return redirect(
                reverse('cms:variant_management')
            )
    else:
        form = ProductVariantOptionForm(instance=variant)
    
    variant_types = ProductVariantType.active_objects.all()
    context = {
        'form': form,
        'variant': variant,
        'variant_types': variant_types,
        'title': 'Edit Variant'
    }
    return render(request, 'cms/varients/variant_form.html', context)


@login_required
@admin_required
def variant_delete(request, variant_id):
    variant = get_object_or_404(ProductVariantOption, id=variant_id)
    
    try:
        variant.delete()
        return redirect(
            reverse('cms:variant_management')
        )
        
    except Exception as e:
        messages.error(request=request, message=str(e))
        return redirect(request.path)


@login_required
@admin_required
def variant_type_create(request):
    """
    View for creating a new variant type.
    """
    if request.method == 'POST':
        form = ProductVariantTypeForm(request.POST)
        if form.is_valid():
            variant_type = form.save()
            messages.success(request=request, message="variant type created")
            return redirect(
                reverse('cms:variant_type_management')
            )
    else:
        form = ProductVariantTypeForm()
    context = {
        'title': 'Create Variant Type',
        'variant_type': None,  # For form initial values
        'form': form
    }
    return render(request, 'cms/varients/variant_type_form.html', context)


@login_required
@admin_required
def variant_type_management(request):
    """
    View for managing variant types.
    """
    variant_types = ProductVariantType.objects.annotate(
        options_count=Count('productvariantoption')
    ).all()
    
    context = {
        'variant_types': variant_types,
        'title': 'Variant Type Management'
    }
    return render(request, 'cms/varients/variant_type_management.html', context)


@login_required
@admin_required
def variant_type_edit(request, type_id):
    """
    View for editing a variant type.
    """
    variant_type = get_object_or_404(ProductVariantType, id=type_id)
    
    if request.method == 'POST':
        form = ProductVariantTypeForm(request.POST, instance=variant_type)
        if form.is_valid():
            variant_type = form.save()
            messages.success(request=request, message="variant type edited")
            return redirect(
                reverse('cms:variant_type_management')
            )
    else:
        form = ProductVariantTypeForm(instance=variant_type)
    
    context = {
        'title': 'Edit Variant Type',
        'variant_type': variant_type,
        'form': form
    }
    return render(request, 'cms/varients/variant_type_form.html', context)


@login_required
@admin_required
def variant_type_delete(request, type_id):
    """
    View for deleting a variant type.
    """
    variant_type = get_object_or_404(ProductVariantType, id=type_id)
    
    try:
        name = variant_type.name
        variant_type.delete()
        return redirect(
            reverse('cms:variant_type_management')
        )
        
    except Exception as e:
        messages.error(request=request, message=str(e))
        return redirect(request.path)


@login_required
@admin_required
def discount_management(request):
    discounts = Discount.objects.all().order_by('-created_at')
    context = {
        'discounts': discounts
    }
    return render(request, 'cms/discounts/discount_management.html', context)


@login_required
@admin_required
def discount_create(request):
    if request.method == 'POST':
        form = DiscountForm(request.POST)
        if form.is_valid():
            discount = form.save()
            return redirect(
                reverse('cms:discount_management')
            )
        
    else:
        form = DiscountForm()
    
    context = {
        'title': 'Create Discount',
        'form': form
    }
    return render(request, 'cms/discounts/discount_form.html', context)


@login_required
@admin_required
def discount_edit(request, pk):
    discount = get_object_or_404(Discount, pk=pk)
    
    if request.method == 'POST':
        form = DiscountForm(request.POST, instance=discount)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:discount_management')
            )
            
        
    else:
        form = DiscountForm(instance=discount)
    
    context = {
        'title': 'Edit Discount',
        'form': form,
        'discount': discount
    }
    return render(request, 'cms/discounts/discount_form.html', context)


@login_required
@admin_required
def discount_delete(request, pk):
    discount = get_object_or_404(Discount, pk=pk)
    
    if request.method == 'POST':
        discount.delete()
        return redirect(
            reverse('cms:discount_management')
        )
    
    context = {
        'discount': discount
    }
    return render(request, 'cms/discounts/discount_delete.html', context)


@login_required
@admin_required
def banner_management(request):
    banners = Banner.active_objects.all().order_by('-created_at')
    return render(request, 'cms/banners/banner_management.html', {'banners': banners})


@login_required
@admin_required
def banner_create(request):
    if request.method == 'POST':
        form = BannerForm(request.POST, request.FILES)
        if form.is_valid():
            banner = form.save()
            return redirect(
                reverse('cms:banner_management')
            )
    else:
        form = BannerForm()
    context = {
        'form': form,
    }
    
    return render(request, 'cms/banners/banner_form.html', context=context)


@login_required
@admin_required
def banner_edit(request, banner_id):
    banner = get_object_or_404(Banner, id=banner_id)
    
    if request.method == 'POST':
        form = BannerForm(request.POST, request.FILES, instance=banner)
        if form.is_valid():
            banner = form.save()
            return redirect(
                reverse('cms:banner_management')
            )
        
    else:
        form = BannerForm(instance=banner)
    context = {
        'form': form,
        'banner': banner
    }
    return render(request, 'cms/banners/banner_form.html', context)


@login_required
@admin_required
def banner_delete(request, banner_id):
    if request.method == 'POST':
        try:
            banner = get_object_or_404(Banner, id=banner_id)
            banner.delete()
            return redirect(
                reverse('cms:banner_management')
            )
            
                
        except Exception as e:
            messages.error(request=request, message=str(e))
            
            return redirect(request.path)
    
    return redirect('cms:banner_management')


@login_required
@admin_required
def common_points_management(request):
    common_points = ProductCommonData.active_objects.all()
    return render(request, 'cms/common_points/management.html', {
        'common_points': common_points
    })


@login_required
@admin_required
def common_point_create(request):
    if request.method == 'POST':
        form = CommonPointForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:common_points_management')
            )
    else:
        form = CommonPointForm()
    
    return render(request, 'cms/common_points/form.html', {
        'form': form,
        'title': 'Create Common Point'
    })


@login_required
@admin_required
def common_point_edit(request, pk):
    common_point = get_object_or_404(ProductCommonData, pk=pk)
    
    if request.method == 'POST':
        form = CommonPointForm(request.POST, request.FILES, instance=common_point)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:common_points_management')
            )
    else:
        form = CommonPointForm(instance=common_point)
    
    return render(request, 'cms/common_points/form.html', {
        'form': form,
        'title': 'Edit Common Point',
        'common_point': common_point
    })


@login_required
@admin_required
def common_point_delete(request, pk):
    common_point = get_object_or_404(ProductCommonData, pk=pk)
    
    if request.method == 'POST':
        common_point.delete()
        return redirect(
            reverse('cms:common_points_management')
        )
    
    return render(request, 'cms/common_points/delete.html', {
        'common_point': common_point
    })


@login_required
@admin_required
def return_policy_management(request):
    return_policies = ProductReturnPolicy.active_objects.all()
    return render(request, 'cms/return_policies/management.html', {
        'return_policies': return_policies
    })


@login_required
@admin_required
def return_policy_create(request):
    if request.method == 'POST':
        form = ReturnPolicyForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:return_policy_management')
            )
    else:
        form = ReturnPolicyForm()
    
    return render(request, 'cms/return_policies/form.html', {
        'form': form,
        'title': 'Create Return Policy'
    })


@login_required
@admin_required
def return_policy_edit(request, pk):
    return_policy = get_object_or_404(ProductReturnPolicy, pk=pk)
    
    if request.method == 'POST':
        form = ReturnPolicyForm(request.POST, instance=return_policy)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:return_policy_management')
            )
    else:
        form = ReturnPolicyForm(instance=return_policy)
    
    return render(request, 'cms/return_policies/form.html', {
        'form': form,
        'title': 'Edit Return Policy',
        'return_policy': return_policy
    })


@login_required
@admin_required
def return_policy_delete(request, pk):
    return_policy = get_object_or_404(ProductReturnPolicy, pk=pk)
    
    if request.method == 'POST':
        return_policy.delete()
        return redirect(
            reverse('cms:return_policy_management')
        )
    
    return render(request, 'cms/return_policies/delete.html', {
        'return_policy': return_policy
    })


@login_required
@admin_required
def return_window_management(request):
    return_policies = ReturnReplacement.active_objects.filter(is_return_request=True)
    return render(request, 'cms/return_windows/return_management.html', {
        'return_policies': return_policies,
        'window_type': 'return'
    })


@login_required
@admin_required
def replace_window_management(request):
    return_policies = ReturnReplacement.active_objects.filter(is_replacement_request=True)
    return render(request, 'cms/return_windows/return_management.html', {
        'return_policies': return_policies,
        'window_type': 'replace'
    })


@login_required
@admin_required
def return_window_edit(request, pk):
    return_replacement = get_object_or_404(ReturnReplacement, pk=pk)
    
    if request.method == 'POST':
        form = ReturnReplacementForm(request.POST, instance=return_replacement)
        if form.is_valid():
            form.save()
            order_item = return_replacement.order_item
            if return_replacement.is_approved:
                order_item.status = "return_approved"
                order_item.save()
            else:
                order_item.status = "return_rejected"
                order_item.save()
            
            return redirect(
                reverse('cms:return_window_management')
            )
    else:
        form = ReturnReplacementForm(instance=return_replacement)
    
    return render(request, 'cms/return_windows/return_form.html', {
        'form': form,
        'title': 'Edit Return Window',
        'return_replacement': return_replacement,
        'window_type': 'return'
    })


@login_required
@admin_required
def replace_window_edit(request, pk):
    return_replacement = get_object_or_404(ReturnReplacement, pk=pk)
    
    if request.method == 'POST':
        form = ReturnReplacementForm(request.POST, instance=return_replacement)
        if form.is_valid():
            form.save()
            order_item = return_replacement.order_item
            if return_replacement.is_approved:
                order_item.status = "replacement_approved"
                order_item.save()
            else:
                order_item.status = "replacement_rejected"
                order_item.save()

            return redirect(
                reverse('cms:replace_window_management')
            )
    else:
        form = ReturnReplacementForm(instance=return_replacement)
    
    return render(request, 'cms/return_windows/return_form.html', {
        'form': form,
        'title': 'Edit Replace Window',
        'return_replacement': return_replacement,
        'window_type': 'replace'
    })


@admin_required
def cart_dashboard(request):
    """Cart overview dashboard showing statistics and trends."""
    # Calculate average cart value from cart items
    average_cart_value = Cart.objects.filter(
        is_active=True
    ).annotate(
        cart_total=Coalesce(
            Sum(F('cartitem__quantity') * F('cartitem__product__price'), output_field=FloatField()),
            0.0
        )
    ).aggregate(avg=Avg('cart_total'))['avg'] or 0

    context = {
        'title': 'Cart Dashboard',
        'active_page': 'cart_dashboard',
        'total_carts': Cart.objects.count(),
        'active_carts': Cart.objects.filter(is_active=True).count(),
        'abandoned_carts': Cart.objects.filter(
            is_active=True,
            updated_at__lt=timezone.now() - timezone.timedelta(hours=24)
        ).count(),
        'total_items': CartItem.objects.count(),
        'average_cart_value': average_cart_value,
    }
    return render(request, 'cms/cart/dashboard.html', context)


@admin_required
def cart_management(request):
    """Manage all carts in the system."""
    carts = Cart.objects.all().order_by('-created_at')
    context = {
        'title': 'Cart Management',
        'active_page': 'cart_management',
        'carts': carts,
    }
    return render(request, 'cms/cart/management.html', context)


@admin_required
def cart_item_management(request):
    """Manage all cart items in the system."""
    items = CartItem.objects.all().order_by('-created_at')
    context = {
        'title': 'Cart Item Management',
        'active_page': 'cart_item_management',
        'items': items,
    }
    return render(request, 'cms/cart/items.html', context)


@admin_required
def cart_view(request, cart_id):
    """View details of a specific cart."""
    cart = get_object_or_404(Cart, id=cart_id)
    context = {
        'title': f'Cart #{cart.id}',
        'active_page': 'cart_management',
        'cart': cart,
    }
    return render(request, 'cms/cart/view.html', context)


@admin_required
def cart_delete(request, cart_id):
    """Delete a specific cart."""
    cart = get_object_or_404(Cart, id=cart_id)
    if request.method == 'POST':
        cart.delete()
        return redirect(
            reverse('cms:cart_management')
        )
        
    context = {
        'title': 'Delete Cart',
        'active_page': 'cart_management',
        'cart': cart,
    }
    return render(request, 'cms/cart/delete.html', context)


@admin_required
def cart_item_delete(request, item_id):
    """Delete a specific cart item."""
    item = get_object_or_404(CartItem, id=item_id)
    if request.method == 'POST':
        item.delete()
        return redirect(
            reverse('cms:cart_item_management')
        )
        
    context = {
        'title': 'Delete Cart Item',
        'active_page': 'cart_item_management',
        'item': item,
    }
    return render(request, 'cms/cart/items/delete.html', context)


def get_category_path(category):
    """Helper function to get the full path of a category"""
    path = [category.name]
    current = category
    
    while current.parent:
        current = current.parent
        path.append(current.name)
    
    return ' > '.join(reversed(path))


@login_required
def specifications_management(request):
    specifications = ProductSpecificationValue.objects.all()
    return render(request, 'cms/specifications/management.html', {
        'specifications': specifications,
        'title': 'Specifications Management'
    })


@login_required
def specification_create(request):
    if request.method == 'POST':
        form = SpecificationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:specifications_management')
            )
    else:
        form = SpecificationForm()
    
    return render(request, 'cms/specifications/form.html', {
        'form': form,
        'title': 'Create Specification'
    })


@login_required
def specification_edit(request, pk):
    specification = get_object_or_404(ProductSpecificationValue, pk=pk)
    if request.method == 'POST':
        form = SpecificationForm(request.POST, instance=specification)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:specifications_management')
            )
    else:
        form = SpecificationForm(instance=specification)
    
    return render(request, 'cms/specifications/form.html', {
        'form': form,
        'specification': specification,
        'title': 'Edit Specification'
    })


@login_required
def specification_delete(request, pk):
    specification = get_object_or_404(ProductSpecificationValue, pk=pk)
    if request.method == 'POST':
        specification.delete()
        return redirect(
            reverse('cms:specifications_management')
        )
    
    return render(request, 'cms/specifications/delete.html', {
        'specification': specification,
        'title': 'Delete Specification'
    })


@login_required
@admin_required
def brand_management(request):
    brands = ProductBrand.active_objects.all().order_by('name')

    filter_set = ProductBrandFilter(request.GET, queryset=brands)
    if filter_set.is_valid():
        brands = filter_set.qs
    
    paginator = Paginator(brands, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'title': 'Brands Management',
        'page_obj': page_obj,
        'filter_set': filter_set,
    }
    return render(request, 'cms/brands/brand_management.html', context)


@login_required
@admin_required
def brand_create(request):
    if request.method == 'POST':
        form = ProductBrandForm(request.POST, request.FILES)
        if form.is_valid():
            brand = form.save()
            return redirect(
                reverse('cms:brand_edit', kwargs={'brand_id': form.instance.pk}) + '?' + request.GET.urlencode()
            )
        
    else:
        form = ProductBrandForm()
    
    context = {
        'form': form,
        'title': 'Create Brand'
    }
    return render(request, 'cms/brands/brand_form.html', context)


@login_required
@admin_required
def brand_edit(request, brand_id):
    """
    View for editing an existing product brand
    """
    brand = ProductBrand.active_objects.get(id=brand_id)
    if request.method == 'POST':
        form = ProductBrandForm(request.POST, request.FILES, instance=brand)
        if form.is_valid():
            updated_model = form.save()
            return redirect(
                reverse('cms:brand_management')
            )
    else:
        form = ProductBrandForm(instance=brand)
    
    return render(request, 'cms/brands/brand_form.html', {
        'form': form,
        'brand': brand
    })


@login_required
@admin_required
def brand_delete(request, brand_id):
    brand = get_object_or_404(ProductBrand, id=brand_id)
    
    if request.method == 'POST':
        brand.is_active = False
        brand.save()
        return redirect(
            reverse('cms:brand_management')
        )
    
    return redirect(request.path)


@login_required
@admin_required
def invoice_preview(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    order_items = invoice.order.active_order_items()

    return render(request, 'cms/invoices/invoice_pdf.html', {
        'invoice': invoice,
        'order_items': order_items,
    })


@login_required
@admin_required
def order_item_management(request):
    per_page = request.GET.get('per_page', 10)

    orders = OrderItem.active_objects.all().order_by('-created_at')
    filter_set = OrderItemFilter(request.GET, queryset=orders)
    if filter_set.is_valid():
        orders = filter_set.qs

    paginator = Paginator(orders, per_page)  # Show products per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    order_item_status_form = OrderItemStatusInlineForm()

    context = {
        'page_obj': page_obj,
        'filter_set': filter_set,
        'per_page': per_page,
        'order_item_status_form': order_item_status_form,
    }
    return render(request, 'cms/order_items/order_item_management.html', context)


@login_required
@admin_required
def order_item_view(request, pk):
    order_item = get_object_or_404(OrderItem, pk=pk)
    
    return render(request, 'cms/order_items/order_item_detail.html', {'order_item': order_item})


@login_required
@admin_required
def order_item_update_status(request, pk):
    order_item = get_object_or_404(OrderItem, pk=pk)
    if request.method == 'POST':
        form = OrderItemStatusForm(request.POST)
        if form.is_valid():
            order_item.status = form.cleaned_data['status']
            order_item.save()
            return redirect(
                reverse('cms:order_item_management')
            )
    else:
        form = OrderItemStatusForm(instance=order_item)
    context = {
        'order_item': order_item,
        'form': form
    }
    return render(request, 'cms/order_items/order_item_status_update.html', context)


@login_required
@admin_required
def user_view(request, pk):
    try:
        user = User.objects.get(pk=pk)
        context = {
            'user': user,
        }
        return render(request, 'cms/users/user_detail.html', context)
    except User.DoesNotExist:
        messages.error(request, 'User not found.')
        return redirect('cms:user_management')


@login_required
@admin_required
def model_view(request, model_id):
    try:
        model = ProductModel.objects.get(id=model_id)
        related_products = Product.objects.filter(model_name=model)
        # Collect all unique variant types used by related products
        variant_types = set()
        for product in related_products:
            for option in product.variant_options.all():
                variant_types.add(option.variant_type)
        variant_types = list(variant_types)
        return render(request, 'cms/models/model_detail.html', {
            'model': model,
            'related_products': related_products,
            'variant_types': variant_types,
        })
    except ProductModel.DoesNotExist:
        messages.error(request, 'Model not found.')
        return redirect('cms:model_management')


@login_required
@admin_required
def product_view(request, product_id):
    from products.models import Product, ProductAttachment
    from orders.models import OrderItem
    from ratings.models import ProductReview
    from django.db.models import Sum, F, FloatField, Avg
    product = get_object_or_404(Product, id=product_id)
    # Prefetch images
    primary_image_queryset = ProductAttachment.objects.filter(is_primary=True)
    product.primary_images = list(primary_image_queryset.filter(product=product))
    # Total revenue
    total_revenue = product.orderitem_set.aggregate(
        total=Sum(F('price') * F('quantity'), output_field=FloatField())
    )["total"] or 0
    # Average rating (approved reviews only)
    avg_rating = product.productreview_set.filter(is_approved=True).aggregate(
        avg=Avg('rating')
    )["avg"] or 0
    context = {
        'product': product,
        'total_revenue': total_revenue,
        'avg_rating': avg_rating,
    }
    return render(request, 'cms/products/product_view.html', context)


# Country Management Views
@login_required
@admin_required
def country_management(request):
    countries = Country.objects.all().order_by('name')
    return render(request, 'cms/countries/country_management.html', {'countries': countries})


@login_required
@admin_required
def country_create(request):
    if request.method == 'POST':
        form = CountryForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:country_management')
            )
        
    else:
        form = CountryForm()
    return render(request, 'cms/countries/country_form.html', {'form': form, 'title': 'Create Country'})


@login_required
@admin_required
def country_edit(request, pk):
    country = get_object_or_404(Country, pk=pk)

    if request.method == 'POST':
        form = CountryForm(request.POST, instance=country)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:country_management')
            )
        
    else:
        form = CountryForm(instance=country)
    return render(request, 'cms/countries/country_form.html', {'form': form, 'title': 'Edit Country', 'country': country})


@login_required
@admin_required
def country_delete(request, pk):
    country = get_object_or_404(Country, pk=pk)
    if request.method == 'POST':
        country.delete()
        return redirect(
            reverse('cms:country_management')
        )
        
    return render(request, 'cms/countries/country_delete.html', {'country': country})


# Region Management Views
@login_required
@admin_required
def region_management(request):
    regions = Region.objects.all().order_by('name')
    filter_set = RegionFilter(request.GET, queryset=regions)
    if filter_set.is_valid():
        regions = filter_set.qs
    
    context = {
        'regions': regions,
        'filter_set': filter_set,
    }
    return render(request, 'cms/regions/region_management.html', context)


@login_required
@admin_required
def region_create(request):
    if request.method == 'POST':
        form = RegionForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:region_management')
            )
    else:
        form = RegionForm()
    return render(request, 'cms/regions/region_form.html', {'form': form, 'title': 'Create Region'})


@login_required
@admin_required
def region_edit(request, pk):
    region = get_object_or_404(Region, pk=pk)
    if request.method == 'POST':
        form = RegionForm(request.POST, instance=region)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:region_management')
            )
    else:
        form = RegionForm(instance=region)
    return render(request, 'cms/regions/region_form.html', {'form': form, 'title': 'Edit Region', 'region': region})


@login_required
@admin_required
def region_delete(request, pk):
    region = get_object_or_404(Region, pk=pk)
    if request.method == 'POST':
        region.delete()
        return redirect(
            reverse('cms:region_management')
        )
        
    return render(request, 'cms/regions/region_delete.html', {'region': region})


@login_required
@admin_required
def review_management(request):
    reviews = ProductReview.objects.all().order_by('-created_at')
    filter_set = ProductReviewFilter(request.GET, queryset=reviews)
    if filter_set.is_valid():
        reviews = filter_set.qs
    return render(request, 'cms/review-rating/review_management.html', {'reviews': reviews, 'filter_set': filter_set})


@login_required
@admin_required
def review_edit(request, pk):
    review = get_object_or_404(ProductReview, pk=pk)
    if request.method == 'POST':
        form = ProductReviewForm(request.POST, instance=review)
        if form.is_valid():
            form.save()
            messages.success(request, 'Review updated successfully.')
            return redirect('cms:review_management')
    else:
        form = ProductReviewForm(instance=review)
    
    return render(request, 'cms/review-rating/review_edit.html', {
        'form': form,
        'review': review
    })


@login_required
@admin_required
def review_delete(request, pk):
    review = get_object_or_404(ProductReview, pk=pk)
    if request.method == 'POST':
        review.delete()
        messages.success(request, 'Review deleted successfully.')
        return redirect('cms:review_management')
    
    return render(request, 'cms/review-rating/review_confirm_delete.html', {
        'review': review
    })


def get_category_tree(request):
    categories = ProductCategory.objects.all()

    def to_node(cat):
        return {
            "id": str(cat.id),
            "parent": str(cat.parent.id) if cat.parent else "#",
            "text": cat.name,
            "icon": "fa fa-folder",
            "state": {"opened": False, "selected": False, "disabled": False},
        }

    data = [to_node(cat) for cat in categories]
    return JsonResponse(data, safe=False)


# Homepage Section Management Views
@login_required
def homepage_section_management(request):
    sections = HomepageSection.objects.all().order_by('ordering')
    context = {
        'sections': sections,
        'title': 'Homepage Sections',
        'serializer_choices': HomepageSection.SERIALIZER_MAP,
    }
    return render(request, 'cms/homepage_section/management.html', context)

@login_required
def homepage_section_create(request):
    if request.method == 'POST':
        form = HomepageSectionForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:homepage_section_management')
            )
    else:
        form = HomepageSectionForm()
    context = {
        'form': form,
        'title': 'Create Homepage Section',
    }
    return render(request, 'cms/homepage_section/form.html', context)

@login_required
def homepage_section_edit(request, pk):
    section = get_object_or_404(HomepageSection, pk=pk)
    
    if request.method == 'POST':
        form = HomepageSectionForm(request.POST, instance=section)
        if form.is_valid():
            form.save()
            return redirect(
                reverse('cms:homepage_section_management')
            )
    else:
        form = HomepageSectionForm(instance=section)
        
    context = {
        'form': form,
        'section': section,
        'title': 'Edit Homepage Section',
        'serializer_choices': HomepageSection.SERIALIZER_MAP,
        'content_types': ContentType.objects.all(),
    }
    return render(request, 'cms/homepage_section/form.html', context)


@login_required
def homepage_section_delete(request, pk):
    section = get_object_or_404(HomepageSection, pk=pk)
    
    if request.method == 'POST':
        try:
            section.delete()
            messages.success(request, 'Homepage section deleted successfully.')
        except Exception as e:
            messages.error(request, f'Error deleting homepage section: {str(e)}')
        return redirect('cms:homepage_section_management')
    
    context = {
        'section': section,
        'title': 'Delete Homepage Section',
    }
    return render(request, 'cms/homepage_section/delete.html', context)


@login_required
@admin_required
def homepage_section_view(request, pk):
    section = get_object_or_404(HomepageSection, pk=pk)
    
    # Get the model class from content type
    model_class = section.content_type.model_class()
    
    # Start with base queryset
    queryset = model_class.objects.all()
    
    # Apply filters if filter_config exists
    if section.filter_config:
        try:
            # Get the filter group
            filter_group = section.filter_config
            
            # Build the query
            filter_engine = FilterEngine(filter_group=filter_group)
            queryset = filter_engine.apply_to_queryset(queryset=queryset)
            
        except Exception as e:
            messages.error(request, f'Error applying filters: {str(e)}')
    
    # Apply ordering if specified
    if section.order_by:
        queryset = queryset.order_by(section.order_by)
    
    # Apply limit if specified
    if section.limit:
        queryset = queryset[:section.limit]
    
    # Get serializer class
    serializer_class = import_serializer_from_path(section.serializer_class)
    
    # Serialize the data
    serializer = serializer_class(queryset, many=True, context={"request": request})
    
    context = {
        'section': section,
        'items': serializer.data,
        'title': section.title,
    }
    
    return render(request, 'cms/homepage_section/view.html', context)


@login_required
def homepage_section_reorder(request):
    if request.method == 'POST':
        try:
            order_data = json.loads(request.body)
            for item in order_data:
                section = HomepageSection.objects.get(pk=item['id'])
                section.ordering = item['order']
                section.save()
            return redirect(request.path)
        except Exception as e:
            messages.error(request=request, message=str(e))
            return redirect(request.path)
    return redirect(redirect.path)


@login_required
@admin_required
@require_POST
def update_single_order_item_status(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    # Create a formset class
    OrderItemStatusFormSet = modelformset_factory(
        OrderItem, 
        form=OrderItemStatusInlineForm,
        extra=0
    )

    # Bind formset with POST data
    formset = OrderItemStatusFormSet(request.POST, queryset=OrderItem.active_objects.filter(order=order))
    delete_history_id = request.POST.get('delete_history_id')
    if delete_history_id:
        history = get_object_or_404(OrderItemStatusHistory, pk=delete_history_id)
        order_item = history.order_item
        history.delete()
        messages.success(request, "Status deleted successfully.")
        
        selected_statuses = order_item.order_item_status_histories.order_by('-created_at').values_list('status', flat=True)
        order_item_label = {label: value for value, label in ORDER_ITEM_CHOICES}
        normalized_statuses = [order_item_label.get(status) for status in selected_statuses]

        for status in normalized_statuses:
            order_item.status = status
            order_item.save()
            if status == "restocked":
                order_item.release_stock()
            if status == "cancel_approved":
                calculate_order_amount(order_item.order)
            
            # Send emails for specific statuses
            if status == "cancelled_by_seller":
                send_order_items_cancelled_by_seller_email(order=order, order_item=order_item)
            if status == "cancel_approved":
                send_order_cancellation_request_accepted_email(order=order, order_item=order_item)
            if status == "cancel_rejected":
                send_order_cancellation_request_rejected_email(order=order, order_item=order_item)
            if status == "return_approved":
                send_order_item_return_request_accepted_email(order=order, order_item=order_item)
            if status == "return_rejected":
                send_order_item_return_request_rejected_email(order=order, order_item=order_item)
            
            # Update order current status for delivery statuses
            if status in ["completed", "confirmed", "shipped", "arrived" "out_for_delivery", "delivered"]:
                order.current_status = status
                order.save()
            
            messages.success(request=request, message=f"Status updated")
            return redirect(
                reverse('cms:order_view', kwargs={'pk': order.pk})
            )
    else:
        if formset.is_valid():
            for form in formset:
                order_item = form.instance
                # Access cleaned_data for statuses
                common_statuses = form.cleaned_data.get("common_statuses") or []
                additional_statuses = form.cleaned_data.get("additional_statuses") or []
                user_side_statuses = form.cleaned_data.get("user_side_statuses") or []
                selected_statuses = common_statuses + additional_statuses + user_side_statuses
                if selected_statuses:
                    new_status = selected_statuses[-1]
                    if new_status in dict(ORDER_ITEM_CHOICES):
                        
                        # Run business logic for all selected statuses
                        for status in selected_statuses:
                            order_item.status = status
                            order_item.save()
                            if status == "restocked":
                                order_item.release_stock()
                            if status == "cancel_approved":
                                calculate_order_amount(order_item.order)
                            
                            # Send emails for specific statuses
                            if status == "cancelled_by_seller":
                                order_item.release_stock()
                                send_order_items_cancelled_by_seller_email(order=order, order_item=order_item)
                            if status == "cancel_approved":
                                send_order_cancellation_request_accepted_email(order=order, order_item=order_item)
                            if status == "cancel_rejected":
                                send_order_cancellation_request_rejected_email(order=order, order_item=order_item)
                            if status == "return_approved":
                                send_order_item_return_request_accepted_email(order=order, order_item=order_item)
                            if status == "return_rejected":
                                send_order_item_return_request_rejected_email(order=order, order_item=order_item)
                            
                            # Update order current status for delivery statuses
                            if status in ["completed", "confirmed", "shipped", "arrived", "out_for_delivery", "delivered"]:
                                order.current_status = status
                                order.save()
                else:
                    continue
            
            order_items = order.orderitem_set.all()
            if order_items and all(item.status == "cancelled_by_seller" for item in order_items):
                order.current_status = "cancelled_by_seller"
                order.save()

            if order.current_status == "confirmed":
                send_order_confirmation_email(order=order)
                
            if order.current_status == "shipped":
                send_order_shipped_email(order=order)

            messages.success(request=request, message=f"Status updated")
            return redirect(
                reverse('cms:order_view', kwargs={'pk': order.pk})
            )
        else:
            messages.error(request=request, message=formset.errors)
            return redirect(
                reverse('cms:order_view', kwargs={'pk': order.pk})
            )


@login_required
@admin_required
@require_POST
def send_mail_queue_email(request, pk):
    mail = get_object_or_404(MailerMessage, pk=pk)
    order = get_object_or_404(Order, order_id=mail.app)
    try:
        mail._send()
        messages.success(request=request, message="Email sent successfully")
    except Exception as e:
        messages.error(request=request, message=f"Failed to send email: {str(e)}")
    
    return redirect(
        reverse('cms:order_view', kwargs={'pk': order.pk})
    )


@login_required
@admin_required
def export_products_to_excel(request):
    # Create a workbook and sheet
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Products"

    # Write headers
    headers = [
        "id", 
        "title", 
        "description", 
        "link", 
        "image_link", 
        "additional_image_link",
        "availability", 
        "condition", 
        "price",
        "brand",
    ]
    sheet.append(headers)

    # Write product rows
    products = (
        Product.active_objects
        .select_related("brand")
        .prefetch_related("product_attachments")
    )
    for product in products:
        attachments = list(product.product_attachments.all())
        primary_attachment = next((att for att in attachments if att.is_primary), None)
        additional_image_links = ",".join(
            att.attachment.url for att in attachments if not att.is_primary and att.attachment
        )
        sheet.append([
            product.sku,
            product.name,
            (product.meta_description or "")[:5000],
            f"https://www.adarccomputer.com/product/{product.slug}/",
            primary_attachment.attachment.url if primary_attachment else "",
            additional_image_links,
            "in_stock" if (product.base_stock or 0) > 0 else "out_of_stock",
            "new",
            f"{str(product.get_current_price())} AED",
            product.brand.name if product.brand else "Generic",
        ])

    # Create HTTP response with Excel file
    response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = 'attachment; filename="products.xlsx"'
    workbook.save(response)

    return response


def preview_seller_order_notification_email(request, order_id):
    order = Order.active_objects.get(order_id=order_id)
    context = {
        'order': order,
        'order_items': order.active_order_items(),
        'company_name': "Your Company Name",
        'company_contact': "Your Company Contact Information",
        'seller_order_link': reverse("cms:order_view", kwargs={"pk": order.pk})
    }

    return render(request=request, template_name="emails/seller_order_notification.html", context=context)


def preview_order_recevied_email(request, order_id):
    order = Order.active_objects.get(order_id=order_id)
    context = {
        'order': order,
        'order_items': order.active_order_items(),
        'company_name': "Your Company Name",
        'company_contact': "Your Company Contact Information",
        "user_account_link": f"{SETTINGS.FRONTEND_URL}/my-account/my-orders"
    }

    return render(request=request, template_name="emails/order_completed.html", context=context)


def preview_order_confirmation_email(request, order_id):
    order = Order.active_objects.get(order_id=order_id)
    context = {
        'order': order,
        'order_items': order.active_order_items(),
        'company_name': "Your Company Name",
        'company_contact': "Your Company Contact Information",
        "user_order_page": f"{SETTINGS.FRONTEND_URL}/my-account/my-orders"
    }

    return render(request=request, template_name="emails/order_confirmation.html", context=context)


def preview_order_shipped_email(request, order_id):
    order = Order.active_objects.get(order_id=order_id)
    context = {
        'order': order,
        'order_items': order.active_order_items(),
        'company_name': "Your Company Name",
        'company_contact': "Your Company Contact Information",
        "user_order_page": f"{SETTINGS.FRONTEND_URL}/my-account/my-orders"
    }

    return render(request=request, template_name="emails/order_shipped.html", context=context)


def preview_order_items_cancelled_by_seller_email(request, order_id):
    order = Order.active_objects.get(order_id=order_id)
    context = {
        'order': order,
        'order_items': order.cancelled_by_seller_order_items(),
        'company_name': "Your Company Name",
        'company_contact': "Your Company Contact Information",
    }

    return render(request=request, template_name="emails/order_items_cancelled_by_seller.html", context=context)


def generate_merchant_feed(request):
    # Create the HttpResponse object with CSV header
    response = HttpResponse(
        content_type='text/csv',
        headers={'Content-Disposition': 'attachment; filename="merchant_feed.csv"'},
    )

    writer = csv.writer(response)
    
    # Write header row (Google requires specific fields)
    base_headers = [
        "id", 
        "title", 
        "description", 
        "link", 
        "image_link", 
        "availability", 
        "condition", 
        "price",
        "brand",
        "gtin",
    ]

    # Write product rows
    products = (
        Product.active_objects
        .select_related("brand")
        .prefetch_related("product_attachments")
    )
    
    max_additional = max(
        len([att for att in p.product_attachments.all() if not att.is_primary])
        for p in products
    ) if products else 0

    additional_headers = ["additional_image_link"] * max_additional
    writer.writerow(base_headers + additional_headers)

    for product in products:
        attachments = list(product.product_attachments.all())
        primary_attachment = next((att for att in attachments if att.is_primary), None)

        # Get all additional images
        additional_links = [att.attachment.url for att in attachments if not att.is_primary and att.attachment]
        row = [
            product.sku,
            (product.name)[:150],
            (product.meta_description or product.name)[:5000],
            f"https://www.adarccomputer.com/product/{product.slug}/",
            primary_attachment.attachment.url if primary_attachment else "",
            "in_stock" if (product.base_stock or 0) > 0 else "out_of_stock",
            "new",
            f"{product.get_current_price():.2f} AED",
            product.brand.name if product.brand else "",
            product.ean_number if product.ean_number else "",
        ]

        # Add additional images
        row += additional_links

        # Pad empty cells if fewer additional images than max
        row += [""] * (max_additional - len(additional_links))

        writer.writerow(row)

    return response


def generate_local_inventory_feed(request):
    """
    Generates a CSV for Google Merchant Center Local Inventory Feed.
    """
    response = HttpResponse(
        content_type='text/csv',
        headers={'Content-Disposition': 'attachment; filename="local_inventory_feed.csv"'},
    )
    writer = csv.writer(response)

    # Write header row (required by GMC)
    writer.writerow([
        "id",           # Product ID / SKU
        "store_code",     # Your store's ID in GMC
        "availability", # in stock / out of stock / preorder
        "price",        # Price with currency, 2 decimals
        "quantity"      # Optional: stock quantity
    ])

    # Get all active products
    products = (
        Product.active_objects
        .select_related("brand")
        .prefetch_related("product_attachments")
    )

    for product in products:
        # Round price to 2 decimals
        price = f"{product.get_current_price():.2f} AED"

        # Determine availability
        availability = "in_stock" if (product.base_stock or 0) > 0 else "out_of_stock"

        # Quantity (optional)
        quantity = product.base_stock or 0

        writer.writerow([
            product.sku,
            "adarc01",
            availability,
            price,
            quantity
        ])

    return response


@login_required
@admin_required
def view_django_logs(request):
    log_file = os.path.join(SETTINGS.BASE_DIR, "django.log")
    
    # Get filter parameters
    log_level = request.GET.get('level', '')
    search_term = request.GET.get('search', '')
    lines_limit = int(request.GET.get('lines', '1000'))

    if not os.path.exists(log_file):
        return HttpResponse("""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Django Logs - No Logs Found</title>
            <style>
                body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
                .container { max-width: 1200px; margin: 0 auto; background: white; border-radius: 8px; padding: 30px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
                .no-logs { text-align: center; color: #666; font-size: 18px; }
            </style>
        </head>
        <body>
            <div class="container">
                <div class="no-logs">No logs found</div>
            </div>
        </body>
        </html>
        """)

    with open(log_file, "r", encoding='utf-8', errors='ignore') as f:
        lines = f.readlines()

    # Filter and process logs
    filtered_lines = []
    for line in lines[-lines_limit:]:
        line_lower = line.lower()
        
        # Apply level filter
        if log_level and log_level.lower() not in line_lower:
            continue
            
        # Apply search filter
        if search_term and search_term.lower() not in line_lower:
            continue
            
        filtered_lines.append(line)

    # Count log levels
    level_counts = {'ERROR': 0, 'WARNING': 0, 'INFO': 0, 'DEBUG': 0, 'CRITICAL': 0}
    for line in filtered_lines:
        for level in level_counts:
            if level in line:
                level_counts[level] += 1
                break

    # Generate HTML
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Django Logs Viewer</title>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            * {{ margin: 0; padding: 0; box-sizing: border-box; }}
            
            body {{
                font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                padding: 20px;
            }}
            
            .container {{
                max-width: 1400px;
                margin: 0 auto;
                background: white;
                border-radius: 12px;
                box-shadow: 0 10px 30px rgba(0,0,0,0.2);
                overflow: hidden;
            }}
            
            .header {{
                background: linear-gradient(135deg, #2c3e50 0%, #34495e 100%);
                color: white;
                padding: 20px 30px;
                border-bottom: 3px solid #3498db;
            }}
            
            .header h1 {{
                font-size: 28px;
                margin-bottom: 10px;
                font-weight: 300;
            }}
            
            .stats {{
                display: flex;
                gap: 20px;
                flex-wrap: wrap;
                margin-top: 15px;
            }}
            
            .stat-item {{
                background: rgba(255,255,255,0.1);
                padding: 8px 16px;
                border-radius: 20px;
                font-size: 14px;
                backdrop-filter: blur(10px);
            }}
            
            .filters {{
                background: #f8f9fa;
                padding: 20px 30px;
                border-bottom: 1px solid #e9ecef;
                display: flex;
                gap: 15px;
                flex-wrap: wrap;
                align-items: center;
            }}
            
            .filter-group {{
                display: flex;
                flex-direction: column;
                gap: 5px;
            }}
            
            .filter-group label {{
                font-size: 12px;
                font-weight: 600;
                color: #495057;
                text-transform: uppercase;
                letter-spacing: 0.5px;
            }}
            
            .filter-group select, .filter-group input {{
                padding: 8px 12px;
                border: 2px solid #e9ecef;
                border-radius: 6px;
                font-size: 14px;
                transition: all 0.3s ease;
                background: white;
            }}
            
            .filter-group select:focus, .filter-group input:focus {{
                outline: none;
                border-color: #3498db;
                box-shadow: 0 0 0 3px rgba(52, 152, 219, 0.1);
            }}
            
            .btn {{
                background: linear-gradient(135deg, #3498db 0%, #2980b9 100%);
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 6px;
                cursor: pointer;
                font-size: 14px;
                font-weight: 600;
                transition: all 0.3s ease;
                text-transform: uppercase;
                letter-spacing: 0.5px;
            }}
            
            .btn:hover {{
                transform: translateY(-2px);
                box-shadow: 0 5px 15px rgba(52, 152, 219, 0.4);
            }}
            
            .logs-container {{
                max-height: 70vh;
                overflow-y: auto;
                background: #1e1e1e;
                padding: 0;
            }}
            
            .log-line {{
                padding: 8px 20px;
                border-bottom: 1px solid #333;
                font-size: 13px;
                line-height: 1.6;
                word-wrap: break-word;
                transition: all 0.2s ease;
            }}
            
            .log-line:hover {{
                background: rgba(255,255,255,0.05);
            }}
            
            .log-line.error {{
                background: linear-gradient(90deg, rgba(231, 76, 60, 0.1) 0%, transparent 100%);
                border-left: 4px solid #e74c3c;
                color: #ff6b6b;
            }}
            
            .log-line.warning {{
                background: linear-gradient(90deg, rgba(243, 156, 18, 0.1) 0%, transparent 100%);
                border-left: 4px solid #f39c12;
                color: #f39c12;
            }}
            
            .log-line.info {{
                background: linear-gradient(90deg, rgba(52, 152, 219, 0.1) 0%, transparent 100%);
                border-left: 4px solid #3498db;
                color: #5dade2;
            }}
            
            .log-line.debug {{
                background: linear-gradient(90deg, rgba(46, 204, 113, 0.1) 0%, transparent 100%);
                border-left: 4px solid #2ecc71;
                color: #58d68d;
            }}
            
            .log-line.critical {{
                background: linear-gradient(90deg, rgba(142, 68, 173, 0.1) 0%, transparent 100%);
                border-left: 4px solid #8e44ad;
                color: #bb8fce;
                font-weight: bold;
            }}
            
            .log-line.default {{
                color: #bdc3c7;
            }}
            
            .timestamp {{
                color: #7f8c8d;
                font-weight: bold;
                margin-right: 10px;
            }}
            
            .level {{
                font-weight: bold;
                margin-right: 10px;
                padding: 2px 8px;
                border-radius: 4px;
                font-size: 11px;
                text-transform: uppercase;
            }}
            
            .level.ERROR {{ background: #e74c3c; color: white; }}
            .level.WARNING {{ background: #f39c12; color: white; }}
            .level.INFO {{ background: #3498db; color: white; }}
            .level.DEBUG {{ background: #2ecc71; color: white; }}
            .level.CRITICAL {{ background: #8e44ad; color: white; }}
            
            .no-results {{
                text-align: center;
                padding: 60px 20px;
                color: #7f8c8d;
                font-size: 18px;
            }}
            
            .scroll-indicator {{
                position: fixed;
                top: 20px;
                right: 20px;
                background: rgba(0,0,0,0.8);
                color: white;
                padding: 10px 15px;
                border-radius: 20px;
                font-size: 12px;
                z-index: 1000;
            }}
            
            @media (max-width: 768px) {{
                .filters {{ flex-direction: column; align-items: stretch; }}
                .filter-group {{ width: 100%; }}
                .stats {{ justify-content: center; }}
                .header h1 {{ font-size: 24px; }}
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🔍 Django Logs Viewer</h1>
                <div class="stats">
                    <div class="stat-item">📊 Total: {len(filtered_lines)} lines</div>
                    <div class="stat-item" style="color: #e74c3c;">❌ Errors: {level_counts['ERROR']}</div>
                    <div class="stat-item" style="color: #f39c12;">⚠️ Warnings: {level_counts['WARNING']}</div>
                    <div class="stat-item" style="color: #3498db;">ℹ️ Info: {level_counts['INFO']}</div>
                    <div class="stat-item" style="color: #2ecc71;">🐛 Debug: {level_counts['DEBUG']}</div>
                    <div class="stat-item" style="color: #8e44ad;">🚨 Critical: {level_counts['CRITICAL']}</div>
                </div>
            </div>
            
            <div class="filters">
                <div class="filter-group">
                    <label>Log Level</label>
                    <select name="level" onchange="updateFilters()">
                        <option value="">All Levels</option>
                        <option value="ERROR" {'selected' if log_level == 'ERROR' else ''}>Error</option>
                        <option value="WARNING" {'selected' if log_level == 'WARNING' else ''}>Warning</option>
                        <option value="INFO" {'selected' if log_level == 'INFO' else ''}>Info</option>
                        <option value="DEBUG" {'selected' if log_level == 'DEBUG' else ''}>Debug</option>
                        <option value="CRITICAL" {'selected' if log_level == 'CRITICAL' else ''}>Critical</option>
                    </select>
                </div>
                
                <div class="filter-group">
                    <label>Search</label>
                    <input type="text" name="search" placeholder="Search in logs..." value="{escape(search_term)}" onkeyup="updateFilters()">
                </div>
                
                <div class="filter-group">
                    <label>Lines Limit</label>
                    <select name="lines" onchange="updateFilters()">
                        <option value="500" {'selected' if lines_limit == 500 else ''}>500 lines</option>
                        <option value="1000" {'selected' if lines_limit == 1000 else ''}>1000 lines</option>
                        <option value="2000" {'selected' if lines_limit == 2000 else ''}>2000 lines</option>
                        <option value="5000" {'selected' if lines_limit == 5000 else ''}>5000 lines</option>
                    </select>
                </div>
                
                <button class="btn" onclick="clearFilters()">Clear Filters</button>
                <button class="btn" onclick="refreshLogs()">🔄 Refresh</button>
            </div>
            
            <div class="logs-container" id="logsContainer">
    """

    if not filtered_lines:
        html_content += '<div class="no-results">🔍 No logs match your current filters</div>'
    else:
        for line in filtered_lines:
            safe_line = escape(line.rstrip())
            
            # Determine log level and class
            log_class = "default"
            level_span = ""
            
            if "ERROR" in line:
                log_class = "error"
                level_span = '<span class="level ERROR">ERROR</span>'
            elif "WARNING" in line:
                log_class = "warning"
                level_span = '<span class="level WARNING">WARNING</span>'
            elif "INFO" in line:
                log_class = "info"
                level_span = '<span class="level INFO">INFO</span>'
            elif "DEBUG" in line:
                log_class = "debug"
                level_span = '<span class="level DEBUG">DEBUG</span>'
            elif "CRITICAL" in line:
                log_class = "critical"
                level_span = '<span class="level CRITICAL">CRITICAL</span>'
            
            # Extract timestamp if present
            timestamp_span = ""
            if " - " in safe_line:
                parts = safe_line.split(" - ", 1)
                if len(parts) == 2 and len(parts[0]) < 30:  # Likely a timestamp
                    timestamp_span = f'<span class="timestamp">{parts[0]}</span>'
                    safe_line = parts[1]
            
            html_content += f'''
                <div class="log-line {log_class}">
                    {timestamp_span}{level_span}{safe_line}
                </div>
            '''

    html_content += """
            </div>
        </div>
        
        <script>
            function updateFilters() {
                const level = document.querySelector('select[name="level"]').value;
                const search = document.querySelector('input[name="search"]').value;
                const lines = document.querySelector('select[name="lines"]').value;
                
                const params = new URLSearchParams();
                if (level) params.append('level', level);
                if (search) params.append('search', search);
                if (lines) params.append('lines', lines);
                
                window.location.href = '?' + params.toString();
            }
            
            function clearFilters() {
                window.location.href = window.location.pathname;
            }
            
            function refreshLogs() {
                window.location.reload();
            }
            
            // Auto-refresh every 30 seconds
            setInterval(refreshLogs, 30000);
            
            // Smooth scrolling
            document.getElementById('logsContainer').scrollTop = document.getElementById('logsContainer').scrollHeight;
        </script>
    </body>
    </html>
    """

    return HttpResponse(html_content)


@login_required
@admin_required
def view_error_logs(request):
    log_file = os.path.join(SETTINGS.BASE_DIR, "errors.log")
    
    # Get filter parameters
    log_level = request.GET.get('level', '')
    search_term = request.GET.get('search', '')
    lines_limit = int(request.GET.get('lines', '1000'))

    if not os.path.exists(log_file):
        return HttpResponse("""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Django Logs - No Logs Found</title>
            <style>
                body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
                .container { max-width: 1200px; margin: 0 auto; background: white; border-radius: 8px; padding: 30px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
                .no-logs { text-align: center; color: #666; font-size: 18px; }
            </style>
        </head>
        <body>
            <div class="container">
                <div class="no-logs">No logs found</div>
            </div>
        </body>
        </html>
        """)

    with open(log_file, "r", encoding='utf-8', errors='ignore') as f:
        lines = f.readlines()

    # Filter and process logs
    filtered_lines = []
    for line in lines[-lines_limit:]:
        line_lower = line.lower()
        
        # Apply level filter
        if log_level and log_level.lower() not in line_lower:
            continue
            
        # Apply search filter
        if search_term and search_term.lower() not in line_lower:
            continue
            
        filtered_lines.append(line)

    # Count log levels
    level_counts = {'ERROR': 0, 'WARNING': 0, 'INFO': 0, 'DEBUG': 0, 'CRITICAL': 0}
    for line in filtered_lines:
        for level in level_counts:
            if level in line:
                level_counts[level] += 1
                break

    # Generate HTML
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Django Logs Viewer</title>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            * {{ margin: 0; padding: 0; box-sizing: border-box; }}
            
            body {{
                font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                padding: 20px;
            }}
            
            .container {{
                max-width: 1400px;
                margin: 0 auto;
                background: white;
                border-radius: 12px;
                box-shadow: 0 10px 30px rgba(0,0,0,0.2);
                overflow: hidden;
            }}
            
            .header {{
                background: linear-gradient(135deg, #2c3e50 0%, #34495e 100%);
                color: white;
                padding: 20px 30px;
                border-bottom: 3px solid #3498db;
            }}
            
            .header h1 {{
                font-size: 28px;
                margin-bottom: 10px;
                font-weight: 300;
            }}
            
            .stats {{
                display: flex;
                gap: 20px;
                flex-wrap: wrap;
                margin-top: 15px;
            }}
            
            .stat-item {{
                background: rgba(255,255,255,0.1);
                padding: 8px 16px;
                border-radius: 20px;
                font-size: 14px;
                backdrop-filter: blur(10px);
            }}
            
            .filters {{
                background: #f8f9fa;
                padding: 20px 30px;
                border-bottom: 1px solid #e9ecef;
                display: flex;
                gap: 15px;
                flex-wrap: wrap;
                align-items: center;
            }}
            
            .filter-group {{
                display: flex;
                flex-direction: column;
                gap: 5px;
            }}
            
            .filter-group label {{
                font-size: 12px;
                font-weight: 600;
                color: #495057;
                text-transform: uppercase;
                letter-spacing: 0.5px;
            }}
            
            .filter-group select, .filter-group input {{
                padding: 8px 12px;
                border: 2px solid #e9ecef;
                border-radius: 6px;
                font-size: 14px;
                transition: all 0.3s ease;
                background: white;
            }}
            
            .filter-group select:focus, .filter-group input:focus {{
                outline: none;
                border-color: #3498db;
                box-shadow: 0 0 0 3px rgba(52, 152, 219, 0.1);
            }}
            
            .btn {{
                background: linear-gradient(135deg, #3498db 0%, #2980b9 100%);
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 6px;
                cursor: pointer;
                font-size: 14px;
                font-weight: 600;
                transition: all 0.3s ease;
                text-transform: uppercase;
                letter-spacing: 0.5px;
            }}
            
            .btn:hover {{
                transform: translateY(-2px);
                box-shadow: 0 5px 15px rgba(52, 152, 219, 0.4);
            }}
            
            .logs-container {{
                max-height: 70vh;
                overflow-y: auto;
                background: #1e1e1e;
                padding: 0;
            }}
            
            .log-line {{
                padding: 8px 20px;
                border-bottom: 1px solid #333;
                font-size: 13px;
                line-height: 1.6;
                word-wrap: break-word;
                transition: all 0.2s ease;
            }}
            
            .log-line:hover {{
                background: rgba(255,255,255,0.05);
            }}
            
            .log-line.error {{
                background: linear-gradient(90deg, rgba(231, 76, 60, 0.1) 0%, transparent 100%);
                border-left: 4px solid #e74c3c;
                color: #ff6b6b;
            }}
            
            .log-line.warning {{
                background: linear-gradient(90deg, rgba(243, 156, 18, 0.1) 0%, transparent 100%);
                border-left: 4px solid #f39c12;
                color: #f39c12;
            }}
            
            .log-line.info {{
                background: linear-gradient(90deg, rgba(52, 152, 219, 0.1) 0%, transparent 100%);
                border-left: 4px solid #3498db;
                color: #5dade2;
            }}
            
            .log-line.debug {{
                background: linear-gradient(90deg, rgba(46, 204, 113, 0.1) 0%, transparent 100%);
                border-left: 4px solid #2ecc71;
                color: #58d68d;
            }}
            
            .log-line.critical {{
                background: linear-gradient(90deg, rgba(142, 68, 173, 0.1) 0%, transparent 100%);
                border-left: 4px solid #8e44ad;
                color: #bb8fce;
                font-weight: bold;
            }}
            
            .log-line.default {{
                color: #bdc3c7;
            }}
            
            .timestamp {{
                color: #7f8c8d;
                font-weight: bold;
                margin-right: 10px;
            }}
            
            .level {{
                font-weight: bold;
                margin-right: 10px;
                padding: 2px 8px;
                border-radius: 4px;
                font-size: 11px;
                text-transform: uppercase;
            }}
            
            .level.ERROR {{ background: #e74c3c; color: white; }}
            .level.WARNING {{ background: #f39c12; color: white; }}
            .level.INFO {{ background: #3498db; color: white; }}
            .level.DEBUG {{ background: #2ecc71; color: white; }}
            .level.CRITICAL {{ background: #8e44ad; color: white; }}
            
            .no-results {{
                text-align: center;
                padding: 60px 20px;
                color: #7f8c8d;
                font-size: 18px;
            }}
            
            .scroll-indicator {{
                position: fixed;
                top: 20px;
                right: 20px;
                background: rgba(0,0,0,0.8);
                color: white;
                padding: 10px 15px;
                border-radius: 20px;
                font-size: 12px;
                z-index: 1000;
            }}
            
            @media (max-width: 768px) {{
                .filters {{ flex-direction: column; align-items: stretch; }}
                .filter-group {{ width: 100%; }}
                .stats {{ justify-content: center; }}
                .header h1 {{ font-size: 24px; }}
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🔍 Django Logs Viewer</h1>
                <div class="stats">
                    <div class="stat-item">📊 Total: {len(filtered_lines)} lines</div>
                    <div class="stat-item" style="color: #e74c3c;">❌ Errors: {level_counts['ERROR']}</div>
                    <div class="stat-item" style="color: #f39c12;">⚠️ Warnings: {level_counts['WARNING']}</div>
                    <div class="stat-item" style="color: #3498db;">ℹ️ Info: {level_counts['INFO']}</div>
                    <div class="stat-item" style="color: #2ecc71;">🐛 Debug: {level_counts['DEBUG']}</div>
                    <div class="stat-item" style="color: #8e44ad;">🚨 Critical: {level_counts['CRITICAL']}</div>
                </div>
            </div>
            
            <div class="filters">
                <div class="filter-group">
                    <label>Log Level</label>
                    <select name="level" onchange="updateFilters()">
                        <option value="">All Levels</option>
                        <option value="ERROR" {'selected' if log_level == 'ERROR' else ''}>Error</option>
                        <option value="WARNING" {'selected' if log_level == 'WARNING' else ''}>Warning</option>
                        <option value="INFO" {'selected' if log_level == 'INFO' else ''}>Info</option>
                        <option value="DEBUG" {'selected' if log_level == 'DEBUG' else ''}>Debug</option>
                        <option value="CRITICAL" {'selected' if log_level == 'CRITICAL' else ''}>Critical</option>
                    </select>
                </div>
                
                <div class="filter-group">
                    <label>Search</label>
                    <input type="text" name="search" placeholder="Search in logs..." value="{escape(search_term)}" onkeyup="updateFilters()">
                </div>
                
                <div class="filter-group">
                    <label>Lines Limit</label>
                    <select name="lines" onchange="updateFilters()">
                        <option value="500" {'selected' if lines_limit == 500 else ''}>500 lines</option>
                        <option value="1000" {'selected' if lines_limit == 1000 else ''}>1000 lines</option>
                        <option value="2000" {'selected' if lines_limit == 2000 else ''}>2000 lines</option>
                        <option value="5000" {'selected' if lines_limit == 5000 else ''}>5000 lines</option>
                    </select>
                </div>
                
                <button class="btn" onclick="clearFilters()">Clear Filters</button>
                <button class="btn" onclick="refreshLogs()">🔄 Refresh</button>
            </div>
            
            <div class="logs-container" id="logsContainer">
    """

    if not filtered_lines:
        html_content += '<div class="no-results">🔍 No logs match your current filters</div>'
    else:
        for line in filtered_lines:
            safe_line = escape(line.rstrip())
            
            # Determine log level and class
            log_class = "default"
            level_span = ""
            
            if "ERROR" in line:
                log_class = "error"
                level_span = '<span class="level ERROR">ERROR</span>'
            elif "WARNING" in line:
                log_class = "warning"
                level_span = '<span class="level WARNING">WARNING</span>'
            elif "INFO" in line:
                log_class = "info"
                level_span = '<span class="level INFO">INFO</span>'
            elif "DEBUG" in line:
                log_class = "debug"
                level_span = '<span class="level DEBUG">DEBUG</span>'
            elif "CRITICAL" in line:
                log_class = "critical"
                level_span = '<span class="level CRITICAL">CRITICAL</span>'
            
            # Extract timestamp if present
            timestamp_span = ""
            if " - " in safe_line:
                parts = safe_line.split(" - ", 1)
                if len(parts) == 2 and len(parts[0]) < 30:  # Likely a timestamp
                    timestamp_span = f'<span class="timestamp">{parts[0]}</span>'
                    safe_line = parts[1]
            
            html_content += f'''
                <div class="log-line {log_class}">
                    {timestamp_span}{level_span}{safe_line}
                </div>
            '''

    html_content += """
            </div>
        </div>
        
        <script>
            function updateFilters() {
                const level = document.querySelector('select[name="level"]').value;
                const search = document.querySelector('input[name="search"]').value;
                const lines = document.querySelector('select[name="lines"]').value;
                
                const params = new URLSearchParams();
                if (level) params.append('level', level);
                if (search) params.append('search', search);
                if (lines) params.append('lines', lines);
                
                window.location.href = '?' + params.toString();
            }
            
            function clearFilters() {
                window.location.href = window.location.pathname;
            }
            
            function refreshLogs() {
                window.location.reload();
            }
            
            // Auto-refresh every 30 seconds
            setInterval(refreshLogs, 30000);
            
            // Smooth scrolling
            document.getElementById('logsContainer').scrollTop = document.getElementById('logsContainer').scrollHeight;
        </script>
    </body>
    </html>
    """

    return HttpResponse(html_content)

@login_required
@admin_required
def ghost_login_redirect(request, user_id):
    user = User.objects.get(id=user_id)
    application = Application.objects.get(name="main_service")  # your OAuth2 app

    expires = timezone.now() + timedelta(hours=1)
    access_token = AccessToken.objects.create(
        user=user,
        application=application,
        expires=expires,
        token=generate_token(),
        scope="read write"
    )

    refresh_token = RefreshToken.objects.create(
        user=user,
        application=application,
        access_token=access_token,
        token=generate_token(),
    )

    response = HttpResponseRedirect(SETTINGS.FRONTEND_URL)

    # Set cookies
    # response.set_cookie("accessToken", access_token.token, httponly=True, secure=False, max_age=3600)
    # response.set_cookie("refreshToken", refresh_token.token, httponly=True, secure=False, max_age=3600*24)

    response.set_cookie(
        "accessToken",
        access_token.token,
        domain=".adarccomputer.com",  # ✅ the frontend domain
        httponly=False,
        secure=True,   # use True in production (HTTPS)
        samesite="None",  # important for cross-site cookies
        expires="Fri, 31 Dec 9999 23:59:59 GMT"  # Never expires
    )
    response.set_cookie(
        "refreshToken",
        refresh_token.token,
        domain=".adarccomputer.com",  # ✅ the frontend domain
        httponly=False,
        secure=True,   # use True in production (HTTPS)
        samesite="None",  # important for cross-site cookies
        expires="Fri, 31 Dec 9999 23:59:59 GMT"  # Never expires
    )

    return response
