from django.core.management.base import BaseCommand
from django.utils import timezone
from core.models import Country
import json
import os
from django.conf import settings


class Command(BaseCommand):
    help = 'Add countries from JSON data'

    def add_arguments(self, parser):
        parser.add_argument('json_file', type=str, help='Path to the JSON file containing country data')
        parser.add_argument(
            '--update-existing',
            action='store_true',
            help='Update existing countries if they already exist',
        )

    def handle(self, *args, **options):
        json_file = options['json_file']
        update_existing = options['update_existing']
        
        try:
            with open(json_file, 'r', encoding='utf-8') as file:
                data = json.load(file)
                
            if not isinstance(data, list):
                self.stdout.write(self.style.ERROR('Invalid JSON format. Expected a list of country objects.'))
                return

            countries_created = 0
            countries_updated = 0
            countries_skipped = 0

            for country_data in data:
                # Handle Django fixture format
                if 'model' in country_data and 'fields' in country_data:
                    fields = country_data['fields']
                    pk = country_data.get('pk')
                else:
                    # Handle direct format
                    fields = country_data
                    pk = None

                # Extract country data
                name = fields.get('name')
                web_code = fields.get('web_code')
                country_code = fields.get('country_code')
                flag_path = fields.get('flag')
                phone_code = fields.get('phone_code')
                phone_number_length = fields.get('phone_number_length')
                is_active = fields.get('is_active', True)

                if not name or not web_code:
                    self.stdout.write(self.style.WARNING(f'Skipping country with missing name or web_code: {fields}'))
                    countries_skipped += 1
                    continue

                # Prepare defaults for update_or_create
                defaults = {
                    'name': name,
                    'web_code': web_code,
                    'phone_code': phone_code,
                    'phone_number_length': phone_number_length,
                    'is_active': is_active,
                }

                # Handle flag file path - update to match model's upload_to path
                if flag_path:
                    # Remove 'countries/flags/' prefix and add 'core/countries/flags/' prefix
                    if flag_path.startswith('countries/flags/'):
                        flag_filename = flag_path.replace('countries/flags/', '')
                        defaults['flag'] = f'core/countries/flags/{flag_filename}'
                    else:
                        defaults['flag'] = f'core/countries/flags/{flag_path}'

                # Remove None values from defaults
                defaults = {k: v for k, v in defaults.items() if v is not None}

                # Try to find existing country by web_code or name
                existing_country = None
                if pk:
                    try:
                        existing_country = Country.objects.get(pk=pk)
                    except Country.DoesNotExist:
                        pass
                
                if not existing_country:
                    existing_country = Country.objects.filter(web_code=web_code).first()
                
                if not existing_country:
                    existing_country = Country.objects.filter(name=name).first()

                if existing_country and not update_existing:
                    self.stdout.write(self.style.WARNING(f'Country already exists: {name} (web_code: {web_code}). Use --update-existing to update.'))
                    countries_skipped += 1
                    continue

                if existing_country:
                    # Update existing country
                    for key, value in defaults.items():
                        setattr(existing_country, key, value)
                    existing_country.save()
                    countries_updated += 1
                    self.stdout.write(self.style.SUCCESS(f'Successfully updated country: {name}'))
                else:
                    # Create new country
                    country = Country.objects.create(**defaults)
                    countries_created += 1
                    self.stdout.write(self.style.SUCCESS(f'Successfully created country: {name}'))

            self.stdout.write(self.style.SUCCESS(
                f'Country import completed. Created: {countries_created}, Updated: {countries_updated}, Skipped: {countries_skipped}'
            ))

        except FileNotFoundError:
            self.stdout.write(self.style.ERROR(f'File not found: {json_file}'))
        except json.JSONDecodeError:
            self.stdout.write(self.style.ERROR('Invalid JSON file format'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'An error occurred: {str(e)}'))
