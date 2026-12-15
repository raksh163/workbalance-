import uuid
from datetime import timedelta

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone


class Department(models.Model):
    """Organization department used to group staff and filter workloads."""

    name = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Skill(models.Model):
    """Canonical skill tag used for employee profiles and task matching."""

    name = models.CharField(max_length=80, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class WorkloadThreshold(models.Model):
    """System-wide percentage cutoffs for workload health bands."""

    underutilized_max = models.PositiveSmallIntegerField(
        default=39,
        validators=[MinValueValidator(1), MaxValueValidator(99)],
        help_text='Maximum percentage (inclusive) considered Underutilized (default 39 for < 40%).',
    )
    balanced_max = models.PositiveSmallIntegerField(
        default=79,
        validators=[MinValueValidator(1), MaxValueValidator(99)],
        help_text='Maximum percentage (inclusive) considered Balanced (default 79 for 40%–79%).',
    )
    near_capacity_max = models.PositiveSmallIntegerField(
        default=100,
        validators=[MinValueValidator(1), MaxValueValidator(200)],
        help_text='Maximum percentage (inclusive) considered Near capacity (default 100 for 80%–100%).',
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Workload threshold configuration'
        verbose_name_plural = 'Workload threshold configuration'

    def __str__(self):
        return (
            f'Underutilized <= {self.underutilized_max}% | '
            f'Balanced <= {self.balanced_max}% | '
            f'Near capacity <= {self.near_capacity_max}%'
        )

    @classmethod
    def get_solo(cls):
        """Return the active threshold configuration, creating defaults if absent."""
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def classify(self, percentage):
        """Return (band_key, label) for a rounded workload percentage."""
        if percentage <= self.underutilized_max:
            return ('underutilized', 'Underutilized')
        if percentage <= self.balanced_max:
            return ('balanced', 'Balanced')
        if percentage <= self.near_capacity_max:
            return ('near_capacity', 'Near capacity')
        return ('overloaded', 'Overloaded')


class UserProfile(models.Model):
    """Extends Django's User with WorkBalance role, department, capacity, and skills."""

    class Role(models.TextChoices):
        ADMIN = 'admin', 'Admin'
        MANAGER = 'manager', 'Manager'
        EMPLOYEE = 'employee', 'Employee'

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.EMPLOYEE,
    )
    job_title = models.CharField(max_length=120, blank=True)
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='members',
    )
    capacity_pts = models.PositiveSmallIntegerField(
        default=10,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
        help_text='Total complexity points this user can hold before reaching 100% capacity.',
    )
    skills = models.ManyToManyField(Skill, blank=True, related_name='profiles')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['user__first_name', 'user__last_name', 'user__username']

    def __str__(self):
        return f'{self.display_name} ({self.get_role_display()})'

    @property
    def display_name(self):
        full_name = self.user.get_full_name().strip()
        return full_name or self.user.username

    @property
    def initials(self):
        parts = [p for p in self.display_name.split() if p]
        if len(parts) >= 2:
            return (parts[0][0] + parts[-1][0]).upper()
        return self.display_name[:2].upper()

    @property
    def account_status(self):
        if self.user.is_active and self.user.has_usable_password():
            return 'Active'
        return 'Invite sent'

    @property
    def active_points(self):
        total = (
            self.user.assigned_tasks.exclude(status=Task.Status.COMPLETED)
            .aggregate(total=Sum('complexity'))
            .get('total')
        )
        return total or 0

    @property
    def remaining_points(self):
        return self.capacity_pts - self.active_points

    @property
    def workload_percentage(self):
        if self.capacity_pts <= 0:
            return 0
        return round((self.active_points / self.capacity_pts) * 100)

    def workload_band(self, thresholds=None):
        thresholds = thresholds or WorkloadThreshold.get_solo()
        return thresholds.classify(self.workload_percentage)


class InviteToken(models.Model):
    """Single-use expiring token for invite-only password activation."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='invite_tokens',
    )
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sent_invites',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(hours=48)
        super().save(*args, **kwargs)

    def __str__(self):
        return f'Invite for {self.user.email or self.user.username}'

    @property
    def is_used(self):
        return self.used_at is not None

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    @property
    def is_valid(self):
        return not self.is_used and not self.is_expired


class Task(models.Model):
    """Work item with complexity points, required skills, and capacity-aware assignment."""

    class Priority(models.TextChoices):
        LOW = 'low', 'Low'
        MEDIUM = 'medium', 'Medium'
        HIGH = 'high', 'High'

    class Status(models.TextChoices):
        UNASSIGNED = 'unassigned', 'Unassigned'
        TODO = 'todo', 'To Do'
        IN_PROGRESS = 'in_progress', 'In Progress'
        COMPLETED = 'completed', 'Completed'

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    complexity = models.PositiveSmallIntegerField(
        default=3,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text='Complexity score from 1 to 5 points.',
    )
    priority = models.CharField(
        max_length=20,
        choices=Priority.choices,
        default=Priority.MEDIUM,
    )
    deadline = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.UNASSIGNED,
    )
    required_skills = models.ManyToManyField(
        Skill,
        blank=True,
        related_name='tasks',
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tasks',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_tasks',
    )
    overload_override = models.BooleanField(
        default=False,
        help_text='True when a manager force-assigned this task past 100% capacity.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['deadline', '-created_at']

    def __str__(self):
        return f'{self.title} ({self.complexity} pts)'

    def save(self, *args, **kwargs):
        if self.status == self.Status.COMPLETED and self.completed_at is None:
            self.completed_at = timezone.now()
        elif self.status != self.Status.COMPLETED:
            self.completed_at = None
        super().save(*args, **kwargs)
