from .models import Task, UserProfile


def get_or_create_profile(user):
    """Fetch a user's WorkBalance profile, creating one if absent."""
    if not user or not user.is_authenticated:
        return None
    default_role = (
        UserProfile.Role.ADMIN if user.is_superuser else UserProfile.Role.EMPLOYEE
    )
    profile, _ = UserProfile.objects.get_or_create(
        user=user,
        defaults={'role': default_role},
    )
    return profile


def workbalance_sidebar(request):
    """Provide role profile and sidebar badge counts across authenticated templates."""
    profile = get_or_create_profile(request.user)
    if not profile:
        return {}

    context = {
        'user_profile': profile,
        'unassigned_count': 0,
        'my_active_task_count': 0,
    }
    if profile.role == UserProfile.Role.MANAGER:
        context['unassigned_count'] = Task.objects.filter(
            status=Task.Status.UNASSIGNED
        ).count()
    elif profile.role == UserProfile.Role.EMPLOYEE:
        context['my_active_task_count'] = (
            request.user.assigned_tasks.exclude(status=Task.Status.COMPLETED).count()
        )
    return context
