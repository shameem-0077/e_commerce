# yourapp/management/commands/tag_products.py
from django.core.management.base import BaseCommand
from products.models import Product
import re



class Command(BaseCommand):
    help = "Auto-tag products using KeyBERT"

    def handle(self, *args, **kwargs):
        pass
        # model = SentenceTransformer("all-mpnet-base-v2")
        # kw_model = KeyBERT(model)

        # products = Product.active_objects.filter(tags__isnull=True)
        # total_count = products.count()
        # self.stdout.write(f"total product count {total_count}")
        # updated_count = 0
        # for product in products:
        #     content = f"{product.name}"
        #     keywords = kw_model.extract_keywords(
        #         content,
        #         keyphrase_ngram_range=(1, 2),
        #         stop_words="english",
        #         use_mmr=True,
        #         use_maxsum=True,
        #         diversity=0.7,
        #         top_n=15,
        #     )  # Increase this number)
        #     tags = [word for word, score in keywords]

        #     if product.tags != tags:
        #         product.tags = tags
        #         product.save()
        #         self.stdout.write(self.style.SUCCESS(f"Updated tags for product {product.id}: {tags}"))
        #         updated_count += 1
        #         self.stdout.write(f"remaining count: {total_count - updated_count}")
        #     else:
        #         self.stdout.write(f"No tag changes for product {product.id}")
