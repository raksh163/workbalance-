from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from .decorators import role_required
from .models import Department, InviteToken, Skill, UserProfile, WorkloadThreshold
from .services import provision_invited_user

User = get_user_model()


@role_required(UserProfile.Role.ADMIN)
def admin_overview(request):
    """Admin landing overview showing org counts, recent accounts, and governance links."""
    profiles = UserProfile.objects.select_related('user', 'department').order_by('-created_at')
    total_accounts = profiles.count()
    pending_invites = sum(1 for p in profiles if p.account_status == 'Invite sent')
    departments_count = Department.objects.count()
    skills_count = Skill.objects.count()
    thresholds = WorkloadThreshold.get_solo()

    return render(
        request,
        'project_1/admin/overview.html',
        {
            'total_accounts': total_accounts,
            'pending_invites': pending_invites,
            'departments_count': departments_count,
            'skills_count': skills_count,
            'recent_profiles': profiles[:8],
            'thresholds': thresholds,
        },
    )


def _handle_invite_user(request):
    full_name = request.POST.get('full_name', '').strip()
    email = request.POST.get('email', '').strip().lower()
    role = request.POST.get('role', UserProfile.Role.EMPLOYEE)
    job_title = request.POST.get('job_title', '').strip()
    department_id = _safe_int(request.POST.get('department'))
    capacity_raw = request.POST.get('capacity_pts', '10').strip()

    if not full_name or not email:
        messages.error(request, 'Full name and work email are required to send an invite.')
        return None
    if role not in UserProfile.Role.values:
        messages.error(request, 'Invalid role selected.')
        return None
    if User.objects.filter(email__iexact=email).exists():
        messages.error(request, f'An account with email {email} already exists.')
        return None

    try:
        capacity_pts = max(1, min(100, int(capacity_raw)))
    except ValueError:
        capacity_pts = 10

    department = Department.objects.filter(id=department_id).first() if department_id else None
    _, _, invite_url = provision_invited_user(
        request=request,
        created_by=request.user,
        full_name=full_name,
        email=email,
        role=role,
        department=department,
        capacity_pts=capacity_pts,
        job_title=job_title,
    )
    messages.success(request, f'Invite created for {full_name}.')
    return invite_url


def _handle_update_thresholds(request, thresholds):
    try:
        under_max = int(request.POST.get('underutilized_max', thresholds.underutilized_max))
        bal_max = int(request.POST.get('balanced_max', thresholds.balanced_max))
        near_max = int(request.POST.get('near_capacity_max', thresholds.near_capacity_max))
    except ValueError:
        messages.error(request, 'Threshold values must be whole numbers.')
        return

    if not (0 < under_max < bal_max < near_max <= 200):
        messages.error(
            request,
            'Thresholds must strictly increase: 0 < Underutilized < Balanced < Near capacity <= 200.',
        )
        return

    thresholds.underutilized_max = under_max
    thresholds.balanced_max = bal_max
    thresholds.near_capacity_max = near_max
    thresholds.save()
    messages.success(request, 'Workload band thresholds updated.')


def _safe_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


@role_required(UserProfile.Role.ADMIN)
def admin_users(request):
    """Organization user directory, invite provisioning, and workload thresholds."""
    thresholds = WorkloadThreshold.get_solo()
    generated_invite_url = None

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'invite_user':
            generated_invite_url = _handle_invite_user(request)
        elif action == 'update_user':
            profile_id = _safe_int(request.POST.get('profile_id'))
            if profile_id is None:
                messages.error(request, 'Invalid user selected.')
                return redirect('admin_users')
            profile = get_object_or_404(UserProfile, id=profile_id)
            role = request.POST.get('role', profile.role)
            dept_id = _safe_int(request.POST.get('department'))
            if role in UserProfile.Role.values:
                profile.role = role
            profile.department = Department.objects.filter(id=dept_id).first() if dept_id else None
            capacity = _safe_int(request.POST.get('capacity_pts'))
            if capacity is not None:
                profile.capacity_pts = max(1, min(100, capacity))
            profile.save()
            messages.success(request, f'Updated account settings for {profile.display_name}.')
            return redirect('admin_users')
        elif action == 'resend_invite':
            profile_id = _safe_int(request.POST.get('profile_id'))
            if profile_id is None:
                messages.error(request, 'Invalid user selected.')
                return redirect('admin_users')
            profile = get_object_or_404(UserProfile, id=profile_id)
            InviteToken.objects.filter(
                user=profile.user, used_at__isnull=True
            ).update(expires_at=timezone.now())
            invite = InviteToken.objects.create(user=profile.user, created_by=request.user)
            generated_invite_url = request.build_absolute_uri(
                reverse('set_password', args=[invite.token])
            )
            messages.success(request, f'New invite link generated for {profile.display_name}.')
        elif action == 'update_thresholds':
            _handle_update_thresholds(request, thresholds)
            return redirect(f"{reverse('admin_users')}#thresholds")

    profiles = UserProfile.objects.select_related('user', 'department').order_by('role', 'user__first_name', 'user__username')
    departments = Department.objects.all()

    return render(
        request,
        'project_1/admin/users.html',
        {
            'profiles': profiles,
            'departments': departments,
            'role_choices': UserProfile.Role.choices,
            'thresholds': thresholds,
            'generated_invite_url': generated_invite_url,
        },
    )


@role_required(UserProfile.Role.ADMIN)
def admin_departments_skills(request):
    """Manage standardized departments and canonical skill tags."""
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'create_department':
            name = request.POST.get('name', '').strip()
            if not name:
                messages.error(request, 'Department name cannot be empty.')
            elif Department.objects.filter(name__iexact=name).exists():
                messages.error(request, f'Department "{name}" already exists.')
            else:
                Department.objects.create(name=name)
                messages.success(request, f'Added department "{name}".')
        elif action == 'delete_department':
            dept_id = _safe_int(request.POST.get('department_id'))
            if dept_id is not None:
                dept = get_object_or_404(Department, id=dept_id)
                dept_name = dept.name
                dept.delete()
                messages.success(request, f'Removed department "{dept_name}".')
        elif action == 'create_skill':
            name = request.POST.get('name', '').strip()
            if not name:
                messages.error(request, 'Skill name cannot be empty.')
            elif Skill.objects.filter(name__iexact=name).exists():
                messages.error(request, f'Skill "{name}" already exists.')
            else:
                Skill.objects.create(name=name)
                messages.success(request, f'Added skill "{name}".')
        elif action == 'delete_skill':
            skill_id = _safe_int(request.POST.get('skill_id'))
            if skill_id is not None:
                skill = get_object_or_404(Skill, id=skill_id)
                skill_name = skill.name
                skill.delete()
                messages.success(request, f'Removed skill "{skill_name}".')
        return redirect('admin_departments_skills')

    departments = Department.objects.annotate(member_count=Count('members'))
    skills = Skill.objects.annotate(profile_count=Count('profiles'))

    return render(
        request,
        'project_1/admin/departments_skills.html',
        {
            'departments': departments,
            'skills': skills,
        },
    )
