from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import UserProfile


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