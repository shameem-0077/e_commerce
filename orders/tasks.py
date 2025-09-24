import requests
import json
from datetime import datetime

from django.core.mail.backends.smtp import EmailBackend
from django.utils.timezone import make_aware
from django.db.models import Case, When, Value
from django.utils.timezone import now
from datetime import timedelta
from .models import Order, OrderItem, OrderItemStatusHistory  # Import your Order model
from mailqueue.models import MailerMessage
from django.conf import settings
import logging

logger = logging.getLogger(__name__)

def release_expired_reservations(user_pk=None, order_id=None):
    if order_id:
        expired_orders = Order.active_objects.filter(order_id=order_id, current_status="processing")
    elif not user_pk:
        expiration_time = now() - timedelta(minutes=15)  # 15-minute timeout
        expired_orders = Order.active_objects.filter(current_status="processing", created_at__lt=expiration_time)
    else:
        expired_orders = Order.active_objects.filter(current_status="processing", profile__pk=user_pk)

    for order in expired_orders:
        for item in order.orderitem_set.all():
            item.release_stock()  # Restore stock
            OrderItemStatusHistory.objects.create(order_item=item, status="Order not placed")
            OrderItemStatusHistory.objects.create(order_item=item, status="Restocked")
            item.status = "closed"
            item.save()
        order.current_status = "closed"
        order.save()

    return f"Released {len(expired_orders)} expired orders"


def update_order_statuses():
    shipped_orders = Order.active_objects.filter(
        current_status__in=["shipped", "arrived", "out_for_delivery"],
        tracking_number__isnull=False
    )
    order_tracking_numbers = list(shipped_orders.values_list("tracking_number", flat=True))

    if not order_tracking_numbers:
        return "No shipped orders to update."

    url = "https://online.nasxpress.com/webservice/GetTracking"
    headers = {
        "Content-Type": "application/json",
        "API-KEY": "4e70a1adb2ecc2d0eafff881b5975a78"
    }

    data = {"AwbNumber": order_tracking_numbers}
    response = requests.post(url, headers=headers, data=json.dumps(data))

    if response.status_code != 200:
        return f"Courier API call failed: {response.status_code} - {response.text}"

    response_data = response.json()
    if "TrackResponse" not in response_data:
        return "Invalid response from courier API."

    for shipment in response_data["TrackResponse"]:
        shipment_data = shipment.get("Shipment", {})
        awb_number = shipment_data.get("awb_number")
        if not awb_number:
            continue

        activity_list = shipment_data.get("Activity", [])
        if not activity_list:
            continue

        # ✅ Get latest activity only once
        for activity in activity_list:
            status = activity.get("status", "N/A")
            details = activity.get("details", "")
            current_status = f"{status} - {details}"

            try:
                order = Order.objects.get(tracking_number=awb_number)
            except Order.DoesNotExist:
                continue

            # ✅ Update order fields
            order.carrier_service_status = current_status
            order.carrier_service_response = shipment_data

            # ✅ Update based on status keywords
            if "Arrived at facility" in status:
                order.current_status = "arrived"
            elif "Out for Delivery" in status:
                order.current_status = "out_for_delivery"
            elif "Delivered" in status:
                order.current_status = "delivered"

            order.save()

            # ✅ Update order items
            shipped_order_items = OrderItem.active_objects.filter(
                order=order,
                status__in=["shipped", "arrived", "out_for_delivery"]
            )
            for order_item in shipped_order_items:
                order_item.status = order.current_status
                order_item.save()

    return "Order and OrderItem statuses updated successfully."


def update_one_order_status(order_id):
    try:
        shipped_order = Order.active_objects.get(
            order_id=order_id,
            tracking_number__isnull=False
        )
    except Order.DoesNotExist:
        return "Order not found or not eligible for tracking update."

    order_tracking_numbers = [shipped_order.tracking_number]

    url = "https://online.nasxpress.com/webservice/GetTracking"
    headers = {
        "Content-Type": "application/json",
        "API-KEY": "4e70a1adb2ecc2d0eafff881b5975a78"
    }
    data = {"AwbNumber": order_tracking_numbers}

    response = requests.post(url, headers=headers, data=json.dumps(data))

    if response.status_code != 200:
        print("Error:", response.status_code, response.text)
        return "Courier API call failed."

    response_data = response.json()
    if "TrackResponse" not in response_data:
        return "Invalid response from courier API."

    for shipment in response_data["TrackResponse"]:
        shipment_data = shipment.get("Shipment", {})
        awb_number = shipment_data.get("awb_number")
        if awb_number != shipped_order.tracking_number:
            continue

        activity_list = shipment_data.get("Activity", [])
        tracking_data = shipment_data

        for activity in activity_list:
            status = activity.get("status", "N/A")
            details = activity.get("details", "")
            current_status = f"{status} - {details}"

            shipped_order_items = OrderItem.active_objects.filter(order=shipped_order, status__in=["shipped", "arrived", "out_for_delivery"])
            for order_item in shipped_order_items:
                # Update current status logic
                if "Arrived at facility" in status:
                    shipped_order.current_status = "arrived"
                    order_item.status = "arrived"
                if "Out for Delivery" in status:
                    shipped_order.current_status = "out_for_delivery"
                    order_item.status = "out_for_delivery"
                if "Delivered" in status:
                    # if shipped_order.current_status == "shipped":
                    shipped_order.current_status = "delivered"
                    order_item.status = "delivered"

                order_item.save()

        # Optionally: store latest status for tracking display
        if activity_list:
            latest_activity = max(activity_list, key=lambda x: x.get("datetime", ""))
            status = latest_activity.get("status", "N/A")
            details = latest_activity.get("details", "N/A")
            shipped_order.carrier_service_status = f"{status} - {details}"
            shipped_order.carrier_service_response = tracking_data

        shipped_order.save()

    return "Order item status updated successfully."


def send_email_in_mailqueue(message_id, purpose="no-reply"):
    try:
        message = MailerMessage.objects.get(id=message_id)
        account = settings.EMAIL_ACCOUNTS.get(purpose)
        if not account:
            raise ValueError(f"No email account configured for purpose: {purpose}")

        # Monkey-patch: temporarily set Django's default backend
        settings.EMAIL_HOST_USER = account["EMAIL"]
        settings.EMAIL_HOST_PASSWORD = account["PASSWORD"]
        settings.DEFAULT_FROM_EMAIL = account["EMAIL"]

        logger.info(f"Sending email from {account['EMAIL']} to {message.to_address}")
        result = message._send()
        logger.info(f"Email send result: {result}")

    except Exception as e:
        logger.exception(f"Failed to send email with ID {message_id}: {e}")


