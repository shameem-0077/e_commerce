from django.contrib import admin
from orders.models import Order, OrderItem, Transaction, ReturnReplacement, Invoice, OrderItemStatusHistory

# Register your models here.
@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "order_id",
        "profile",
        "current_status",
        "total_price",
        "is_self_pickup",
    )


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "order",
        "product",
        "quantity",
        "sku_code",
    )

@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "order",
        "transaction_id",
        "amount",
        "payment_gateway",
        "status",
    )


@admin.register(ReturnReplacement)
class ReturnReplacementAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "order_item",
        "is_return_request",
        "is_replacement_request",
    )


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "invoice_number",
        "order",
        "status",
        "total_amount",
        "due_date",
        "paid_date",
    )
    list_filter = ("status", "due_date", "paid_date")
    search_fields = ("invoice_number", "order__order_id")


@admin.register(OrderItemStatusHistory)
class OrderItemStatusHistoryAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "order_item",
        "status",
    )
    search_fields = ("order_item__pk", )