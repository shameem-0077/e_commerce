import json
import html
from datetime import datetime
from django.utils import timezone
from django.core.management.base import BaseCommand
from products.models import Product, ProductAttachment

class Command(BaseCommand):
    help = 'Add products from a JSON file'

    def add_arguments(self, parser):
        parser.add_argument('json_file', type=str, help='Path to the JSON file containing product data')

    def handle(self, *args, **options):
        json_file = options['json_file']
        
        try:
            with open(json_file, 'r') as file:
                data = json.load(file)
        except FileNotFoundError:
            self.stdout.write(self.style.ERROR(f'File {json_file} not found'))
            return
        except json.JSONDecodeError:
            self.stdout.write(self.style.ERROR(f'Invalid JSON format in {json_file}'))
            return

        # Handle different possible JSON structures
        if isinstance(data, dict):
            # If it's a dictionary, try to find the products list
            products_data = next((v for v in data.values() if isinstance(v, list)), None)
            if not products_data:
                self.stdout.write(self.style.ERROR('Could not find product data in JSON file'))
                return
        elif isinstance(data, list):
            products_data = data
        else:
            self.stdout.write(self.style.ERROR('Invalid JSON structure'))
            return

        for product_data in products_data:
            try:
                # Create or update product
                product_thumbnail_image_path = f"products/product-attachments{product_data.get('image')}" if product_data.get('image') else None
                created_date = product_data.get('created_at', None)
                if created_date:
                    created_date = datetime.strptime(created_date, "%Y-%m-%d %H:%M:%S")
                else:
                    created_date = None
                product, created = Product.objects.get_or_create(
                    entity_id=product_data.get('entity_id'),
                    defaults={
                        'slug': product_data.get('url_key'),
                        'name': product_data.get('name'),
                        'short_description': html.unescape(product_data.get('short_description')) if product_data.get('short_description') else None,
                        'description': html.unescape(product_data.get('description')) if product_data.get('description') else None,
                        'price': product_data.get('price'),
                        'is_featured': bool(product_data.get('is_featured', False)),
                        'specification': html.unescape(product_data.get('description')) if product_data.get('description') else None,  # Using description as specification
                        'is_draft': False,  # Set to False since these are active products
                        'sku': product_data.get('sku'),  # Using SKU as product code
                        'product_code': product_data.get('MPN'),  # Using SKU as product code
                        'ean_number': product_data.get('ean'),
                        'created_at': created_date if created_date else timezone.now(),
                    }
                )

                if not created:
                    self.stdout.write(self.style.WARNING(f'Product {product.name} already exists, updating...'))
                    # Update existing product
                    product.slug = product_data.get('url_key')
                    product.name = product_data.get('name')
                    product.short_description = html.unescape(product_data.get('short_description')) if product_data.get('short_description') else None
                    product.description = html.unescape(product_data.get('description')) if product_data.get('description') else None
                    product.price = product_data.get('price')
                    product.is_featured = bool(product_data.get('is_featured', False))
                    product.specification = html.unescape(product_data.get('description')) if product_data.get('description') else None,
                    product.product_code = product_data.get('sku')
                    product.ean_number = product_data.get('ean')
                    product.created_at = created_date if created_date else timezone.now()
                    product.save()
                
                primary_attachment, created = ProductAttachment.objects.update_or_create(
                    product=product, is_primary=True,
                    defaults={
                        "attachment_type": "image",
                        "attachment": product_thumbnail_image_path
                    }
                )

                self.stdout.write(self.style.SUCCESS(f'Successfully processed product {product.name}'))

            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Error processing product: {str(e)}'))
                continue

        self.stdout.write(self.style.SUCCESS('Finished processing all products'))
