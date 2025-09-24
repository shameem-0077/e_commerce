from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils.translation import gettext_lazy as _

from core.middlewares import RequestMiddleware
from core.models import BaseModel

from core.functions import base_data


class ProductReview(BaseModel):
    product = models.ForeignKey("products.Product", on_delete=models.CASCADE)
    profile = models.ForeignKey("users.Profile", on_delete=models.CASCADE)
    rating = models.IntegerField(default=0, validators=[MinValueValidator(1), MaxValueValidator(5)])
    title = models.CharField(max_length=255)
    review = models.TextField()
    is_approved = models.BooleanField(default=False)


    class Meta:
        db_table = 'ratings_product_review'
        verbose_name = _('Product review')
        verbose_name_plural = _('Product reviews')
        ordering = ('-created_at',)
    
    def save(self, request=None, *args, **kwargs):
        try:
            request = RequestMiddleware(get_response=None)
            request = request.thread_local.current_request
            
            base_data(self, request)
        except:
            pass

        super(ProductReview, self).save(*args, **kwargs)

