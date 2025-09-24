import uuid
from django.contrib.auth.models import User
from django.utils.translation import gettext_lazy as _
from django.db import models

from core.middlewares import RequestMiddleware
from core.models import BaseModel, Region, Country
from core.functions import base_data


ADDRESS_CHOICES = (
    ('billing', 'Billing'),
    ('shipping', 'Shipping'),
)


class Profile(BaseModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    name = models.CharField(max_length=158, null=True, blank=True)
    photo = models.ImageField(upload_to='user/profiles/', null=True, blank=True)
    phone = models.CharField(max_length=21, null=True, blank=True)
    region = models.ForeignKey(Region, on_delete=models.PROTECT, null=True, blank=True, related_name='profiles')
    country = models.ForeignKey("core.Country", on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        db_table = 'users_profile'
        verbose_name = _('Profile')
        verbose_name_plural = _('Profiles')


    @property
    def full_name(self):
        full_name = getattr(self.user, "first_name", "") + getattr(self.user, "last_name", "")
        return full_name

    def __str__(self):
        return self.full_name


class Address(BaseModel):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='addresses')
    full_name = models.CharField(max_length=158, null=True, blank=True)
    telephone = models.CharField(max_length=58, null=True, blank=True)
    street_address = models.TextField()
    apartment_address = models.TextField()
    building_name = models.CharField(max_length=158, null=True, blank=True)
    postal_code = models.CharField(max_length=20, null=True, blank=True)
    country = models.ForeignKey(Country, on_delete=models.PROTECT, related_name='country_addresses', null=True, blank=True)
    region = models.ForeignKey(Region, on_delete=models.PROTECT, related_name='region_addresses', null=True, blank=True)
    city = models.CharField(max_length=255, null=True, blank=True)
    address_type = models.CharField(max_length=28, choices=ADDRESS_CHOICES, default='shipping')
    is_default = models.BooleanField(default=False)

    class Meta:
        db_table = 'users_address'
        verbose_name = _('Address')
        verbose_name_plural = _('Addresses')

    def set_as_default(self):
        Address.objects.filter(profile=self.profile, address_type=self.address_type, is_default=True).update(is_default=False)
        self.is_default = True
        self.save()

    @classmethod
    def get_default_address(cls, profile, address_type):
        return cls.objects.filter(profile=profile, address_type=address_type, is_default=True).first()

    def full_address(self):
        return f"{self.apartment_address}, {self.street_address}, {self.city}, {self.country}, {self.postal_code}"

    def __str__(self):
        return f"{self.apartment_address}, {self.street_address}, {self.city}, {self.country}, {self.postal_code}"