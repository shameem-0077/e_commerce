from django.db.models.signals import m2m_changed, post_save, post_delete, pre_save
from django.dispatch import receiver
from django.conf import settings
from django.contrib import messages

from .models import Discount, Product, ProductBadge
from core.functions import get_gmc_service




# @receiver(post_save, sender=Discount)
# def update_badges_on_discount_save(sender, instance, **kwargs):
#     # Check if the discount values have changed
#     if instance.pk:
#         _update_product_badges(instance)
#     else:
#         # New discount instance, update badges for the first time
#         _update_product_badges(instance)


# def _update_product_badges(discount_instance):
#     badge = None
#     if discount_instance.discount_percentage:
#         badge = f"Save {discount_instance.discount_percentage}%"
#     elif discount_instance.discount_amount:
#         badge = f"Save {discount_instance.discount_amount}/-"

#     # Update the badge for all products linked to this discount
#     if badge:
#         badge, created = ProductBadge.objects.get_or_create(name=badge)
#         discount_instance.products.badges.add(badge)
#     else:
#         pass
#         # If no badge is set, clear the badge for all related products
#         # discount_instance.products.badges.clear()


# @receiver(m2m_changed, sender=Discount.products.through)
# def update_product_badge(sender, instance, action, reverse, model, pk_set, **kwargs):
#     if action == 'post_remove':
#         products_removed = Product.objects.filter(pk__in=pk_set)
#         products_removed.update(badges=None)

#     elif action == 'post_add':
#         _update_product_badges(instance)


# @receiver(pre_save, sender=Product)
# def add_product_tags(sender, instance, **kwargs):
#     if instance.pk:
#         try:
#             old_instance = Product.objects.get(pk=instance.pk)
#             if old_instance.name == instance.name:
#                 return  # No change in name, skip tagging
#             else:
#                 model = SentenceTransformer("all-mpnet-base-v2")
#                 kw_model = KeyBERT(model)

#                 content = f"{instance.name}"
#                 keywords = kw_model.extract_keywords(
#                     content,
#                     keyphrase_ngram_range=(1, 2),
#                     stop_words="english",
#                     use_mmr=True,
#                     use_maxsum=True,
#                     diversity=0.7,
#                     top_n=15,
#                 )  # Increase this number)
#                 tags = [word for word, score in keywords]

#                 instance.tags = tags
#         except Product.DoesNotExist:
#             pass  # In case it doesn't exist yet (new object)


# @receiver(post_save, sender=Product)
# def add_or_update_to_opensearch(sender, instance, **kwargs):
#     if instance.is_active:
#         client = get_opensearch_client()

#         doc = {
#             "name": instance.name,
#             "description": instance.description,
#             "category": list(instance.categories.values_list('name', flat=True)),
#             "price": float(instance.price) if instance.price else "",
#             "tags": instance.tags,
#             "suggest": {
#                 "input": [
#                     instance.name,
#                     instance.tags,
#                     *instance.categories.values_list('name', flat=True),
#                 ],
#                 "weight": 10  # or a dynamic score based on rating/popularity
#             }
#         }

#         client.index(index="products", id=instance.id, body=doc)
#     else:
#         try:
#             client.delete(index="products", id=instance.id)
#         except NotFoundError:
#             pass  # Already deleted


# @receiver(post_delete, sender=Product)
# def delete_from_opensearch(sender, instance, **kwargs):
#     client = get_opensearch_client()
#     try:
#         client.delete(index="products", id=instance.id)
#     except NotFoundError:
#         pass  # Already deleted

# @receiver(post_save, sender=Product)
# def add_or_update_to_gmc(sender, instance, **kwargs):
#     if not settings.DEBUG:
#         if getattr(instance, "_is_from_product_form", False):
#             service = get_gmc_service()

#             attachments = list(instance.product_attachments.all())
#             primary_attachment = next((att for att in attachments if att.is_primary), None)
#             additional_image_links = [
#                 att.attachment.url for att in attachments if not att.is_primary and att.attachment
#             ]
            
#             required_fields = [
#                 attachments, instance.sku, instance.name, instance.meta_description, instance.slug
#             ]
#             if any(field is None for field in required_fields):
#                 # At least one required field is missing
#                 print("One or more required fields are missing")
#             else:
#                 product_data = {
#                     "offerId": instance.sku,  # unique ID
#                     "title": (instance.name)[:150],
#                     "description": (instance.meta_description or "")[:5000],
#                     "link": f"https://www.adarccomputer.com/product/{instance.slug}/",
#                     "imageLink": primary_attachment.attachment.url if primary_attachment else "",
#                     "additionalImageLinks": additional_image_links,
#                     "availability": "in stock" if (instance.base_stock or 0) > 0 else "out of stock",
#                     "condition": "new",
#                     "channel": "online",
#                     "contentLanguage": "en",     # REQUIRED
#                     "targetCountry": "AE",       # REQUIRED (example: AE for UAE)
#                     "price": {
#                         "value": str(instance.get_current_price()),
#                         "currency": "AED",
#                     },
#                     "brand": instance.brand.name if instance.brand else "Generic",
#                     "gtin": instance.ean_number if instance.ean_number else "",
#                 }

#                 try:
#                     request = service.products().insert(
#                         merchantId=settings.GOOGLE_MERCHANT_ID, body=product_data
#                     )
#                     response = request.execute()
#                     print(response, "response====")
#                 except Exception as e:
#                     print(f"✘ Failed for {instance.name}: {str(e)}")
#         else:
#             print("Product saved from somewhere else")


# @receiver(post_delete, sender=Product)
# def remove_from_gmc(sender, instance, **kwargs):
#     """
#     Deletes the product from Google Merchant Center when it's deleted in Django.
#     """
#     if not settings.DEBUG:
#         service = get_gmc_service()
        
#         try:
#             request = service.products().delete(
#                 merchantId=settings.GOOGLE_MERCHANT_ID,
#                 productId=f"online:AE:{instance.sku}"  # format: channel:targetCountry:offerId
#             )
#             response = request.execute()
#             print(f"✔ Deleted {instance.name} from GMC:", response)
#         except Exception as e:
#             print(f"✘ Failed to delete {instance.name} from GMC: {str(e)}")