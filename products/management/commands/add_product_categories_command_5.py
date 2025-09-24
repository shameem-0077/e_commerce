from django.core.management.base import BaseCommand
from products.models import Product, ProductCategory
import json

class Command(BaseCommand):
    help = 'Add product categories from a JSON file'

    def add_arguments(self, parser):
        parser.add_argument('json_file', type=str, help='Path to the JSON file containing category-product relationships')

    def handle(self, *args, **options):
        json_file = options['json_file']

        try:
            with open(json_file, 'r') as f:
                data = json.load(f)
        except FileNotFoundError:
            self.stdout.write(self.style.ERROR(f'File {json_file} not found'))
            return
        except json.JSONDecodeError:
            self.stdout.write(self.style.ERROR(f'Invalid JSON file: {json_file}'))
            return

        # Get the catalog_category_product data
        category_products = data.get('catalog_category_product', [])
        if not category_products:
            self.stdout.write(self.style.ERROR('No category-product relationships found in the JSON file'))
            return

        success_count = 0
        error_count = 0

        for relation in category_products:
            try:
                product_id = relation.get('product_id')
                category_id = relation.get('category_id')

                if not product_id or not category_id:
                    self.stdout.write(self.style.WARNING(f'Skipping invalid relation: {relation}'))
                    error_count += 1
                    continue

                # Find the product
                try:
                    product = Product.objects.get(entity_id=product_id)
                except Product.DoesNotExist:
                    self.stdout.write(self.style.WARNING(f'Product with entity_id {product_id} not found'))
                    error_count += 1
                    continue

                # Try to find the category in each model
                category = None
                content_type = None
                try:
                    category = ProductCategory.objects.get(entity_id=category_id)
                except ProductCategory.DoesNotExist:
                    self.stdout.write(self.style.WARNING(f'Category with entity_id {category_id} not found in any model'))
                    error_count += 1
                    continue
                else:
                    product.categories.add(category)
                    success_count += 1
                    self.stdout.write(self.style.SUCCESS(f'Added category {category.name} to product {product.name}'))

            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Error processing relation {relation}: {str(e)}'))
                error_count += 1

        self.stdout.write(self.style.SUCCESS(f'Successfully processed {success_count} category-product relationships'))
        if error_count > 0:
            self.stdout.write(self.style.WARNING(f'Failed to process {error_count} category-product relationships'))
