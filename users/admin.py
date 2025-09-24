from django.contrib import admin
from .models import *


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('pk', 'user', 'phone', 'region',)
    raw_id_fields = ['user', 'region']


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ('pk', 'profile', 'city', 'street_address', 'postal_code')
    raw_id_fields = ['profile',]

