from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from .decorators import role_required
from .models import Department, Skill, Task, UserProfile, WorkloadThreshold
from .services import (
    build_weekly_completion_stats,
    get_employee_workload_summaries,
    provision_invited_user,
    recommend_candidates,
)

User = get_user_model()


def _parse_int(value, default, minimum=None, maximum=None):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    if minimum is not None:
        parsed = max(minimum, parsed)
    if maximum is not None:
        parsed = min(maximum, parsed)
    return parsed


def _assign_task_to_user(task, assignee_user, thresholds):
    """Assign a task to an employee and flag overload_override if projected load > max."""
    profile = assignee_user.profile
    projected_points = profile.active_points + task.complexity
    projected_pct = (
        round((projected_points / profile.capacity_pts) * 100)
        if profile.capacity_pts > 0
        else 0
    )
    is_overload = projected_pct > thresholds.near_capacity_max
    task.assigned_to = assignee_user
    task.status = Task.Status.TODO
    task.overload_override = is_overload
    task.save()
    return is_overload


@role_required(UserProfile.Role.MANAGER)
def manager_dashboard(request):
    """Manager overview with KPI bands, recommendation spotlight, and team capacity."""
    thresholds = WorkloadThreshold.get_solo()
    summaries = get_employee_workload_summaries(thresholds=thresholds)

    band_counts = {
        'underutilized': 0,
        'balanced': 0,
        'near_capacity': 0,
        'overloaded': 0,
    }
    for s in summaries:
        band_counts[s.band_key] = band_counts.get(s.band_key, 0) + 1

    unassigned_tasks = list(
        Task.objects.filter(status=Task.Status.UNASSIGNED).prefetch_related('required_skills')
    )

    spotlight_task = None
    selected_id = request.GET.get('task')
    if selected_id:
        spotlight_task = next((t for t in unassigned_tasks if str(t.id) == selected_id), None)
    if spotlight_task is None and unassigned_tasks:
        spotlight_task = unassigned_tasks[0]

    spotlight_recs = []
    eligible_count = 0
    if spotlight_task is not None:
        skill_ids = list(spotlight_task.required_skills.values_list('id', flat=True))
        spotlight_recs = recommend_candidates(
            skill_ids,
            spotlight_task.complexity,
            include_mismatches=True,
        )
        eligible_count = sum(1 for rec in spotlight_recs if rec.is_eligible)

    return render(
        request,
        'project_1/manager/dashboard.html',
        {
            'today': timezone.localdate(),
            'thresholds': thresholds,
            'summaries': summaries,
            'total_employees': len(summaries),
            'band_counts': band_counts,
            'unassigned_tasks': unassigned_tasks,
            'spotlight_task': spotlight_task,
            'spotlight_recs': spotlight_recs,
            'eligible_count': eligible_count,
        },
    )


@role_required(UserProfile.Role.MANAGER)
def team_skills(request):
    """Manage employee capacity points, departments, verified skills, and employee invites."""
    generated_invite_url = None

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'register_employee':
            full_name = request.POST.get('full_name', '').strip()
            email = request.POST.get('email', '').strip().lower()
            job_title = request.POST.get('job_title', '').strip()
            department_id = _parse_int(request.POST.get('department'), None)
            capacity_pts = _parse_int(request.POST.get('capacity_pts'), 10, 1, 100)
            skill_ids = [int(sid) for sid in request.POST.getlist('skills') if sid.isdigit()]

            if not full_name or not email:
                messages.error(request, 'Full name and work email are required.')
            elif User.objects.filter(email__iexact=email).exists():
                messages.error(request, f'An account with email {email} already exists.')
            else:
                department = Department.objects.filter(id=department_id).first() if department_id else None
                skills = Skill.objects.filter(id__in=skill_ids)
                _, _, generated_invite_url = provision_invited_user(
                    request=request,
                    created_by=request.user,
                    full_name=full_name,
                    email=email,
                    role=UserProfile.Role.EMPLOYEE,
                    department=department,
                    capacity_pts=capacity_pts,
                    job_title=job_title,
                    skills=skills,
                )
                messages.success(request, f'Registered employee {full_name} and generated invite link.')
        elif action == 'update_employee':
            profile_id = _parse_int(request.POST.get('profile_id'), None)
            if profile_id is None:
                messages.error(request, 'Invalid employee selected.')
                return redirect('team_skills')
            profile = get_object_or_404(
                UserProfile,
                id=profile_id,
                role=UserProfile.Role.EMPLOYEE,
            )
            dept_id = _parse_int(request.POST.get('department'), None)
            profile.department = Department.objects.filter(id=dept_id).first() if dept_id else None
            profile.capacity_pts = _parse_int(
                request.POST.get('capacity_pts'), profile.capacity_pts, 1, 100
            )
            profile.job_title = request.POST.get('job_title', profile.job_title).strip()
            profile.save()
            skill_ids = [int(sid) for sid in request.POST.getlist('skills') if sid.isdigit()]
            profile.skills.set(Skill.objects.filter(id__in=skill_ids))
            messages.success(request, f'Updated skills and capacity for {profile.display_name}.')
            return redirect('team_skills')

    summaries = get_employee_workload_summaries()
    edit_profile = None
    edit_id = _parse_int(request.GET.get('edit'), None)
    if edit_id:
        edit_profile = UserProfile.objects.filter(
            id=edit_id, role=UserProfile.Role.EMPLOYEE
        ).prefetch_related('skills').first()

    return render(
        request,
        'project_1/manager/team_skills.html',
        {
            'summaries': summaries,
            'departments': Department.objects.all(),
            'all_skills': Skill.objects.all(),
            'edit_profile': edit_profile,
            'edit_skill_ids': set(edit_profile.skills.values_list('id', flat=True)) if edit_profile else set(),
            'generated_invite_url': generated_invite_url,
        },
    )


