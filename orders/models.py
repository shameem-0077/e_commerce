from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils import timezone

from core.models import BaseModel, base_data
from core.middlewares import RequestMiddleware
from api.v1.orders.functions import generate_transaction_id


ORDER_STATUS_CHOICES = (
    ('processing', 'Processing'),
    ('completed', 'Order placed'),
    ('confirmed', 'Confirmed'),
    ('shipped', 'Shipped'),
    ('arrived', 'Arrived'),
    ('out_for_delivery', 'Out for delivery'),
    ('delivered', 'Delivered'),
    ('closed', 'Order not placed'),
    ('cancelled_by_seller', 'Cancelled by seller'),
)

ORDER_ITEM_CHOICES = (
    ('processing', 'Processing'),
    ('completed', 'Order placed'),
    ('confirmed', 'Confirmed'),
    ('shipped', 'Shipped'),
    ('arrived', 'Arrived'),
    ('out_for_delivery', 'Out for delivery'),
    ('delivered', 'Delivered'),
    ('cancelled_by_seller', 'Cancelled by seller'),
    ('cancel_requested', 'Cancel requested'),
    ('cancel_approved', 'Cancel approved'),
    ('cancel_rejected', 'Cancel rejected'),
    ('return_requested', 'Return requested'),
    ('return_approved', 'Return approved'),
    ('return_rejected', 'Return rejected'),
    ('replacement_requested', 'Replacement requested'),
    ('replacement_approved', 'Replacement approved'),
    ('replacement_rejected', 'Replacement rejected'),
    ('restocked', 'Restocked'),
    ('closed', 'Order not placed'),
)

TRANSACTION_PAYMENT_STATUS = (
    ('pending', 'Pending'),
    ('completed', 'Completed'),
    ('failed', 'Failed'),
)

INVOICE_STATUS_CHOICES = (
    ('pending', 'Pending'),
    ('paid', 'Paid'),
    ('overdue', 'Overdue'),
    ('cancelled', 'Cancelled'),
)


class Order(BaseModel):
    order_id = models.CharField(max_length=255, unique=True)
    profile = models.ForeignKey("users.Profile", on_delete=models.CASCADE)
    current_status = models.CharField(max_length=128, choices=ORDER_STATUS_CHOICES, default="processing")

    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_tax = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_shipping_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_with_tax = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    is_self_pickup = models.BooleanField(default=False)
    is_for_gift = models.BooleanField(default=False)
    shipping_address = models.JSONField(null=True, blank=True)
    billing_address = models.JSONField(null=True, blank=True)

    carrier = models.CharField(max_length=255, null=True, blank=True)
    tracking_number = models.CharField(max_length=255, unique=True, null=True, blank=True)
    estimated_delivery_date = models.DateTimeField(null=True, blank=True)
    is_cash_on_delivery = models.BooleanField(default=False)

    remarks = models.TextField(null=True, blank=True)

    carrier_service_response = models.JSONField(null=True, blank=True)
    carrier_service_status = models.CharField(max_length=255, null=True, blank=True)
    class Meta:
        db_table = 'orders_order'
        verbose_name = _('Order')
        verbose_name_plural = _('Orders')
        ordering = ('-created_at', )
    

    def active_order_items(self):
        """Return non-cancelled, active items."""
        return self.orderitem_set.filter(
            status__in=[
                "processing", "completed", "confirmed", "shipped",
                "out_for_delivery", "delivered",
                "return_approved", "replacement_approved"
            ]
        )
    
    def cancelled_by_seller_order_items(self):
        """Return cancelled items."""
        return self.orderitem_set.filter(
            status__in=[
                "cancelled_by_seller",
            ]
        )
    
    @classmethod
    def generate_order_id(cls):
        # Get the last order ID
        last_order = cls.objects.all().order_by('-order_id').first()
        
        if last_order:
            last_order_id = int(last_order.order_id)
        else:
            last_order_id = 0
        
        # Generate the next order ID (sequential)
        new_order_id = last_order_id + 1

        # Format the new order ID to be 10 digits long, padded with leading zeros
        return f"{new_order_id:010d}"

    def get_total_price_without_tax(self):
        """Release reserved stock back to the product if order is canceled/expired."""
        return abs(self.total_price - self.total_tax)
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request)
        except:
            pass

        if not self.order_id:
            self.order_id = self.generate_order_id()

        super(Order, self).save(*args, **kwargs)
    
    def __str__(self):
        return self.order_id


