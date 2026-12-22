from django.conf import settings
from django.db import transaction
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

from .models import UserProfile, Task, WorkloadThreshold
from .cache_utils import invalidate_workload_cache


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_user_profile(sender, instance, created, **kwargs):
    """Ensure every User has a corresponding UserProfile."""

    if kwargs.get("raw", False):
        return

    if not created:
        return

    default_role = (
        UserProfile.Role.ADMIN
        if instance.is_superuser
        else UserProfile.Role.EMPLOYEE
    )

    UserProfile.objects.get_or_create(
        user=instance,
        defaults={'role': default_role}
    )


@receiver(post_save, sender=Task)
@receiver(post_delete, sender=Task)
@receiver(post_save, sender=UserProfile)
@receiver(post_delete, sender=UserProfile)
@receiver(post_save, sender=WorkloadThreshold)
@receiver(post_delete, sender=WorkloadThreshold)
@receiver(post_save, sender=settings.AUTH_USER_MODEL)
@receiver(post_delete, sender=settings.AUTH_USER_MODEL)
def clear_workload_cache(sender, instance, **kwargs):
    """Invalidate cached workload after database changes."""

    if kwargs.get("raw", False):
        return

    transaction.on_commit(
        invalidate_workload_cache,
        using=kwargs.get("using")
    )