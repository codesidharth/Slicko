from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import Review
from .services import recalculate_product_rating


@receiver(pre_save, sender=Review)
def remember_previous_product(sender, instance, **kwargs):
    if instance.pk:
        instance._previous_product_id = sender.objects.filter(pk=instance.pk).values_list("product_id", flat=True).first()
    else:
        instance._previous_product_id = None


@receiver(post_save, sender=Review)
def review_saved(sender, instance, **kwargs):
    recalculate_product_rating(instance.product_id)
    previous_id = getattr(instance, "_previous_product_id", None)
    if previous_id and previous_id != instance.product_id:
        recalculate_product_rating(previous_id)


@receiver(post_delete, sender=Review)
def review_deleted(sender, instance, **kwargs):
    recalculate_product_rating(instance.product_id)
