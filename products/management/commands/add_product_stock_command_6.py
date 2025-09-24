import json
from django.core.management.base import BaseCommand
from products.models import Product

class Command(BaseCommand):
    help = 'Add product stock from Magento JSON data'

    def add_arguments(self, parser):
        parser.add_argument('json_file', type=str, help='Path to the Magento JSON file')

    def handle(self, *args, **options):
        json_file_path = options['json_file']
        
        try:
            with open(json_file_path, 'r') as file:
                data = json.load(file)
                
            stock_items = data.get('cataloginventory_stock_item', [])
            
            for item in stock_items:
                product_id = item.get('product_id')
                qty = item.get('qty', 0)
                
                try:
                    product = Product.objects.get(entity_id=product_id)
                    product.base_stock = qty
                    product.save()
                    self.stdout.write(
                        self.style.SUCCESS(f'Successfully updated stock for product {product_id} to {qty}')
                    )
                except Product.DoesNotExist:
                    self.stdout.write(
                        self.style.WARNING(f'Product with entity_id {product_id} not found')
                    )
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error updating product {product_id}: {str(e)}')
                    )
                    
        except FileNotFoundError:
            self.stdout.write(
                self.style.ERROR(f'JSON file not found at {json_file_path}')
            )
        except json.JSONDecodeError:
            self.stdout.write(
                self.style.ERROR('Invalid JSON file format')
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'An error occurred: {str(e)}')
            )
