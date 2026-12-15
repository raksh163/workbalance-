from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from .context_processors import get_or_create_profile
from .models import InviteToken, UserProfile

User = get_user_model()


def _role_dashboard_url_name(profile):
    if profile.role == UserProfile.Role.ADMIN:
        return 'admin_overview'
    if profile.role == UserProfile.Role.MANAGER:
        return 'manager_dashboard'
    return 'employee_dashboard'


@require_http_methods(['GET', 'POST'])
def login_view(request):
    """Authenticate by work email or username and redirect by role."""
    if request.user.is_authenticated:
        return redirect('dashboard')

    next_url = request.POST.get('next') or request.GET.get('next', '')
    identifier = ''
    form_error = None

    if request.method == 'POST':
        identifier = request.POST.get('identifier', '').strip()
        password = request.POST.get('password', '')

        if identifier and password:
            matched_user = (
                User.objects.filter(Q(email__iexact=identifier) | Q(username__iexact=identifier))
                .order_by('id')
                .first()
            )
            username = matched_user.username if matched_user else identifier
            user = authenticate(request, username=username, password=password)

            if user is not None and user.is_active:
                login(request, user)
                if next_url and url_has_allowed_host_and_scheme(
                    next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
                ):
                    return redirect(next_url)
                return redirect('dashboard')

        form_error = 'Invalid work email/username or password.'

    return render(
        request,
        'project_1/auth/login.html',
        {
            'identifier': identifier,
            'next': next_url,
            'form_error': form_error,
        },
    )


@require_POST
def logout_view(request):
    """Sign out the current user and display the logged-out confirmation page."""
    logout(request)
    return redirect('logged_out')


def logged_out_view(request):
    """Render the signed-out confirmation screen."""
    return render(request, 'project_1/auth/logged_out.html')


@require_http_methods(['GET', 'POST'])
def set_password_view(request, token):
    """Validate an invite token and let the invited user set their initial password."""
    invite = (
        InviteToken.objects.select_related('user', 'user__profile', 'user__profile__department')
        .filter(token=token)
        .first()
    )

    if invite is None:
        invite_state = 'expired'
    elif invite.is_used:
        invite_state = 'used'
    elif invite.is_expired:
        invite_state = 'expired'
    else:
        invite_state = 'valid'

    form_error = None
    target_profile = get_or_create_profile(invite.user) if invite else None

    if request.method == 'POST' and invite_state == 'valid':
        password = request.POST.get('password', '')
        confirm = request.POST.get('confirm_password', '')

        if password != confirm:
            form_error = 'Passwords do not match.'
        elif len(password) < 10 or not any(c.isupper() for c in password) or not any(c.isdigit() for c in password):
            form_error = 'Password must be at least 10 characters and include 1 uppercase letter and 1 number.'
        else:
            try:
                validate_password(password, user=invite.user)
            except ValidationError as exc:
                form_error = ' '.join(exc.messages)
            else:
                invite.user.set_password(password)
                invite.user.is_active = True
                invite.user.save(update_fields=['password', 'is_active'])
                invite.used_at = timezone.now()
                invite.save(update_fields=['used_at'])
                login(request, invite.user)
                messages.success(request, 'Your account is now active.')
                return redirect('dashboard')

    return render(
        request,
        'project_1/auth/set_password.html',
        {
            'invite': invite,
            'invite_state': invite_state,
            'target_profile': target_profile,
            'form_error': form_error,
        },
    )


@login_required
def dashboard_dispatch(request):
    """Redirect authenticated users to their role-specific landing page."""
    profile = get_or_create_profile(request.user)
    return redirect(_role_dashboard_url_name(profile))
