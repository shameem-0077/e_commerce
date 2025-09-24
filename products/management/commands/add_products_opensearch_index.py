from django.core.management.base import BaseCommand
from opensearchpy.helpers import bulk
from products.models import Product
from products.opensearch_client import get_opensearch_client  # assuming you have this helper


class Command(BaseCommand):
    help = "Bulk index all products into OpenSearch"

    def handle(self, *args, **options):
        client = get_opensearch_client()

        self.stdout.write(self.style.NOTICE("Preparing bulk index actions..."))

        actions = [
            {
                "_index": "products",
                "_id": product.id,
                "_source": {
                    "name": product.name,
                    "description": product.description,
                    "category": list(product.categories.values_list('name', flat=True)),
                    "price": float(product.price) if product.price else "",
                    "tags": product.tags if product.tags else [],
                    "suggest": {
                        "input": [
                            product.name,
                            *product.tags,
                            *product.categories.values_list('name', flat=True),
                        ],
                        "weight": 10  # or a dynamic score based on rating/popularity
                    }
                }
            }
            for product in Product.active_objects.all()
        ]

        if not actions:
            self.stdout.write(self.style.WARNING("No products found to index."))
            return

        success, failed = bulk(client, actions)

        self.stdout.write(self.style.SUCCESS(f"Indexed {success} products"))
        if failed:
            self.stdout.write(self.style.ERROR(f"Failed items: {failed}"))
