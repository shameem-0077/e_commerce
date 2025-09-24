from django.core.management.base import BaseCommand
from products.models import Product, ProductAttachment

class Command(BaseCommand):
    help = 'For each product, set one attachment as primary if any exist.'

    def handle(self, *args, **options):
        products = Product.objects.all()
        updated_count = 0
        for product in products:
            attachments = ProductAttachment.objects.filter(product=product)
            if not attachments.exists():
                continue
            # Pick the first attachment as primary
            primary_attachment = attachments.first()
            # Unset all as primary
            attachments.update(is_primary=False)
            # Set the chosen one as primary
            primary_attachment.is_primary = True
            primary_attachment.save()
            updated_count += 1
            self.stdout.write(self.style.SUCCESS(f'Set attachment {primary_attachment.id} as primary for product {product.id}'))
        self.stdout.write(self.style.SUCCESS(f'Updated {updated_count} products with a primary attachment.'))
