from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Department, InviteToken, Skill, Task, UserProfile, WorkloadThreshold
from .services import build_weekly_completion_stats, recommend_candidates

User = get_user_model()


class WorkloadAndRecommendationTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name='Engineering')
        self.django_skill = Skill.objects.create(name='Django')
        self.pg_skill = Skill.objects.create(name='PostgreSQL')
        self.docker_skill = Skill.objects.create(name='Docker')

        self.maya = User.objects.create_user(
            username='maya', email='maya.lin@workbalance.io', password='Password123!'
        )
        self.maya.profile.role = UserProfile.Role.EMPLOYEE
        self.maya.profile.department = self.dept
        self.maya.profile.capacity_pts = 10
        self.maya.profile.save()
        self.maya.profile.skills.add(self.django_skill, self.pg_skill)

        self.marcus = User.objects.create_user(
            username='marcus', email='marcus.vance@workbalance.io', password='Password123!'
        )
        self.marcus.profile.role = UserProfile.Role.EMPLOYEE
        self.marcus.profile.department = self.dept
        self.marcus.profile.capacity_pts = 10
        self.marcus.profile.save()
        self.marcus.profile.skills.add(self.django_skill, self.pg_skill, self.docker_skill)

        Task.objects.create(
            title='API rate limiter',
            complexity=3,
            status=Task.Status.IN_PROGRESS,
            assigned_to=self.maya,
        )
        Task.objects.create(
            title='Legacy cluster migration',
            complexity=8,
            status=Task.Status.IN_PROGRESS,
            assigned_to=self.marcus,
        )

    def test_workload_bands_and_completion_frees_capacity(self):
        thresholds = WorkloadThreshold.get_solo()
        self.assertEqual(thresholds.classify(20), ('underutilized', 'Underutilized'))
        self.assertEqual(thresholds.classify(60), ('balanced', 'Balanced'))
        self.assertEqual(thresholds.classify(90), ('near_capacity', 'Near capacity'))
        self.assertEqual(thresholds.classify(110), ('overloaded', 'Overloaded'))

        self.assertEqual(self.maya.profile.active_points, 3)
        self.assertEqual(self.maya.profile.workload_percentage, 30)

        task = self.maya.assigned_tasks.first()
        task.status = Task.Status.COMPLETED
        task.save()

        self.assertEqual(self.maya.profile.active_points, 0)
        self.assertEqual(self.maya.profile.remaining_points, 10)

    def test_recommendation_engine_ranks_eligible_before_over_capacity(self):
        recs = recommend_candidates(
            required_skill_ids=[self.django_skill.id, self.pg_skill.id],
            complexity=3,
        )
        self.assertEqual([r.profile.user for r in recs], [self.maya, self.marcus])
        self.assertTrue(recs[0].is_eligible)
        self.assertEqual(recs[0].projected_pct, 60)
        self.assertFalse(recs[1].is_eligible)
        self.assertTrue(recs[1].is_over_capacity)
        self.assertEqual(recs[1].projected_pct, 110)

        docker_recs = recommend_candidates(
            required_skill_ids=[self.docker_skill.id],
            complexity=2,
        )
        self.assertEqual([r.profile.user for r in docker_recs], [self.marcus])


class AuthAndInviteFlowTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(
            username='elena',
            email='elena.rostova@workbalance.io',
            password='Password123!',
            first_name='Elena',
            last_name='Rostova',
        )
        self.manager.profile.role = UserProfile.Role.MANAGER
        self.manager.profile.save()

    def test_login_by_email_redirects_to_role_dashboard(self):
        resp = self.client.get(reverse('dashboard'))
        self.assertRedirects(resp, f"{reverse('login')}?next=/")

        login_resp = self.client.post(
            reverse('login'),
            {'identifier': 'elena.rostova@workbalance.io', 'password': 'Password123!'},
            follow=True,
        )
        self.assertRedirects(login_resp, reverse('manager_dashboard'))
        self.assertContains(login_resp, 'Manager Dashboard')
        self.assertContains(login_resp, 'Elena Rostova')

    def test_invite_activation_and_logout(self):
        invited = User.objects.create_user(
            username='jordan',
            email='jordan.patel@workbalance.io',
            password=None,
            is_active=False,
        )
        invited.set_unusable_password()
        invited.save()
        invite = InviteToken.objects.create(user=invited, created_by=self.manager)

        get_resp = self.client.get(reverse('set_password', args=[invite.token]))
        self.assertContains(get_resp, 'Activate your account')

        post_resp = self.client.post(
            reverse('set_password', args=[invite.token]),
            {'password': 'SecurePass123', 'confirm_password': 'SecurePass123'},
            follow=True,
        )
        self.assertRedirects(post_resp, reverse('employee_dashboard'))
        invite.refresh_from_db()
        invited.refresh_from_db()
        self.assertTrue(invite.is_used)
        self.assertTrue(invited.is_active)

        reused_resp = self.client.get(reverse('set_password', args=[invite.token]))
        self.assertContains(reused_resp, 'Account already active')

        expired_invite = InviteToken.objects.create(
            user=invited,
            created_by=self.manager,
            expires_at=timezone.now() - timedelta(hours=1),
        )
        expired_resp = self.client.get(reverse('set_password', args=[expired_invite.token]))
        self.assertContains(expired_resp, 'Invite link expired or invalid')

        logout_resp = self.client.post(reverse('logout'), follow=True)
        self.assertRedirects(logout_resp, reverse('logged_out'))
        self.assertContains(logout_resp, 'You are signed out')


class RoleAccessAndWorkflowTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name='Engineering')
        self.skill_django = Skill.objects.create(name='Django')
        self.skill_pg = Skill.objects.create(name='PostgreSQL')

        self.admin_user = User.objects.create_user(
            username='admin_dk', email='david.kim@workbalance.io', password='Password123!'
        )
        self.admin_user.profile.role = UserProfile.Role.ADMIN
        self.admin_user.profile.save()

        self.manager_user = User.objects.create_user(
            username='mgr_elena', email='elena@workbalance.io', password='Password123!'
        )
        self.manager_user.profile.role = UserProfile.Role.MANAGER
        self.manager_user.profile.department = self.dept
        self.manager_user.profile.save()

        self.emp_one = User.objects.create_user(
            username='emp_maya',
            email='maya@workbalance.io',
            password='Password123!',
            first_name='Maya',
            last_name='Lin',
        )
        self.emp_one.profile.role = UserProfile.Role.EMPLOYEE
        self.emp_one.profile.department = self.dept
        self.emp_one.profile.capacity_pts = 10
        self.emp_one.profile.save()
        self.emp_one.profile.skills.add(self.skill_django, self.skill_pg)

        self.emp_two = User.objects.create_user(
            username='emp_jordan',
            email='jordan@workbalance.io',
            password='Password123!',
            first_name='Jordan',
            last_name='Patel',
        )
        self.emp_two.profile.role = UserProfile.Role.EMPLOYEE
        self.emp_two.profile.department = self.dept
        self.emp_two.profile.capacity_pts = 10
        self.emp_two.profile.save()

    def test_role_based_access_restrictions(self):
        self.client.force_login(self.emp_one)
        self.assertEqual(self.client.get(reverse('admin_overview')).status_code, 403)
        self.assertEqual(self.client.get(reverse('manager_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('employee_dashboard')).status_code, 200)

        self.client.force_login(self.manager_user)
        self.assertEqual(self.client.get(reverse('admin_users')).status_code, 403)
        self.assertEqual(self.client.get(reverse('employee_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('manager_dashboard')).status_code, 200)

        self.client.force_login(self.admin_user)
        self.assertEqual(self.client.get(reverse('manager_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('employee_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('admin_overview')).status_code, 200)

    def test_admin_management_workflows(self):
        self.client.force_login(self.admin_user)

        resp = self.client.post(
            reverse('admin_departments_skills'),
            {'action': 'create_department', 'name': 'DevOps'},
            follow=True,
        )
        self.assertContains(resp, 'DevOps')
        self.assertTrue(Department.objects.filter(name='DevOps').exists())

        resp = self.client.post(
            reverse('admin_departments_skills'),
            {'action': 'create_skill', 'name': 'Docker'},
            follow=True,
        )
        self.assertTrue(Skill.objects.filter(name='Docker').exists())

        invite_resp = self.client.post(
            reverse('admin_users'),
            {
                'action': 'invite_user',
                'full_name': 'Sam Lee',
                'email': 'sam.lee@workbalance.io',
                'role': UserProfile.Role.EMPLOYEE,
                'department': self.dept.id,
                'capacity_pts': '12',
            },
        )
        self.assertEqual(invite_resp.status_code, 200)
        self.assertTrue(User.objects.filter(email='sam.lee@workbalance.io').exists())
        self.assertContains(invite_resp, '/activate/')

        self.client.post(
            reverse('admin_users'),
            {
                'action': 'update_thresholds',
                'underutilized_max': '35',
                'balanced_max': '75',
                'near_capacity_max': '100',
            },
        )
        thresholds = WorkloadThreshold.get_solo()
        self.assertEqual(thresholds.underutilized_max, 35)
        self.assertEqual(thresholds.balanced_max, 75)

    def test_manager_team_task_recommendation_and_analytics(self):
        self.client.force_login(self.manager_user)

        # Update employee skills and capacity
        self.client.post(
            reverse('team_skills'),
            {
                'action': 'update_employee',
                'profile_id': self.emp_two.profile.id,
                'department': self.dept.id,
                'capacity_pts': '15',
                'skills': [self.skill_django.id],
            },
        )
        self.emp_two.profile.refresh_from_db()
        self.assertEqual(self.emp_two.profile.capacity_pts, 15)
        self.assertEqual(list(self.emp_two.profile.skills.all()), [self.skill_django])

        # Preview recommendations for a task requiring Django + PostgreSQL
        preview_resp = self.client.post(
            reverse('create_task'),
            {
                'action': 'preview',
                'title': 'Read Replica Failover',
                'complexity': '3',
                'priority': Task.Priority.HIGH,
                'required_skills': [self.skill_django.id, self.skill_pg.id],
            },
        )
        self.assertContains(preview_resp, 'Maya Lin')
        self.assertContains(preview_resp, '30% · Recommended')
        self.assertContains(preview_resp, '1 eligible')

        # Create and assign task directly
        assign_resp = self.client.post(
            reverse('create_task'),
            {
                'action': 'assign_candidate',
                'title': 'Read Replica Failover',
                'complexity': '4',
                'priority': Task.Priority.HIGH,
                'required_skills': [self.skill_django.id, self.skill_pg.id],
                'assignee_id': self.emp_one.id,
            },
            follow=True,
        )
        self.assertRedirects(assign_resp, reverse('manager_dashboard'))
        created_task = Task.objects.get(title='Read Replica Failover')
        self.assertEqual(created_task.assigned_to, self.emp_one)
        self.assertEqual(created_task.status, Task.Status.TODO)
        self.assertFalse(created_task.overload_override)

        # Save to unassigned queue and check analytics page
        self.client.post(
            reverse('create_task'),
            {
                'action': 'save_queue',
                'title': 'Queued Security Audit',
                'complexity': '5',
                'priority': Task.Priority.MEDIUM,
                'required_skills': [self.skill_django.id],
            },
        )
        self.assertTrue(
            Task.objects.filter(title='Queued Security Audit', status=Task.Status.UNASSIGNED).exists()
        )
        analytics_resp = self.client.get(reverse('workload_analytics'))
        self.assertContains(analytics_resp, 'Employee distribution by band')

    def test_employee_dashboard_task_detail_and_status_updates(self):
        task = Task.objects.create(
            title='Serializer refactor',
            complexity=4,
            priority=Task.Priority.HIGH,
            status=Task.Status.TODO,
            assigned_to=self.emp_one,
            created_by=self.manager_user,
        )

        # Other employee cannot access emp_one's task
        self.client.force_login(self.emp_two)
        self.assertEqual(
            self.client.get(reverse('employee_task_detail', args=[task.id])).status_code, 403
        )
        self.assertEqual(
            self.client.post(
                reverse('update_task_status', args=[task.id]), {'status': Task.Status.COMPLETED}
            ).status_code,
            403,
        )

        # Owning employee can view dashboard, detail, and mark completed to free capacity
        self.client.force_login(self.emp_one)
        dash_resp = self.client.get(reverse('employee_dashboard'))
        self.assertContains(dash_resp, '4 / 10 pts active')
        self.assertContains(dash_resp, 'Serializer refactor')

        detail_resp = self.client.get(reverse('employee_task_detail', args=[task.id]))
        self.assertContains(detail_resp, 'Serializer refactor')

        self.client.post(
            reverse('update_task_status', args=[task.id]),
            {'status': Task.Status.COMPLETED},
            follow=True,
        )
        task.refresh_from_db()
        self.assertEqual(task.status, Task.Status.COMPLETED)
        self.assertIsNotNone(task.completed_at)
        self.assertEqual(self.emp_one.profile.active_points, 0)

    def test_view_input_edge_cases_do_not_crash(self):
        # Empty login identifier must not match users with blank email
        User.objects.create_user(username='blank_email_user', email='', password='Password123!')
        login_resp = self.client.post(
            reverse('login'), {'identifier': '', 'password': 'Password123!'}
        )
        self.assertEqual(login_resp.status_code, 200)
        self.assertFalse(login_resp.wsgi_request.user.is_authenticated)

        # Manager create_task with missing assignee_id or bad deadline returns 200 with error, not 500
        self.client.force_login(self.manager_user)
        bad_assign = self.client.post(
            reverse('create_task'),
            {
                'action': 'assign_candidate',
                'title': 'Bad assign task',
                'complexity': '3',
                'priority': Task.Priority.MEDIUM,
                'assignee_id': '',
            },
        )
        self.assertEqual(bad_assign.status_code, 200)
        self.assertFalse(Task.objects.filter(title='Bad assign task').exists())

        bad_date = self.client.post(
            reverse('create_task'),
            {
                'action': 'save_queue',
                'title': 'Bad date task',
                'complexity': '3',
                'priority': Task.Priority.MEDIUM,
                'deadline': 'not-a-date',
            },
        )
        self.assertEqual(bad_date.status_code, 200)
        self.assertFalse(Task.objects.filter(title='Bad date task').exists())

        # Non-numeric query/post IDs redirect cleanly instead of raising ValueError
        self.assertEqual(self.client.get(f"{reverse('team_skills')}?edit=abc").status_code, 200)
        self.assertRedirects(
            self.client.post(
                reverse('team_skills'), {'action': 'update_employee', 'profile_id': 'abc'}
            ),
            reverse('team_skills'),
        )


class SeedAndFullRenderDiscrepancyTests(TestCase):
    def test_seed_command_is_idempotent_and_all_pages_render(self):
        call_command('seed_workbalance')
        call_command('seed_workbalance')

        self.assertEqual(Department.objects.count(), 3)
        self.assertEqual(Skill.objects.count(), 8)
        self.assertEqual(UserProfile.objects.count(), 6)
        self.assertEqual(Task.objects.count(), 8)
        self.assertEqual(InviteToken.objects.filter(used_at__isnull=True).count(), 1)

        # Admin GET routes
        admin = User.objects.get(username='david.kim')
        self.client.force_login(admin)
        for url_name in ('admin_overview', 'admin_users', 'admin_departments_skills'):
            self.assertEqual(self.client.get(reverse(url_name)).status_code, 200)

        # Manager GET routes including ?edit and ?task_id
        manager = User.objects.get(username='elena.rostova')
        maya = User.objects.get(username='maya.lin')
        queued_task = Task.objects.filter(status=Task.Status.UNASSIGNED).first()
        self.client.force_login(manager)
        for url_name in ('manager_dashboard', 'team_skills', 'create_task', 'workload_analytics'):
            self.assertEqual(self.client.get(reverse(url_name)).status_code, 200)
        self.assertEqual(
            self.client.get(f"{reverse('team_skills')}?edit={maya.profile.id}").status_code, 200
        )
        self.assertEqual(
            self.client.get(f"{reverse('create_task')}?task_id={queued_task.id}").status_code, 200
        )

        # Employee GET routes
        self.client.force_login(maya)
        self.assertEqual(self.client.get(reverse('employee_dashboard')).status_code, 200)
        maya_task = maya.assigned_tasks.first()
        self.assertEqual(
            self.client.get(reverse('employee_task_detail', args=[maya_task.id])).status_code, 200
        )

    def test_overload_override_queued_assignment_and_analytics_consistency(self):
        call_command('seed_workbalance')
        manager = User.objects.get(username='elena.rostova')
        marcus = User.objects.get(username='marcus.vance')  # Starts at 8 / 10 pts (80%)
        queued_k8s = Task.objects.get(title='Kubernetes Security Audit')  # 5 pts -> 130% overload

        self.client.force_login(manager)
        assign_resp = self.client.post(
            reverse('assign_queued_task', args=[queued_k8s.id]),
            {'assignee_id': marcus.id},
            follow=True,
        )
        self.assertRedirects(assign_resp, reverse('manager_dashboard'))
        queued_k8s.refresh_from_db()
        self.assertEqual(queued_k8s.assigned_to, marcus)
        self.assertEqual(queued_k8s.status, Task.Status.TODO)
        self.assertTrue(queued_k8s.overload_override)
        self.assertEqual(marcus.profile.workload_percentage, 130)
        self.assertContains(assign_resp, 'Overloaded')

        # Weekly stats includes the seeded completed 1-pt task in 'This wk'
        weekly = build_weekly_completion_stats(weeks=5)
        self.assertEqual(weekly[-1]['label'], 'This wk')
        self.assertEqual(weekly[-1]['points'], 1)
        analytics_resp = self.client.get(reverse('workload_analytics'))
        self.assertContains(analytics_resp, 'Serializer unit test coverage')

    def test_resend_invite_invalidates_prior_token_and_threshold_propagation(self):
        call_command('seed_workbalance')
        admin = User.objects.get(username='david.kim')
        jordan = User.objects.get(username='jordan.patel')
        old_invite = jordan.invite_tokens.filter(used_at__isnull=True).first()

        self.client.force_login(admin)
        self.client.post(
            reverse('admin_users'),
            {'action': 'resend_invite', 'profile_id': jordan.profile.id},
        )
        old_invite.refresh_from_db()
        self.assertTrue(old_invite.is_expired)
        new_invite = jordan.invite_tokens.exclude(id=old_invite.id).first()
        self.assertTrue(new_invite.is_valid)

        # Old link shows expired, new link shows valid
        self.client.logout()
        self.assertContains(
            self.client.get(reverse('set_password', args=[old_invite.token])),
            'Invite link expired or invalid',
        )
        self.assertContains(
            self.client.get(reverse('set_password', args=[new_invite.token])),
            'Activate your account',
        )

        # Lowering balanced_max from 79 to 45 moves Maya (50%) into Near capacity
        self.client.force_login(admin)
        self.client.post(
            reverse('admin_users'),
            {
                'action': 'update_thresholds',
                'underutilized_max': '30',
                'balanced_max': '45',
                'near_capacity_max': '100',
            },
        )
        maya = User.objects.get(username='maya.lin')
        self.client.force_login(maya)
        emp_resp = self.client.get(reverse('employee_dashboard'))
        self.assertContains(emp_resp, '50% · Near capacity')

    def test_manager_register_employee_forces_employee_role(self):
        call_command('seed_workbalance')
        manager = User.objects.get(username='elena.rostova')
        dept = Department.objects.get(name='QA')
        skill = Skill.objects.get(name='Playwright')

        self.client.force_login(manager)
        resp = self.client.post(
            reverse('team_skills'),
            {
                'action': 'register_employee',
                'full_name': 'Alex Rivera',
                'email': 'alex.rivera@workbalance.io',
                'department': dept.id,
                'capacity_pts': '12',
                'skills': [skill.id],
            },
        )
        self.assertEqual(resp.status_code, 200)
        new_user = User.objects.get(email='alex.rivera@workbalance.io')
        self.assertEqual(new_user.profile.role, UserProfile.Role.EMPLOYEE)
        self.assertFalse(new_user.is_active)
        self.assertEqual(list(new_user.profile.skills.all()), [skill])
