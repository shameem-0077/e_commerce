from django.core.management.base import BaseCommand
from products.models import Product, ProductAttachment
import json

class Command(BaseCommand):
    help = 'Add product attachments from JSON files'

    def add_arguments(self, parser):
        parser.add_argument('gallery_file', type=str, help='Path to the catalog_product_entity_media_gallery JSON file')
        parser.add_argument('value_file', type=str, help='Path to the catalog_product_entity_media_gallery_value JSON file')

    def handle(self, *args, **options):
        gallery_file = options['gallery_file']
        value_file = options['value_file']

        # Load gallery data (contains image paths)
        with open(gallery_file, 'r') as f:
            gallery_data = json.load(f)

        # Load value data (contains value_id to entity_id mapping)
        with open(value_file, 'r') as f:
            value_data = json.load(f)

        # Create mapping of value_id to entity_id
        value_id_to_entity_id = {
            item['value_id']: item['entity_id']
            for item in value_data['catalog_product_entity_media_gallery_value']
        }

        # Create mapping of value_id to image path
        value_id_to_image = {
            item['value_id']: item['value']
            for item in gallery_data['catalog_product_entity_media_gallery']
        }

        processed_count = 0
        error_count = 0

        # Delete existing non-primary attachments
        ProductAttachment.objects.filter(is_primary=False).delete()

        # Process each value_id mapping
        for value_id, entity_id in value_id_to_entity_id.items():
            try:
                # Get image path for this value_id
                image_path = value_id_to_image.get(value_id)
                if not image_path:
                    continue

                # Format the image path
                image_path = f"products/product-attachments{image_path}"

                # Find the product using entity_id as entity_id
                try:
                    product = Product.objects.get(entity_id=entity_id)
                except Product.DoesNotExist:
                    error_count += 1
                    continue

                # Create the attachment
                attachment = ProductAttachment.objects.create(
                    product=product,
                    attachment_type='image',
                    attachment=image_path,
                )

                processed_count += 1
                self.stdout.write(self.style.SUCCESS(f'Created attachment for product {product.name}'))

            except Exception as e:
                error_count += 1
                continue

        self.stdout.write(self.style.SUCCESS(f'Finished processing attachments. Processed: {processed_count}, Errors: {error_count}'))
