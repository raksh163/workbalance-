from django.contrib import admin

from .models import Department, InviteToken, Skill, Task, UserProfile, WorkloadThreshold


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'created_at')
    search_fields = ('name',)


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ('name', 'created_at')
    search_fields = ('name',)


@admin.register(WorkloadThreshold)
class WorkloadThresholdAdmin(admin.ModelAdmin):
    list_display = ('underutilized_max', 'balanced_max', 'near_capacity_max', 'updated_at')


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('display_name', 'role', 'department', 'capacity_pts', 'account_status')
    list_filter = ('role', 'department')
    search_fields = ('user__username', 'user__email', 'user__first_name', 'user__last_name')
    filter_horizontal = ('skills',)


@admin.register(InviteToken)
class InviteTokenAdmin(admin.ModelAdmin):
    list_display = ('user', 'token', 'expires_at', 'used_at', 'created_at')
    search_fields = ('user__username', 'user__email', 'token')
    readonly_fields = ('token', 'created_at')


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'complexity', 'priority', 'status', 'assigned_to', 'deadline', 'overload_override')
    list_filter = ('status', 'priority', 'overload_override')
    search_fields = ('title', 'description', 'assigned_to__username', 'assigned_to__email')
    filter_horizontal = ('required_skills',)
