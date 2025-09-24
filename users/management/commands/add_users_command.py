import json
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from users.models import Profile

class Command(BaseCommand):
    help = 'Add users from a JSON file'

    def add_arguments(self, parser):
        parser.add_argument('json_file', type=str, help='Path to the JSON file containing user data')

    def handle(self, *args, **options):
        json_file = options['json_file']
        
        try:
            with open(json_file, 'r') as file:
                data = json.load(file)
        except FileNotFoundError:
            self.stdout.write(self.style.ERROR(f'File {json_file} not found'))
            return
        except json.JSONDecodeError:
            self.stdout.write(self.style.ERROR(f'Invalid JSON format in {json_file}'))
            return

        # Handle different possible JSON structures
        if isinstance(data, dict):
            # If it's a dictionary, try to find the users list
            if 'users' in data:
                users_data = data['users']
            elif 'data' in data:
                users_data = data['data']
            else:
                # If no obvious key, try to find any list in the dictionary
                users_data = next((v for v in data.values() if isinstance(v, list)), None)
                if not users_data:
                    self.stdout.write(self.style.ERROR('Could not find user data in JSON file'))
                    return
        elif isinstance(data, list):
            users_data = data
        else:
            self.stdout.write(self.style.ERROR('Invalid JSON structure'))
            return

        for index, user_data in enumerate(users_data):
            try:
                if not isinstance(user_data, dict):
                    self.stdout.write(self.style.ERROR(f'User data at index {index} is not a dictionary'))
                    continue

                # Get email and use it as username
                email = user_data.get('email')
                if not email:
                    self.stdout.write(self.style.ERROR(f'No email found for user at index {index}'))
                    continue

                # Create or update User
                user, created = User.objects.get_or_create(
                    username=email,
                    defaults={
                        'email': email,
                        'first_name': user_data.get('first_name', ''),
                        'last_name': user_data.get('last_name', ''),
                        'is_active': user_data.get('is_active', True)
                    }
                )

                if not created:
                    self.stdout.write(self.style.WARNING(f'User {user.username} already exists, updating...'))
                    user.email = email
                    user.first_name = user_data.get('first_name', user.first_name)
                    user.last_name = user_data.get('last_name', user.last_name)
                    user.is_active = user_data.get('is_active', user.is_active)
                    user.save()

                user.set_unusable_password()
                user.save()

                # Create or update Profile
                profile, profile_created = Profile.objects.get_or_create(
                    user=user,
                    defaults={
                        'name': user_data.get('name', ''),
                        'phone': user_data.get('phone', ''),
                    }
                )

                if not profile_created:
                    profile.name = user_data.get('name', profile.name)
                    profile.phone = user_data.get('phone', profile.phone)
                    profile.save()

                self.stdout.write(self.style.SUCCESS(f'Successfully processed user {user.username}'))

            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Error processing user at index {index}: {str(e)}'))
                self.stdout.write(self.style.ERROR(f'User data: {user_data}'))
                continue

        self.stdout.write(self.style.SUCCESS('Finished processing all users'))
