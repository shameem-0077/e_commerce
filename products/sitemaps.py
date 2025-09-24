from django.contrib.sitemaps import Sitemap
from django.utils import timezone
from datetime import timedelta

from .models import Product, ProductCategory

class ProductSitemap(Sitemap):
    changefreq = "daily"
    priority = 0.9

    def items(self):
        return Product.active_objects.all()

    def priority(self, obj):
        now = timezone.now()
        delta = (now - obj.updated_at).days
        base_stock = getattr(obj, "base_stock", 0) or 0
        if base_stock <= 0:
            return 0.5
        else:
            return 0.8

    def lastmod(self, obj):
        return obj.updated_at
    

class CategorySitemap(Sitemap):
    changefreq = "daily"
    priority = 0.9

    def items(self):
        return ProductCategory.active_objects.all()
    
    def priority(self, obj):
        now = timezone.now()
        if obj.updated_at >= now - timedelta(days=1):
            return 1.0   # updated within 1 day → very high
        elif obj.updated_at >= now - timedelta(days=7):
            return 0.8   # updated within 1 week → high
        elif obj.updated_at >= now - timedelta(days=30):
            return 0.6   # updated within 1 month → medium
        else:
            return 0.4   # older updates → low priority

    def lastmod(self, obj):
        return obj.updated_at
