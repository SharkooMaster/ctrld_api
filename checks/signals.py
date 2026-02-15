from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from org.models import Company

from .models import CompanyCheckPolicy


@receiver(post_save, sender=Company)
def create_company_policy(sender, instance, created, **kwargs):
    if not created:
        return
    policy = CompanyCheckPolicy.objects.create(company=instance)
    policy.next_run_at = policy.compute_next_run_at(now=timezone.now())
    policy.save(update_fields=["next_run_at"])