class OrderItem(BaseModel):
    order = models.ForeignKey("orders.Order", on_delete=models.CASCADE)
    product = models.ForeignKey("products.Product", on_delete=models.CASCADE)
    price = models.DecimalField(default=0.0, max_digits=10, decimal_places=2)
    tax = models.DecimalField(default=0.0, max_digits=10, decimal_places=2)
    discount = models.DecimalField(default=0.0, max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()
    sku_code = models.CharField(max_length=255)
    status = models.CharField(max_length=128, choices=ORDER_ITEM_CHOICES, default="processing")

    remarks = models.TextField(null=True, blank=True)


    class Meta:
        db_table = 'orders_order_item'
        verbose_name = _('Order item')
        verbose_name_plural = _('Order items')
    
    def release_stock(self):
        """Release reserved stock back to the product if order is canceled/expired."""
        self.product.base_stock = models.F('base_stock') + self.quantity
        self.product.save(update_fields=['base_stock'])
    
    def total_amount(self):
        """Release reserved stock back to the product if order is canceled/expired."""
        return self.price * self.quantity
    
    def total_tax(self):
        """Release reserved stock back to the product if order is canceled/expired."""
        return self.tax * self.quantity
    
    def total_discount(self):
        """Release reserved stock back to the product if order is canceled/expired."""
        return self.discount * self.quantity
    
    def total_amount_without_tax(self):
        """Release reserved stock back to the product if order is canceled/expired."""
        return abs(self.total_amount() - self.total_tax())

    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request)
        except:
            pass

        super(OrderItem, self).save(*args, **kwargs)
    
    def __str__(self):
        return str(self.pk)


class Transaction(BaseModel):
    order = models.ForeignKey("orders.Order", on_delete=models.CASCADE)
    transaction_id = models.CharField(max_length=255, null=True, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_gateway = models.CharField(max_length=255)
    status = models.CharField(max_length=128, choices=TRANSACTION_PAYMENT_STATUS, default="pending")
    transaction_response = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = 'orders_transaction'
        verbose_name = _('Order transaction')
        verbose_name_plural = _('Order transactions')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request)
        except:
            pass

        if not self.transaction_id:
            self.transaction_id = generate_transaction_id()

        super(Transaction, self).save(*args, **kwargs)
    
    def __str__(self):
        return str(self.pk)


class ReturnReplacement(BaseModel):
    order_item = models.ForeignKey("orders.OrderItem", on_delete=models.CASCADE)
    is_return_request = models.BooleanField(default=False)
    is_replacement_request = models.BooleanField(default=False)
    return_reason = models.TextField(null=True, blank=True)
    is_refund_requested = models.BooleanField(default=False)
    is_replacement_requested = models.BooleanField(default=False)

    is_approved = models.BooleanField(default=False)

    class Meta:
        db_table = 'orders_return replacement'
        verbose_name = _('Return and replacement')
        verbose_name_plural = _('Return and replacements')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request)
        except:
            pass

        super(ReturnReplacement, self).save(*args, **kwargs)
    
    def __str__(self):
        return str(self.pk)


class Invoice(BaseModel):
    order = models.OneToOneField("orders.Order", on_delete=models.CASCADE, related_name="invoice")
    invoice_number = models.CharField(max_length=255, unique=True)
    status = models.CharField(max_length=128, choices=INVOICE_STATUS_CHOICES, default="pending")
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    due_date = models.DateTimeField(null=True, blank=True)
    paid_date = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'orders_invoice'
        verbose_name = _('Invoice')
        verbose_name_plural = _('Invoices')
    
    @classmethod
    def generate_invoice_number(cls):
        # Get the last invoice number
        last_invoice = cls.objects.all().order_by('-invoice_number').first()
        
        if last_invoice:
            last_number = int(last_invoice.invoice_number)
        else:
            last_number = 0
        
        # Generate the next invoice number (sequential)
        new_number = last_number + 1

        # Format the new invoice number to be 10 digits long, padded with leading zeros
        return f"INV{new_number:010d}"
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request)
        except:
            pass

        if not self.invoice_number:
            self.invoice_number = self.generate_invoice_number()

        if not self.total_amount and self.order:
            self.total_amount = self.order.total_with_tax

        super(Invoice, self).save(*args, **kwargs)
    
    def __str__(self):
        return self.invoice_number


class OrderItemStatusHistory(BaseModel):
    order_item = models.ForeignKey("orders.OrderItem", on_delete=models.CASCADE, related_name="order_item_status_histories")
    status = models.CharField(max_length=128)
    source = models.CharField(max_length=50, default="system") 

    class Meta:
        db_table = 'orders_order_item_status_history'
        verbose_name = _('Order item status history')
        verbose_name_plural = _('Order item status histories')
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            base_data(self, request)
        except:
            pass

        super(OrderItemStatusHistory, self).save(*args, **kwargs)
    
    def __str__(self):
        return str(self.pk)

