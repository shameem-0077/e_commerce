from django import template
import json

from orders.models import OrderItem

register = template.Library()

@register.filter
def multiply(value, arg):
    """Multiply the value by the arg"""
    try:
        return float(value) * float(arg)
    except (ValueError, TypeError):
        return ''


@register.filter
def subtract(value, arg):
    return value - arg

@register.filter
def sum_total(value):
    # your logic here
    return sum(x.total_with_tax for x in value)


@register.filter
def values_list(queryset, field):
    return [getattr(obj, field) for obj in queryset]

@register.filter
def status_list(qs):
    return json.dumps(list(qs.values_list("status", flat=True)))

@register.simple_tag
def get_status_choices():
    return OrderItem._meta.get_field("status").choices

@register.filter
def status_in_history(order_item, status_value):
    """Check if a status value exists in the order item's status history"""
    return order_item.order_item_status_histories.filter(status__istartswith=status_value).exists()
    