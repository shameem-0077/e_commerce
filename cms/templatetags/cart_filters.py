from django import template
from decimal import Decimal

register = template.Library()

@register.filter
def cart_subtotal(cart):
    """Calculate the subtotal of all cart items"""
    total = Decimal('0.00')
    for item in cart.cartitem_set.all():
        total += item.total_amount()
    return total

@register.filter
def cart_tax_total(cart):
    """Calculate the total tax of all cart items"""
    total = Decimal('0.00')
    for item in cart.cartitem_set.all():
        total += item.total_tax()
    return total

@register.filter
def cart_discount_total(cart):
    """Calculate the total discount of all cart items"""
    total = Decimal('0.00')
    for item in cart.cartitem_set.all():
        total += item.total_discount()
    return total

@register.filter
def cart_shipping_cost(cart):
    """Calculate shipping cost based on cart subtotal"""
    subtotal = cart_subtotal(cart)
    if subtotal >= Decimal('500.00'):
        return Decimal('0.00')
    return Decimal('14.00')

@register.filter
def cart_grand_total(cart):
    """Calculate the grand total including tax, shipping, and discount"""
    subtotal = cart_subtotal(cart)
    tax = cart_tax_total(cart)
    shipping = cart_shipping_cost(cart)
    discount = cart_discount_total(cart)
    
    return subtotal + tax + shipping - discount
