from django.urls import path
from . import views

app_name = 'cms'

urlpatterns = [
    path('login/', views.admin_login, name='admin_login'),
    path('logout/', views.admin_logout, name='admin_logout'),
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    
    # Product Management URLs
    path('products/', views.product_management, name='product_management'),
    path('products/create/', views.product_create, name='product_create'),
    path('products/<uuid:product_id>/edit/', views.product_edit, name='product_edit'),
    path('products/<uuid:product_id>/update-stock/', views.update_product_stock, name='product_update_stock'),
    path('products/<uuid:product_id>/update-price/', views.update_product_price, name='product_update_price'),
    path('products/<uuid:product_id>/toggle-status/', views.toggle_product_status, name='product_toggle_status'),
    path('products/<uuid:product_id>/upload-attachment/', views.upload_product_attachment, name='upload_product_attachment'),
    path('products/attachments/<uuid:attachment_id>/delete/', views.delete_product_attachment, name='delete_product_attachment'),
    path('products/attachments/<uuid:attachment_id>/set-primary/', views.set_primary_attachment, name='set_primary_attachment'),
    path('products/<uuid:product_id>/delete/', views.product_delete, name='product_delete'),
    path('products/<uuid:product_id>/view/', views.product_view, name='product_view'),
    
    # Category Management
    path('categories/', views.category_management, name='category_management'),
    path('categories/create/', views.category_create, name='category_create'),
    path('categories/<uuid:category_id>/edit/', views.category_edit, name='category_edit'),
    path('categories/<uuid:category_id>/delete/', views.category_delete, name='category_delete'),

    path('categories/tree/', views.get_category_tree, name='get_category_tree'),
    
    # Model Management URLs
    path('models/', views.model_management, name='model_management'),
    path('models/create/', views.model_create, name='model_create'),
    path('models/<uuid:model_id>/edit/', views.model_edit, name='model_edit'),
    path('models/<uuid:model_id>/delete/', views.model_delete, name='model_delete'),
    path('models/<uuid:model_id>/view/', views.model_view, name='model_view'),
    
    # Brand Management URLs
    path('brands/', views.brand_management, name='brand_management'),
    path('brands/create/', views.brand_create, name='brand_create'),
    path('brands/<uuid:brand_id>/edit/', views.brand_edit, name='brand_edit'),
    path('brands/<uuid:brand_id>/delete/', views.brand_delete, name='brand_delete'),
    
    # Variant Option Management URLs
    path('variant-options/create/', views.variant_option_create, name='variant_option_create'),
    
    # User Management URLs
    path('users/', views.user_management, name='user_management'),
    path('users/create/', views.user_create, name='user_create'),
    path('users/<int:pk>/edit/', views.user_edit, name='user_edit'),
    path('users/<int:pk>/delete/', views.user_delete, name='user_delete'),
    path('users/<int:pk>/view/', views.user_view, name='user_view'),
    
    # Order Management URLs
    path('orders/', views.order_management, name='order_management'),
    path('orders/<uuid:pk>/view/', views.order_view, name='order_view'),
    path('orders/<uuid:pk>/generate-invoice/', views.generate_invoice, name='generate_invoice'),
    path('orders/<uuid:pk>/refresh-carrier-info/', views.refresh_carrier_info, name='refresh_carrier_info'),
    path('orders/<int:pk>/send-email/', views.send_mail_queue_email, name='send_order_email'),

    # Order Items Management URLs
    path('order-items/', views.order_item_management, name='order_item_management'),
    path('order-items/<uuid:pk>/view/', views.order_item_view, name='order_item_view'),
    path('order-items/<uuid:order_id>/update-status/', views.update_single_order_item_status, name='update_single_order_item_status'),

    # Settings URLs
    path('settings/', views.settings, name='settings'),
    path('ghost-user-login/<user_id>/', views.ghost_login_redirect, name='ghost_login_redirect'),
    
    # Dashboard URLs
    path('product/dashboard/', views.product_dashboard, name='product_dashboard'),
    path('order/dashboard/', views.order_dashboard, name='order_dashboard'),
    
    # Invoice Management URLs
    path('invoices/', views.invoice_management, name='invoice_management'),
    path('invoices/<uuid:pk>/view/', views.invoice_view, name='invoice_view'),
    path('invoices/<uuid:pk>/download/', views.invoice_download, name='invoice_download'),
    path('invoices/<uuid:pk>/preview/', views.invoice_preview, name='invoice_preview'),
    # Variant Management
    path('variants/', views.variant_management, name='variant_management'),
    path('variants/create/', views.variant_create, name='variant_create'),
    path('variants/<uuid:variant_id>/edit/', views.variant_edit, name='variant_edit'),
    path('variants/<uuid:variant_id>/delete/', views.variant_delete, name='variant_delete'),
    
    # Variant Type Management
    path('variants/types/', views.variant_type_management, name='variant_type_management'),
    path('variants/types/create/', views.variant_type_create, name='variant_type_create'),
    path('variants/types/<uuid:type_id>/edit/', views.variant_type_edit, name='variant_type_edit'),
    path('variants/types/<uuid:type_id>/delete/', views.variant_type_delete, name='variant_type_delete'),
    
    # Discount Management URLs
    path('discounts/', views.discount_management, name='discount_management'),
    path('discounts/create/', views.discount_create, name='discount_create'),
    path('discounts/<uuid:pk>/edit/', views.discount_edit, name='discount_edit'),
    path('discounts/<uuid:pk>/delete/', views.discount_delete, name='discount_delete'),
    
    # Banner Management URLs
    path('banners/', views.banner_management, name='banner_management'),
    path('banners/create/', views.banner_create, name='banner_create'),
    path('banners/<uuid:banner_id>/edit/', views.banner_edit, name='banner_edit'),
    path('banners/<uuid:banner_id>/delete/', views.banner_delete, name='banner_delete'),
    
    # Common Points Management URLs
    path('common-points/', views.common_points_management, name='common_points_management'),
    path('common-points/create/', views.common_point_create, name='common_point_create'),
    path('common-points/<uuid:pk>/edit/', views.common_point_edit, name='common_point_edit'),
    path('common-points/<uuid:pk>/delete/', views.common_point_delete, name='common_point_delete'),
    
    # Return Policy Management URLs
    path('return-policies/', views.return_policy_management, name='return_policy_management'),
    path('return-policies/create/', views.return_policy_create, name='return_policy_create'),
    path('return-policies/<uuid:pk>/edit/', views.return_policy_edit, name='return_policy_edit'),
    path('return-policies/<uuid:pk>/delete/', views.return_policy_delete, name='return_policy_delete'),

    # Return Window Data Management URLs
    path('return-windows/', views.return_window_management, name='return_window_management'),
    path('return-windows/<uuid:pk>/edit/', views.return_window_edit, name='return_window_edit'),

    # Replace Window Data Management URLs
    path('replace-windows/', views.replace_window_management, name='replace_window_management'),
    path('replace-windows/<uuid:pk>/edit/', views.replace_window_edit, name='replace_window_edit'),

    # Cart Management URLs
    path('cart/dashboard/', views.cart_dashboard, name='cart_dashboard'),
    path('cart/management/', views.cart_management, name='cart_management'),
    path('cart/items/', views.cart_item_management, name='cart_item_management'),
    path('cart/<uuid:cart_id>/view/', views.cart_view, name='cart_view'),
    path('cart/<uuid:cart_id>/delete/', views.cart_delete, name='cart_delete'),
    path('cart/items/<uuid:item_id>/delete/', views.cart_item_delete, name='cart_item_delete'),

    # Specifications Management URLs
    path('product/specifications/', views.specifications_management, name='specifications_management'),
    path('product/specifications/create/', views.specification_create, name='specification_create'),
    path('product/specifications/<uuid:pk>/edit/', views.specification_edit, name='specification_edit'),
    path('product/specifications/<uuid:pk>/delete/', views.specification_delete, name='specification_delete'),

    # Country Management URLs
    path('countries/', views.country_management, name='country_management'),
    path('countries/create/', views.country_create, name='country_create'),
    path('countries/<uuid:pk>/edit/', views.country_edit, name='country_edit'),
    path('countries/<uuid:pk>/delete/', views.country_delete, name='country_delete'),

    # Region Management URLs
    path('regions/', views.region_management, name='region_management'),
    path('regions/create/', views.region_create, name='region_create'),
    path('regions/<uuid:pk>/edit/', views.region_edit, name='region_edit'),
    path('regions/<uuid:pk>/delete/', views.region_delete, name='region_delete'),

    # Review & Rating Management URLs
    path('reviews/', views.review_management, name='review_management'),
    path('reviews/<uuid:pk>/edit/', views.review_edit, name='review_edit'),
    path('reviews/<uuid:pk>/delete/', views.review_delete, name='review_delete'),

    # Homepage Section Management URLs
    path('homepage-sections/', views.homepage_section_management, name='homepage_section_management'),
    path('homepage-sections/create/', views.homepage_section_create, name='homepage_section_create'),
    path('homepage-sections/<uuid:pk>/edit/', views.homepage_section_edit, name='homepage_section_edit'),
    path('homepage-sections/<uuid:pk>/delete/', views.homepage_section_delete, name='homepage_section_delete'),
    path('homepage-sections/<uuid:pk>/view/', views.homepage_section_view, name='homepage_section_view'),
    path('homepage-sections/reorder/', views.homepage_section_reorder, name='homepage_section_reorder'),

    path('export/products/', views.export_products_to_excel, name='export_products'),
    path('merchant/feed/', views.generate_merchant_feed, name='merchant_feed'),
    path('merchant/local/feed/', views.generate_local_inventory_feed, name='generate_local_inventory_feed'),

    #email previews
    path('preview-seller-order-notification-email/<order_id>/', views.preview_seller_order_notification_email, name='preview_seller_order_notification_email'),
    path('preview-order-recevied-email/<order_id>/', views.preview_order_recevied_email, name='preview_order_recevied_email'),
    path('preview-order-confirmation-email/<order_id>/', views.preview_order_confirmation_email, name='preview_order_confirmation_email'),
    path('preview-order-shipped-email/<order_id>/', views.preview_order_shipped_email, name='preview_order_shipped_email'),
    path('preview-order-items-cancelled-by-seller-email/<order_id>/', views.preview_order_items_cancelled_by_seller_email, name='preview_order_items_cancelled_by_seller_email'),

    path("django-logs/", views.view_django_logs, name="view_django_logs"),
    path("error-logs/", views.view_error_logs, name="view_error_logs"),

] 