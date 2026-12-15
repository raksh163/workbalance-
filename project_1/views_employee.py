from django.contrib import messages
from django.db.models import Case, IntegerField, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .context_processors import get_or_create_profile
from .decorators import role_required
from .models import Task, UserProfile, WorkloadThreshold

ALLOWED_EMPLOYEE_STATUSES = (
    Task.Status.TODO,
    Task.Status.IN_PROGRESS,
    Task.Status.COMPLETED,
)


def _employee_capacity_context(profile):
    thresholds = WorkloadThreshold.get_solo()
    active_points = profile.active_points
    capacity_pts = profile.capacity_pts
    remaining_points = capacity_pts - active_points
    workload_pct = round((active_points / capacity_pts) * 100) if capacity_pts > 0 else 0
    band_key, band_label = thresholds.classify(workload_pct)
    return {
        'profile': profile,
        'active_points': active_points,
        'capacity_pts': capacity_pts,
        'remaining_points': remaining_points,
        'workload_pct': workload_pct,
        'bar_width_pct': min(workload_pct, 100),
        'band_key': band_key,
        'band_label': band_label,
    }


@role_required(UserProfile.Role.EMPLOYEE)
def employee_dashboard(request):
    """Employee personal workload, verified skills, and assigned task list."""
    profile = get_or_create_profile(request.user)
    tasks = (
        Task.objects.filter(assigned_to=request.user)
        .prefetch_related('required_skills')
        .annotate(
            is_done=Case(
                When(status=Task.Status.COMPLETED, then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            )
        )
        .order_by('is_done', 'deadline', '-created_at')
    )

    context = _employee_capacity_context(profile)
    context.update(
        {
            'tasks': tasks,
            'status_choices': [
                (Task.Status.TODO, 'To Do'),
                (Task.Status.IN_PROGRESS, 'In Progress'),
                (Task.Status.COMPLETED, 'Completed'),
            ],
        }
    )
    return render(request, 'project_1/employee/dashboard.html', context)


@role_required(UserProfile.Role.EMPLOYEE)
def employee_task_detail(request, task_id):
    """Detailed view for an employee's assigned task with status update and profile card."""
    profile = get_or_create_profile(request.user)
    task = get_object_or_404(
        Task.objects.select_related('created_by__profile').prefetch_related('required_skills'),
        id=task_id,
    )
    if task.assigned_to_id != request.user.id:
        return render(
            request,
            'project_1/403.html',
            {'user_profile': profile},
            status=403,
        )

    context = _employee_capacity_context(profile)
    context.update(
        {
            'task': task,
            'status_choices': [
                (Task.Status.TODO, 'To Do'),
                (Task.Status.IN_PROGRESS, 'In Progress'),
                (Task.Status.COMPLETED, 'Completed'),
            ],
        }
    )
    return render(request, 'project_1/employee/task_detail.html', context)


@role_required(UserProfile.Role.EMPLOYEE)
@require_POST
def update_task_status(request, task_id):
    """Update task status for the owning employee, freeing capacity on completion."""
    profile = get_or_create_profile(request.user)
    task = get_object_or_404(Task, id=task_id)
    if task.assigned_to_id != request.user.id:
        return render(
            request,
            'project_1/403.html',
            {'user_profile': profile},
            status=403,
        )

    new_status = request.POST.get('status')
    if new_status not in ALLOWED_EMPLOYEE_STATUSES:
        messages.error(request, 'Invalid task status selected.')
    else:
        task.status = new_status
        task.save()
        if new_status == Task.Status.COMPLETED:
            messages.success(
                request,
                f'Marked "{task.title}" completed and freed {task.complexity} complexity pts.',
            )
        else:
            messages.success(request, f'Updated "{task.title}" to {task.get_status_display()}.')

    next_url = request.POST.get('next', '')
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(next_url)
    return redirect('employee_dashboard')
