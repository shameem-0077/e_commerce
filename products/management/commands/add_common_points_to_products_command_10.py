from django.core.management.base import BaseCommand
from products.models import Product, ProductCommonData

class Command(BaseCommand):
    help = 'Adds the common points to products that don\'t have one'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes',
        )

    def handle(self, *args, **options):
        # Get products without common points
        common_points = ProductCommonData.active_objects.all()
        products = Product.objects.filter(common_points__isnull=True)

        if not products.exists():
            self.stdout.write(self.style.SUCCESS('No products found without common points'))
            return

        self.stdout.write(f'Found {products.count()} products without common points')

        if options['dry_run']:
            self.stdout.write(self.style.WARNING('Dry run - no changes will be made'))
            return

        # Update products
        for product in products:
            product.common_points.set(common_points)
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully updated {products.count()} products with common points'
            )
        )
