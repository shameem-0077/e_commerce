from django.utils import timezone
from django.db.models.signals import post_save, pre_save, post_delete
from django.dispatch import receiver
from mailqueue.models import MailerMessage

from .models import OrderItem, OrderItemStatusHistory, Order


@receiver(post_save, sender=OrderItem)
def handle_order_item_status(sender, instance, **kwargs):
    
    current_status = instance.get_status_display()
    order_status = OrderItemStatusHistory.objects.filter(
        order_item=instance,
        status=current_status
    )
    if not order_status:
        order_status, created = OrderItemStatusHistory.objects.get_or_create(order_item=instance, status=current_status)

    else:
        order_status.update(updated_at=timezone.now())
    # if not current_status in ["Delivered", "Restocked", "Out for delivery"]:


@receiver(post_delete, sender=OrderItem)
def restock_product_on_order_item_delete(sender, instance, **kwargs):
    instance.release_stock()
    MailerMessage.objects.filter(app=str(instance.order.order_id)).delete()


@receiver(post_save, sender=Order)
def handle_order_status(sender, instance, **kwargs):
    """
    When an Order status changes, update all related OrderItems' status histories.
    """
    current_status = instance.current_status
    if current_status == "completed":
        order_items = instance.orderitem_set.all()
        for item in order_items:
            item.status = current_status
            item.save()    