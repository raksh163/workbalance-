from functools import wraps

from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .context_processors import get_or_create_profile


def role_required(*allowed_roles):
    """Restrict a view to authenticated users whose profile role is in allowed_roles."""

    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            profile = get_or_create_profile(request.user)
            if profile.role not in allowed_roles:
                return render(
                    request,
                    'project_1/403.html',
                    {
                        'required_roles': allowed_roles,
                        'user_profile': profile,
                    },
                    status=403,
                )
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator
