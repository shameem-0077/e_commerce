from django.core.management.base import BaseCommand
from products.models import Product
from core.models import TaxRule
from django.db.models import Q

class Command(BaseCommand):
    help = 'Adds the first tax rule to products that don\'t have one'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes',
        )

    def handle(self, *args, **options):
        # Get the first tax rule
        try:
            tax_rule = TaxRule.objects.first()
            if not tax_rule:
                self.stdout.write(self.style.ERROR('No tax rules found in the database'))
                return
        except TaxRule.DoesNotExist:
            self.stdout.write(self.style.ERROR('No tax rules found in the database'))
            return

        # Get products without tax rule
        products = Product.objects.filter(tax_rule__isnull=True)

        if not products.exists():
            self.stdout.write(self.style.SUCCESS('No products found without tax rule'))
            return

        self.stdout.write(f'Found {products.count()} products without tax rule')
        self.stdout.write(f'Will assign tax rule: {tax_rule.name} ({tax_rule.tax_percentage}%)')

        if options['dry_run']:
            self.stdout.write(self.style.WARNING('Dry run - no changes will be made'))
            return

        # Update products
        updated_count = products.update(tax_rule=tax_rule)
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully updated {updated_count} products with tax rule: {tax_rule.name}'
            )
        )
