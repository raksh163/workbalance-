from django.urls import path
from . import api_views
from . import views, views_admin, views_employee, views_manager

urlpatterns = [
    path('', views.dashboard_dispatch, name='dashboard'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('logged-out/', views.logged_out_view, name='logged_out'),
    path('activate/<uuid:token>/', views.set_password_view, name='set_password'),
    path('wb-admin/', views_admin.admin_overview, name='admin_overview'),
    path('wb-admin/users/', views_admin.admin_users, name='admin_users'),
    path('wb-admin/departments/', views_admin.admin_departments_skills, name='admin_departments_skills'),
    path('manager/', views_manager.manager_dashboard, name='manager_dashboard'),
    path('manager/team/', views_manager.team_skills, name='team_skills'),
    path('manager/tasks/new/', views_manager.create_task, name='create_task'),
    path('manager/tasks/<int:task_id>/assign/', views_manager.assign_queued_task, name='assign_queued_task'),
    path('manager/analytics/', views_manager.workload_analytics, name='workload_analytics'),
    path('employee/', views_employee.employee_dashboard, name='employee_dashboard'),
    path('employee/tasks/<int:task_id>/', views_employee.employee_task_detail, name='employee_task_detail'),
    path('employee/tasks/<int:task_id>/status/', views_employee.update_task_status, name='update_task_status'),
    path('api/manager/workload/',
     api_views.employee_workload_api,
     name='employee_workload_api'),
]
