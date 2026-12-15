from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db.models import Q, Sum
from django.db.models.functions import Coalesce
from django.urls import reverse
from django.utils import timezone

from .models import InviteToken, Task, UserProfile, WorkloadThreshold

User = get_user_model()


@dataclass
class EmployeeWorkloadSummary:
    """Computed workload snapshot for an employee profile."""

    profile: UserProfile
    active_points: int
    capacity_pts: int
    remaining_points: int
    workload_pct: int
    band_key: str
    band_label: str


@dataclass
class CandidateRecommendation:
    """Ranked candidate entry produced by the rule-based recommendation engine."""

    profile: UserProfile
    active_points: int
    capacity_pts: int
    remaining_points: int
    skill_match_pct: int
    projected_points: int
    projected_pct: int
    projected_band: str
    projected_band_label: str
    is_eligible: bool
    is_over_capacity: bool
    is_skill_mismatch: bool = False


def get_employee_workload_summaries(department_id=None, thresholds=None):
    """Compute active points, capacity percentage, and band for all active employees."""
    thresholds = thresholds or WorkloadThreshold.get_solo()
    queryset = (
        UserProfile.objects.filter(
            role=UserProfile.Role.EMPLOYEE,
            user__is_active=True,
        )
        .select_related('user', 'department')
        .prefetch_related('skills')
        .annotate(
            active_pts=Coalesce(
                Sum(
                    'user__assigned_tasks__complexity',
                    filter=~Q(user__assigned_tasks__status=Task.Status.COMPLETED),
                ),
                0,
            )
        )
    )
    if department_id:
        queryset = queryset.filter(department_id=department_id)

    summaries = []
    for profile in queryset:
        active_points = profile.active_pts or 0
        capacity_pts = profile.capacity_pts
        remaining_points = capacity_pts - active_points
        workload_pct = round((active_points / capacity_pts) * 100) if capacity_pts > 0 else 0
        band_key, band_label = thresholds.classify(workload_pct)
        summaries.append(
            EmployeeWorkloadSummary(
                profile=profile,
                active_points=active_points,
                capacity_pts=capacity_pts,
                remaining_points=remaining_points,
                workload_pct=workload_pct,
                band_key=band_key,
                band_label=band_label,
            )
        )
    return summaries


def recommend_candidates(required_skill_ids, complexity, department_id=None, include_mismatches=False):
    """
    Rank active employees for a task based on skill match and projected workload.

    Candidates with a 100% skill match come first, ordered by whether they stay
    within capacity, then lowest projected load percentage, then most remaining
    points, and finally display name.
    """
    required_ids = set(required_skill_ids or [])
    thresholds = WorkloadThreshold.get_solo()
    summaries = get_employee_workload_summaries(department_id=department_id, thresholds=thresholds)

    recommendations = []
    for summary in summaries:
        emp_skill_ids = {skill.id for skill in summary.profile.skills.all()}
        if not required_ids:
            skill_match_pct = 100
        else:
            matched = len(required_ids & emp_skill_ids)
            skill_match_pct = round((matched / len(required_ids)) * 100)

        is_skill_mismatch = skill_match_pct < 100
        if is_skill_mismatch and not include_mismatches:
            continue

        projected_points = summary.active_points + complexity
        projected_pct = (
            round((projected_points / summary.capacity_pts) * 100)
            if summary.capacity_pts > 0
            else 0
        )
        band_key, band_label = thresholds.classify(projected_pct)
        is_over_capacity = projected_pct > thresholds.near_capacity_max
        is_eligible = (not is_skill_mismatch) and (not is_over_capacity)

        recommendations.append(
            CandidateRecommendation(
                profile=summary.profile,
                active_points=summary.active_points,
                capacity_pts=summary.capacity_pts,
                remaining_points=summary.remaining_points,
                skill_match_pct=skill_match_pct,
                projected_points=projected_points,
                projected_pct=projected_pct,
                projected_band=band_key,
                projected_band_label=band_label,
                is_eligible=is_eligible,
                is_over_capacity=is_over_capacity,
                is_skill_mismatch=is_skill_mismatch,
            )
        )

    recommendations.sort(
        key=lambda rec: (
            rec.is_skill_mismatch,
            rec.is_over_capacity,
            rec.projected_pct,
            -rec.remaining_points,
            rec.profile.display_name.lower(),
        )
    )
    return recommendations


def build_weekly_completion_stats(weeks=5):
    """Return weekly completed complexity point totals for the last N weeks."""
    today = timezone.localdate()
    current_week_start = today - timedelta(days=today.weekday())
    buckets = []
    for offset in range(weeks - 1, -1, -1):
        start = current_week_start - timedelta(weeks=offset)
        end = start + timedelta(days=6)
        total = (
            Task.objects.filter(
                status=Task.Status.COMPLETED,
                completed_at__date__gte=start,
                completed_at__date__lte=end,
            )
            .aggregate(total=Coalesce(Sum('complexity'), 0))
            .get('total')
        ) or 0
        label = 'This wk' if offset == 0 else f'W{weeks - offset}'
        buckets.append({'label': label, 'points': total, 'is_current': offset == 0})

    max_points = max((b['points'] for b in buckets), default=0)
    for bucket in buckets:
        if max_points > 0:
            bucket['height_pct'] = max(8, round((bucket['points'] / max_points) * 100)) if bucket['points'] > 0 else 4
        else:
            bucket['height_pct'] = 4
    return buckets


def _unique_username_from_email(email):
    base = email.split('@')[0][:24] or 'user'
    candidate = base
    suffix = 1
    while User.objects.filter(username__iexact=candidate).exists():
        candidate = f'{base[:20]}_{suffix}'
        suffix += 1
    return candidate


def provision_invited_user(
    *,
    request,
    created_by,
    full_name,
    email,
    role,
    department=None,
    capacity_pts=10,
    job_title='',
    skills=None,
):
    """Create an inactive user with an InviteToken and emit an invite email."""
    parts = [p for p in full_name.strip().split() if p]
    first_name = parts[0] if parts else ''
    last_name = ' '.join(parts[1:]) if len(parts) > 1 else ''
    username = _unique_username_from_email(email)

    user = User.objects.create_user(
        username=username,
        email=email,
        first_name=first_name,
        last_name=last_name,
        password=None,
        is_active=False,
    )
    user.set_unusable_password()
    user.save(update_fields=['password', 'is_active'])

    profile = user.profile
    profile.role = role
    profile.department = department
    profile.capacity_pts = capacity_pts
    profile.job_title = job_title
    profile.save()
    if skills is not None:
        profile.skills.set(skills)

    invite = InviteToken.objects.create(user=user, created_by=created_by)
    invite_path = reverse('set_password', args=[invite.token])
    invite_url = request.build_absolute_uri(invite_path) if request else invite_path

    send_mail(
        subject='Activate your WorkBalance account',
        message=(
            f'Hello {profile.display_name},\n\n'
            f'You have been invited to WorkBalance as {profile.get_role_display()}.\n'
            f'Activate your account here: {invite_url}\n'
        ),
        from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@workbalance.io'),
        recipient_list=[email],
        fail_silently=True,
    )
    return user, invite, invite_url
