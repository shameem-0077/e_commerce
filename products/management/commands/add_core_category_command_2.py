import json
from django.core.management.base import BaseCommand
from products.models import ProductCategory
from django.db import transaction

class Command(BaseCommand):
    help = 'Add hierarchical categories from a JSON file using the new ProductCategory model'

    def add_arguments(self, parser):
        parser.add_argument('json_file', type=str, help='Path to the JSON file containing category data')
        parser.add_argument('category_level', type=int, help='Which category level should add 0-5 levels available.')

    def create_categories_by_level(self, categories_data, level):
        """Create categories for a specific level"""
        created_categories = []
        for category_data in categories_data:
            if not isinstance(category_data, dict):
                continue

            try:
                level_value = int(category_data.get('level', 0))
                if level_value != level:
                    continue

                name = category_data.get('name', '').strip()
                entity_id = int(category_data.get('entity_id', 0))
                parent_id = int(category_data.get('parent_id', 0))
                icon_path = category_data.get('thumbnail', '').strip() if category_data.get('thumbnail', '') else None
                icon_path = f"products/categories/{icon_path}" if icon_path else None
                meta_title = category_data.get('meta_title', '').strip() if category_data.get('meta_title', '') else None
                meta_description = category_data.get('meta_description', '').strip() if category_data.get('meta_description', '') else None
                meta_keywords = category_data.get('meta_keywords', '').strip() if category_data.get('meta_keywords', '') else None

                if not name or entity_id == 0:
                    self.stdout.write(self.style.ERROR(f'Invalid category data: Name: {name}, Entity ID: {entity_id}'))
                    continue

                with transaction.atomic():
                    obj, created = ProductCategory.objects.get_or_create(
                        entity_id=entity_id,
                        defaults={
                            'name': name,
                            'icon': icon_path,
                            'meta_title': meta_title,
                            'meta_description': meta_description,
                            'meta_keywords': meta_keywords
                        }
                    )

                    if not created:
                        obj.name = name
                        obj.icon = icon_path
                        obj.meta_title = meta_title
                        obj.meta_description = meta_description
                        obj.meta_keywords = meta_keywords
                        obj.save()

                    created_categories.append({
                        'obj': obj,
                        'parent_id': parent_id,
                        'entity_id': entity_id
                    })

                    if created:
                        self.stdout.write(
                            self.style.SUCCESS(f'Created new level {level} category: {obj.name} (ID: {obj.entity_id}, Parent ID: {parent_id})')
                        )
                    else:
                        self.stdout.write(
                            self.style.WARNING(f'Updated existing level {level} category: {obj.name} (ID: {obj.entity_id}, Parent ID: {parent_id})')
                        )

            except (ValueError, TypeError) as e:
                self.stdout.write(self.style.ERROR(f'Error processing category data: {str(e)}'))
                continue

        return created_categories

    def set_parent_relationships(self, categories, parent_level_categories):
        """Set parent relationships for categories based on parent_id"""
        # Create a lookup dictionary for parent categories
        parent_lookup = {cat['entity_id']: cat['obj'] for cat in parent_level_categories}
        for category in categories:
            try:
                parent_id = category['parent_id']
                if parent_id > 0:
                    parent_category = parent_lookup.get(parent_id)
                    if parent_category:
                        with transaction.atomic():
                            category['obj'].parent = parent_category
                            category['obj'].save()
                            self.stdout.write(
                                self.style.SUCCESS(f'Set parent relationship: {category["obj"].name} (ID: {category["entity_id"]}) -> {parent_category.name} (ID: {parent_id})')
                            )
                    else:
                        self.stdout.write(
                            self.style.WARNING(f'Parent category not found for {category["obj"].name} (ID: {category["entity_id"]}, Parent ID: {parent_id})')
                        )
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Error setting parent relationship: {str(e)}'))
                continue

    def handle(self, *args, **options):
        json_file = options['json_file']
        category_level = options['category_level']
        
        try:
            with open(json_file, 'r', encoding='utf-8') as file:
                data = json.load(file)
        except FileNotFoundError:
            self.stdout.write(self.style.ERROR(f'File {json_file} not found'))
            return
        except json.JSONDecodeError:
            self.stdout.write(self.style.ERROR(f'Invalid JSON format in {json_file}'))
            return
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error reading file: {str(e)}'))
            return

        if not isinstance(data, dict) or 'catalog_category_flat_store_1' not in data:
            self.stdout.write(self.style.ERROR('Invalid JSON structure. Expected "catalog_category_flat_store_1" key'))
            return

        categories_data = data['catalog_category_flat_store_1']
        if not isinstance(categories_data, list):
            self.stdout.write(self.style.ERROR('Invalid JSON structure. Expected an array of categories'))
            return

        # Statistics counters
        stats = {
            'level_0': {'created': 0, 'updated': 0},
            'level_1': {'created': 0, 'updated': 0},
            'level_2': {'created': 0, 'updated': 0},
            'level_3': {'created': 0, 'updated': 0},
            'level_4': {'created': 0, 'updated': 0},
            'level_5': {'created': 0, 'updated': 0}
        }

        try:
            # Process categories level by level 
            self.stdout.write('\nProcessing Level 0 Categories (Top Level)...')
            level_0_categories = self.create_categories_by_level(categories_data, 0)
            stats['level_0']['created'] = len([c for c in level_0_categories if c['obj']._state.adding])
            stats['level_0']['updated'] = len(level_0_categories) - stats['level_0']['created']

            self.stdout.write('\nProcessing Level 1 Categories (Top Level)...')
            level_1_categories = self.create_categories_by_level(categories_data, 1)
            stats['level_1']['created'] = len([c for c in level_1_categories if c['obj']._state.adding])
            stats['level_1']['updated'] = len(level_1_categories) - stats['level_1']['created']

            self.stdout.write('\nProcessing Level 2 Categories (Top Level)...')
            level_2_categories = self.create_categories_by_level(categories_data, 2)
            stats['level_2']['created'] = len([c for c in level_2_categories if c['obj']._state.adding])
            stats['level_2']['updated'] = len(level_2_categories) - stats['level_2']['created']

            self.stdout.write('\nProcessing Level 3 Categories (Mid Level)...')
            level_3_categories = self.create_categories_by_level(categories_data, 3)
            stats['level_3']['created'] = len([c for c in level_3_categories if c['obj']._state.adding])
            stats['level_3']['updated'] = len(level_3_categories) - stats['level_3']['created']

            self.stdout.write('\nProcessing Level 4 Categories (Low Level)...')
            level_4_categories = self.create_categories_by_level(categories_data, 4)
            stats['level_4']['created'] = len([c for c in level_4_categories if c['obj']._state.adding])
            stats['level_4']['updated'] = len(level_4_categories) - stats['level_4']['created']

            self.stdout.write('\nProcessing Level 5 Categories (Low Level)...')
            level_5_categories = self.create_categories_by_level(categories_data, 5)
            stats['level_5']['created'] = len([c for c in level_5_categories if c['obj']._state.adding])
            stats['level_5']['updated'] = len(level_5_categories) - stats['level_5']['created'] 

            # Set parent relationships
            self.stdout.write('\nSetting parent relationships...')
            if category_level == 0:
                self.stdout.write('Setting Level 0 -> Level 1 relationships...')
                self.set_parent_relationships(level_0_categories, level_1_categories)
            elif category_level == 1:
                self.stdout.write('Setting Level 1 -> Level 2 relationships...')
                self.set_parent_relationships(level_1_categories, level_2_categories)
            elif category_level == 2:
                self.stdout.write('Setting Level 2 -> Level 3 relationships...')
                self.set_parent_relationships(level_2_categories, level_3_categories)
            elif category_level == 3:
                self.stdout.write('Setting Level 3 -> Level 2 relationships...')
                self.set_parent_relationships(level_3_categories, level_2_categories)
            elif category_level == 4:
                self.stdout.write('Setting Level 4 -> Level 3 relationships...')
                self.set_parent_relationships(level_4_categories, level_3_categories)
            elif category_level == 5:
                self.stdout.write('Setting Level 5 -> Level 4 relationships...')
                self.set_parent_relationships(level_5_categories, level_4_categories)
            else:
                self.stdout.write(self.style.ERROR(f'Category level not found'))

        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error during processing: {str(e)}'))
            return

        # Print final statistics
        self.stdout.write('\nProcessing Summary:')
        self.stdout.write('------------------')
        if category_level == 0:
            self.stdout.write(f'Level 0 (Top Level): {stats["level_0"]["created"]} created, {stats["level_0"]["updated"]} updated')
        elif category_level == 1:
            self.stdout.write(f'Level 1 (Top Level): {stats["level_1"]["created"]} created, {stats["level_1"]["updated"]} updated')
        elif category_level == 2:
            self.stdout.write(f'Level 2 (Top Level): {stats["level_2"]["created"]} created, {stats["level_2"]["updated"]} updated')
        elif category_level == 3:
            self.stdout.write(f'Level 3 (Mid Level): {stats["level_3"]["created"]} created, {stats["level_3"]["updated"]} updated')
        elif category_level == 4:
            self.stdout.write(f'Level 4 (Low Level): {stats["level_4"]["created"]} created, {stats["level_4"]["updated"]} updated')
        elif category_level == 5:
            self.stdout.write(f'Level 5 (Low Level): {stats["level_5"]["created"]} created, {stats["level_5"]["updated"]} updated')
        else:
            self.stdout.write(self.style.ERROR(f'Category level not found'))