@role_required(UserProfile.Role.MANAGER)
def create_task(request):
    """Create or edit a task, preview ranked recommendations, and assign or queue."""
    thresholds = WorkloadThreshold.get_solo()
    all_skills = Skill.objects.all()

    task_obj = None
    task_id = _parse_int(request.POST.get('task_id') or request.GET.get('task_id'), None)
    if task_id:
        task_obj = get_object_or_404(Task.objects.prefetch_related('required_skills'), id=task_id)

    if request.method == 'POST':
        action = request.POST.get('action', 'preview')
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        complexity = _parse_int(request.POST.get('complexity'), 3, 1, 5)
        priority = request.POST.get('priority', Task.Priority.MEDIUM)
        if priority not in Task.Priority.values:
            priority = Task.Priority.MEDIUM
        deadline_raw = request.POST.get('deadline', '').strip()
        deadline = parse_date(deadline_raw) if deadline_raw else None
        selected_skill_ids = [
            int(sid) for sid in request.POST.getlist('required_skills') if sid.isdigit()
        ]

        if action in ('save_queue', 'assign_candidate'):
            assignee = None
            if action == 'assign_candidate':
                assignee_id = _parse_int(request.POST.get('assignee_id'), None)
                if assignee_id is None:
                    messages.error(request, 'Select an eligible or override candidate to assign.')
                else:
                    assignee = get_object_or_404(
                        User,
                        id=assignee_id,
                        is_active=True,
                        profile__role=UserProfile.Role.EMPLOYEE,
                    )

            if not title:
                messages.error(request, 'Task title is required.')
            elif deadline_raw and deadline is None:
                messages.error(request, 'Deadline must be a valid YYYY-MM-DD date.')
            elif action == 'save_queue' or assignee is not None:
                if task_obj is None:
                    task_obj = Task(created_by=request.user)
                task_obj.title = title
                task_obj.description = description
                task_obj.complexity = complexity
                task_obj.priority = priority
                task_obj.deadline = deadline
                if action == 'save_queue':
                    task_obj.status = Task.Status.UNASSIGNED
                    task_obj.assigned_to = None
                    task_obj.overload_override = False
                task_obj.save()
                task_obj.required_skills.set(Skill.objects.filter(id__in=selected_skill_ids))

                if action == 'save_queue':
                    messages.success(request, f'Saved "{task_obj.title}" to the Unassigned Queue.')
                    return redirect(f"{reverse('create_task')}?task_id={task_obj.id}")

                is_overload = _assign_task_to_user(task_obj, assignee, thresholds)
                if is_overload:
                    messages.warning(
                        request,
                        f'Assigned "{task_obj.title}" to {assignee.profile.display_name} with overload override.',
                    )
                else:
                    messages.success(
                        request,
                        f'Assigned "{task_obj.title}" to {assignee.profile.display_name}.',
                    )
                return redirect('manager_dashboard')
        deadline = deadline_raw
    else:
        if task_obj is not None:
            title = task_obj.title
            description = task_obj.description
            complexity = task_obj.complexity
            priority = task_obj.priority
            deadline = task_obj.deadline.isoformat() if task_obj.deadline else ''
            selected_skill_ids = list(task_obj.required_skills.values_list('id', flat=True))
        else:
            title = ''
            description = ''
            complexity = 3
            priority = Task.Priority.MEDIUM
            deadline = ''
            selected_skill_ids = []

    recommendations = recommend_candidates(selected_skill_ids, complexity)
    eligible_count = sum(1 for rec in recommendations if rec.is_eligible)
    unassigned_queue = Task.objects.filter(status=Task.Status.UNASSIGNED).prefetch_related('required_skills')

    return render(
        request,
        'project_1/manager/create_task.html',
        {
            'task_obj': task_obj,
            'form_title': title,
            'form_description': description,
            'form_complexity': complexity,
            'form_priority': priority,
            'form_deadline': deadline,
            'selected_skill_ids': set(selected_skill_ids),
            'all_skills': all_skills,
            'priority_choices': Task.Priority.choices,
            'recommendations': recommendations,
            'eligible_count': eligible_count,
            'unassigned_queue': unassigned_queue,
        },
    )


