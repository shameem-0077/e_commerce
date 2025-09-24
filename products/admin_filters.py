from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from .models import *


class DiscountFilter(admin.SimpleListFilter):
    title = _('Discount') 
    parameter_name = 'discount'

    def lookups(self, request, model_admin):
        discounts = Discount.active_objects.all()
        return [(discount.pk, discount.name) for discount in discounts]

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(discount__id=self.value())
        return queryset