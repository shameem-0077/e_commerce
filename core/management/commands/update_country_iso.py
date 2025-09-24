# countries/management/commands/update_country_iso.py
from django.core.management.base import BaseCommand
from core.models import Country
import pycountry


class Command(BaseCommand):
    help = "Update ISO codes for countries using pycountry"

    def handle(self, *args, **kwargs):
        updated = 0
        not_found = []

        for country in Country.objects.all():
            try:
                match = pycountry.countries.lookup(country.name)
                country.iso_code = match.alpha_2  # or alpha_3 if you prefer
                country.save(update_fields=["iso_code"])
                updated += 1
                self.stdout.write(self.style.SUCCESS(f"Updated: {country.name} -> {country.iso_code}"))
            except LookupError:
                not_found.append(country.name)
                self.stdout.write(self.style.WARNING(f"Not found: {country.name}"))

        self.stdout.write(self.style.SUCCESS(f"\n✅ Updated {updated} countries"))
        if not_found:
            self.stdout.write(self.style.ERROR(f"❌ Could not find {len(not_found)} countries: {not_found}"))
