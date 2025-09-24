from django.core.management.base import BaseCommand
from django.utils import timezone
from products.models import ProductBrand
import json
import os
from django.conf import settings


class Command(BaseCommand):
    help = 'Add brands from JSON data'

    def add_arguments(self, parser):
        parser.add_argument('json_file', type=str, help='Path to the JSON file containing brand data')

    def handle(self, *args, **options):
        json_file = options['json_file']
        
        try:
            with open(json_file, 'r', encoding='utf-8') as file:
                data = json.load(file)
                
            if 'rokanthemes_brand' not in data:
                self.stdout.write(self.style.ERROR('Invalid JSON format. Expected "rokanthemes_brand" key.'))
                return

            brands_data = data['rokanthemes_brand']
            brands_created = 0
            brands_updated = 0

            for brand_data in brands_data:
                brand_id = brand_data.get('brand_id')
                defaults = {
                    'name': brand_data.get('name'),
                    'icon': f"products/brands/{brand_data.get('image')}" if brand_data.get('image', None) else None,
                }

                # Remove None values from defaults
                defaults = {k: v for k, v in defaults.items() if v is not None}

                brand, created = ProductBrand.objects.update_or_create(
                    entity_id=brand_id,
                    defaults=defaults
                )

                if created:
                    brands_created += 1
                    self.stdout.write(self.style.SUCCESS(f'Successfully created brand: {brand.name}'))
                else:
                    brands_updated += 1
                    self.stdout.write(self.style.SUCCESS(f'Successfully updated brand: {brand.name}'))

            self.stdout.write(self.style.SUCCESS(
                f'Brand import completed. Created: {brands_created}, Updated: {brands_updated}'
            ))

        except FileNotFoundError:
            self.stdout.write(self.style.ERROR(f'File not found: {json_file}'))
        except json.JSONDecodeError:
            self.stdout.write(self.style.ERROR('Invalid JSON file format'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'An error occurred: {str(e)}')) 