from django.contrib import admin
from django.urls import path, re_path, include
from django.views.static import serve
from django.conf import settings
from django.http import HttpResponse
from django.contrib.sitemaps.views import sitemap

from rest_framework import permissions

from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from oauth2_provider.contrib.rest_framework import OAuth2Authentication
from products.sitemaps import ProductSitemap, CategorySitemap


schema_view = get_schema_view(
   openapi.Info(
      title="Adarc computers API",
      default_version='v1',
      description="Test description",
      terms_of_service="https://www.google.com/policies/terms/",
      contact=openapi.Contact(email="contact@yourapi.local"),
      license=openapi.License(name="BSD License"),
   ),
   public=True,
   permission_classes=(permissions.AllowAny,),
   authentication_classes=(OAuth2Authentication,),
)

def healthcheck(request):
    return HttpResponse("OK")

def trigger_error(request):
    division_by_zero = 1 / 0
   

sitemaps = {
    'products': ProductSitemap,
    'categories': CategorySitemap,
}

urlpatterns = [
   path('b798be1f-65c9-4621-bf0f-f0bc840e4fd3/', admin.site.urls),
   path('cms/', include('cms.urls')),
   path("healthz/", healthcheck),
   path("", include("django_prometheus.urls")),

   path('sentry-debug/', trigger_error),
   path('prometheus/', include('django_prometheus.urls')),
   path('summernote/', include('django_summernote.urls')),
   path("select2/", include("django_select2.urls")),

   path('o/', include('oauth2_provider.urls', namespace='oauth2_provider')),
   path('accounts/', include('allauth.urls')),
   path('api-auth/', include('rest_framework.urls')),

   path("ckeditor5/", include('django_ckeditor_5.urls')),

   # Swagger UI:
   path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
   # ReDoc UI:
   path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),

   # Sitemap
   path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="sitemap"),
   path('products-sitemap.xml', sitemap, {"sitemaps": {"products": ProductSitemap}}, name='products_sitemap'),
   path('categories-sitemap.xml', sitemap, {"sitemaps": {"categories": CategorySitemap}}, name='categories_sitemap'),

   path('api/v1/cms/', include('api.v1.cms.urls', namespace='api_v1_cms')),
   path('api/v1/core/', include('api.v1.core.urls', namespace='api_v1_core')),
   path('api/v1/users/', include('api.v1.users.urls', namespace='api_v1_users')),
   path('api/v1/products/', include('api.v1.products.urls', namespace='api_v1_products')),
   path('api/v1/carts/', include('api.v1.carts.urls', namespace='api_v1_carts')),
   path('api/v1/ratings/', include('api.v1.ratings.urls', namespace='api_v1_ratings')),
   path('api/v1/wishlists/', include('api.v1.wishlists.urls', namespace='api_v1_wishlists')),
   path('api/v1/orders/', include('api.v1.orders.urls', namespace='api_v1_orders')),

   re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
   re_path(r'^static/(?P<path>.*)$', serve, {'document_root': settings.STATIC_ROOT}),
]
