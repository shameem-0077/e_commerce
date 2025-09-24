from django.core.management.base import BaseCommand
from django.conf import settings
from products.models import Product
from core.functions import get_gmc_service


class Command(BaseCommand):
    help = "Sync active products to Google Merchant Center"

    def handle(self, *args, **kwargs):
        service = get_gmc_service()

        products = Product.objects.filter(is_active=True)
        self.stdout.write(f"Found {products.count()} active products to sync...")

        for product in products:
            primary_attachment = product.product_attachments.filter(is_primary=True).first()
            product_data = {
                "offerId": str(product.id),  # unique ID
                "title": (product.meta_title or product.name)[:150],
                "description": (product.meta_description or "")[:5000],
                "link": f"https://www.adarccomputer.com/product/{product.slug}/",
                "imageLink": primary_attachment.attachment.url if primary_attachment else "",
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

            # Only include GTIN if available
            if product.ean_number:
                product_data["gtin"] = product.ean_number

            try:
                request = service.products().insert(
                    merchantId=settings.GOOGLE_MERCHANT_ID, body=product_data
                )
                response = request.execute()
                self.stdout.write(self.style.SUCCESS("============================================"))
                self.stdout.write(self.style.SUCCESS(f"✔ Synced: {response}"))
                self.stdout.write(self.style.SUCCESS("============================================"))
            except Exception as e:
                self.stderr.write(self.style.ERROR(f"✘ Failed for {product.name}: {e}"))
