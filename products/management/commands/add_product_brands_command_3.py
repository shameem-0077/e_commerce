from django.core.management.base import BaseCommand
from django.utils import timezone
from products.models import Product, ProductBrand
import json
import os
from django.conf import settings


class Command(BaseCommand):
    help = 'Add brand-product relationships from JSON data'

    def add_arguments(self, parser):
        parser.add_argument('json_file', type=str, help='Path to the JSON file containing brand-product relationships')

    def handle(self, *args, **options):
        json_file = options['json_file']
        
        try:
            with open(json_file, 'r', encoding='utf-8') as file:
                data = json.load(file)
                
            if 'rokanthemes_brand_product' not in data:
                self.stdout.write(self.style.ERROR('Invalid JSON format. Expected "rokanthemes_brand_product" key.'))
                return

            relationships = data['rokanthemes_brand_product']
            relationships_processed = 0
            relationships_skipped = 0

            for rel_data in relationships:
                brand_id = rel_data.get('brand_id')
                product_id = rel_data.get('product_id')

                # Skip if brand_id is 0 (no brand)
                if brand_id == 0:
                    relationships_skipped += 1
                    continue

                try:
                    # Find the brand by entity_id
                    brand = ProductBrand.objects.get(entity_id=brand_id)
                    
                    # Find the product by entity_id
                    product = Product.objects.get(entity_id=product_id)
                    
                    # Update the product's brand
                    product.brand = brand
                    product.save()
                    
                    relationships_processed += 1
                    self.stdout.write(self.style.SUCCESS(
                        f'Successfully linked brand "{brand.name}" to product "{product.name}"'
                    ))
                    
                except ProductBrand.DoesNotExist:
                    self.stdout.write(self.style.WARNING(
                        f'Brand with entity_id {brand_id} not found. Skipping relationship.'
                    ))
                    relationships_skipped += 1
                except Product.DoesNotExist:
                    self.stdout.write(self.style.WARNING(
                        f'Product with entity_id {product_id} not found. Skipping relationship.'
                    ))
                    relationships_skipped += 1
                except Exception as e:
                    self.stdout.write(self.style.ERROR(
                        f'Error processing relationship: {str(e)}'
                    ))
                    relationships_skipped += 1

            self.stdout.write(self.style.SUCCESS(
                f'Process completed. Processed: {relationships_processed}, Skipped: {relationships_skipped}'
            ))

        except FileNotFoundError:
            self.stdout.write(self.style.ERROR(f'File not found: {json_file}'))
        except json.JSONDecodeError:
            self.stdout.write(self.style.ERROR('Invalid JSON file format'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'An error occurred: {str(e)}'))