@role_required(UserProfile.Role.MANAGER)
@require_POST
def assign_queued_task(request, task_id):
    """Assign an existing unassigned task from the Manager dashboard."""
    task = get_object_or_404(Task, id=task_id)
    assignee_id = _parse_int(request.POST.get('assignee_id'), None)
    if assignee_id is None:
        messages.error(request, 'Select an employee to assign this task.')
        return redirect('manager_dashboard')

    assignee = get_object_or_404(
        User,
        id=assignee_id,
        is_active=True,
        profile__role=UserProfile.Role.EMPLOYEE,
    )
    thresholds = WorkloadThreshold.get_solo()
    is_overload = _assign_task_to_user(task, assignee, thresholds)
    if is_overload:
        messages.warning(
            request,
            f'Assigned "{task.title}" to {assignee.profile.display_name} with overload override.',
        )
    else:
        messages.success(
            request,
            f'Assigned "{task.title}" to {assignee.profile.display_name}.',
        )
    return redirect('manager_dashboard')


@role_required(UserProfile.Role.MANAGER)
def workload_analytics(request):
    """Organization-wide utilization band distribution and weekly completion velocity."""
    thresholds = WorkloadThreshold.get_solo()
    summaries = get_employee_workload_summaries(thresholds=thresholds)
    total_staff = len(summaries)

    band_defs = [
        ('underutilized', f'Underutilized (≤ {thresholds.underutilized_max}%)', 'bg-dark-underutilized', 'text-dark-on-underutilized-container'),
        ('balanced', f'Balanced ({thresholds.underutilized_max + 1}% – {thresholds.balanced_max}%)', 'bg-dark-balanced', 'text-dark-on-balanced-container'),
        ('near_capacity', f'Near capacity ({thresholds.balanced_max + 1}% – {thresholds.near_capacity_max}%)', 'bg-dark-near-capacity', 'text-dark-on-near-capacity-container'),
        ('overloaded', f'Overloaded (> {thresholds.near_capacity_max}%)', 'bg-dark-error', 'text-dark-error'),
    ]

    counts = {key: 0 for key, _, _, _ in band_defs}
    for s in summaries:
        counts[s.band_key] = counts.get(s.band_key, 0) + 1

    band_stats = []
    for key, label, bar_class, text_class in band_defs:
        count = counts[key]
        pct = round((count / total_staff) * 100) if total_staff > 0 else 0
        band_stats.append(
            {
                'key': key,
                'label': label,
                'count': count,
                'pct': pct,
                'bar_class': bar_class,
                'text_class': text_class,
            }
        )

    weekly_stats = build_weekly_completion_stats(weeks=5)
    recent_completed = (
        Task.objects.filter(status=Task.Status.COMPLETED)
        .select_related('assigned_to__profile')
        .order_by('-completed_at')[:6]
    )

    return render(
        request,
        'project_1/manager/analytics.html',
        {
            'total_staff': total_staff,
            'band_stats': band_stats,
            'weekly_stats': weekly_stats,
            'recent_completed': recent_completed,
        },
    )
