from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from project_1.models import (
    Department,
    InviteToken,
    Skill,
    Task,
    UserProfile,
    WorkloadThreshold,
)

User = get_user_model()


class Command(BaseCommand):
    help = 'Seed idempotent demo departments, skills, users, invites, and tasks for WorkBalance.'

    def handle(self, *args, **options):
        WorkloadThreshold.get_solo()

        dept_names = ['Engineering', 'DevOps', 'QA']
        departments = {}
        for name in dept_names:
            dept, _ = Department.objects.get_or_create(name=name)
            departments[name] = dept

        skill_names = [
            'Django',
            'PostgreSQL',
            'Python',
            'REST APIs',
            'Docker',
            'Kubernetes',
            'Playwright',
            'Security',
        ]
        skills = {}
        for name in skill_names:
            skill, _ = Skill.objects.get_or_create(name=name)
            skills[name] = skill

        demo_password = 'WorkBalance123!'

        users_spec = [
            {
                'username': 'david.kim',
                'email': 'david.kim@workbalance.io',
                'first_name': 'David',
                'last_name': 'Kim',
                'role': UserProfile.Role.ADMIN,
                'job_title': 'System Admin',
                'department': None,
                'capacity_pts': 10,
                'skills': [],
                'active': True,
            },
            {
                'username': 'elena.rostova',
                'email': 'elena.rostova@workbalance.io',
                'first_name': 'Elena',
                'last_name': 'Rostova',
                'role': UserProfile.Role.MANAGER,
                'job_title': 'Engineering Manager',
                'department': departments['Engineering'],
                'capacity_pts': 10,
                'skills': [],
                'active': True,
            },
            {
                'username': 'maya.lin',
                'email': 'maya.lin@workbalance.io',
                'first_name': 'Maya',
                'last_name': 'Lin',
                'role': UserProfile.Role.EMPLOYEE,
                'job_title': 'Backend Engineer',
                'department': departments['Engineering'],
                'capacity_pts': 10,
                'skills': ['Django', 'PostgreSQL', 'Python', 'REST APIs'],
                'active': True,
            },
            {
                'username': 'marcus.vance',
                'email': 'marcus.vance@workbalance.io',
                'first_name': 'Marcus',
                'last_name': 'Vance',
                'role': UserProfile.Role.EMPLOYEE,
                'job_title': 'DevOps Engineer',
                'department': departments['DevOps'],
                'capacity_pts': 10,
                'skills': ['Docker', 'PostgreSQL', 'Django', 'Kubernetes'],
                'active': True,
            },
            {
                'username': 'priya.nair',
                'email': 'priya.nair@workbalance.io',
                'first_name': 'Priya',
                'last_name': 'Nair',
                'role': UserProfile.Role.EMPLOYEE,
                'job_title': 'QA Automation Engineer',
                'department': departments['QA'],
                'capacity_pts': 10,
                'skills': ['Playwright', 'REST APIs', 'Python'],
                'active': True,
            },
            {
                'username': 'jordan.patel',
                'email': 'jordan.patel@workbalance.io',
                'first_name': 'Jordan',
                'last_name': 'Patel',
                'role': UserProfile.Role.EMPLOYEE,
                'job_title': 'QA Engineer',
                'department': departments['QA'],
                'capacity_pts': 10,
                'skills': ['Playwright', 'REST APIs'],
                'active': False,
            },
        ]

        users_by_name = {}
        for spec in users_spec:
            user, created = User.objects.get_or_create(
                username=spec['username'],
                defaults={
                    'email': spec['email'],
                    'first_name': spec['first_name'],
                    'last_name': spec['last_name'],
                    'is_active': spec['active'],
                },
            )
            if created:
                if spec['active']:
                    user.set_password(demo_password)
                else:
                    user.set_unusable_password()
                user.save()

            profile = user.profile
            profile.role = spec['role']
            profile.job_title = spec['job_title']
            profile.department = spec['department']
            profile.capacity_pts = spec['capacity_pts']
            profile.save()
            profile.skills.set([skills[s] for s in spec['skills']])
            users_by_name[spec['username']] = user

        jordan = users_by_name['jordan.patel']
        if not jordan.is_active and not jordan.invite_tokens.filter(used_at__isnull=True).exists():
            InviteToken.objects.create(
                user=jordan,
                created_by=users_by_name['david.kim'],
            )

        today = timezone.localdate()
        manager = users_by_name['elena.rostova']

        tasks_spec = [
            {
                'title': 'API rate limiter refactor',
                'description': 'Implement sliding-window rate limiting backed by PostgreSQL rules.',
                'complexity': 3,
                'priority': Task.Priority.HIGH,
                'deadline': today + timedelta(days=3),
                'status': Task.Status.IN_PROGRESS,
                'assigned_to': users_by_name['maya.lin'],
                'skills': ['Django', 'PostgreSQL'],
            },
            {
                'title': 'Supabase connection pool audit',
                'description': 'Review pool limits and statement timeout settings.',
                'complexity': 2,
                'priority': Task.Priority.MEDIUM,
                'deadline': today + timedelta(days=5),
                'status': Task.Status.TODO,
                'assigned_to': users_by_name['maya.lin'],
                'skills': ['PostgreSQL', 'Python'],
            },
            {
                'title': 'Serializer unit test coverage',
                'description': 'Add edge-case validation tests for REST serializers.',
                'complexity': 1,
                'priority': Task.Priority.LOW,
                'deadline': today + timedelta(days=7),
                'status': Task.Status.COMPLETED,
                'assigned_to': users_by_name['maya.lin'],
                'skills': ['Django', 'REST APIs'],
            },
            {
                'title': 'Docker multi-stage build optimization',
                'description': 'Reduce container image size and improve layer caching.',
                'complexity': 4,
                'priority': Task.Priority.HIGH,
                'deadline': today + timedelta(days=4),
                'status': Task.Status.IN_PROGRESS,
                'assigned_to': users_by_name['marcus.vance'],
                'skills': ['Docker'],
            },
            {
                'title': 'Kubernetes ingress TLS rotation',
                'description': 'Verify cert-manager renewal and zero-downtime reload.',
                'complexity': 4,
                'priority': Task.Priority.MEDIUM,
                'deadline': today + timedelta(days=6),
                'status': Task.Status.TODO,
                'assigned_to': users_by_name['marcus.vance'],
                'skills': ['Kubernetes', 'Docker'],
            },
            {
                'title': 'Playwright regression suite',
                'description': 'Automate end-to-end auth and task status smoke tests.',
                'complexity': 2,
                'priority': Task.Priority.MEDIUM,
                'deadline': today + timedelta(days=5),
                'status': Task.Status.IN_PROGRESS,
                'assigned_to': users_by_name['priya.nair'],
                'skills': ['Playwright', 'REST APIs'],
            },
            {
                'title': 'PostgreSQL Read Replica Failover',
                'description': 'Test automated failover and connection drain behavior.',
                'complexity': 3,
                'priority': Task.Priority.HIGH,
                'deadline': today + timedelta(days=4),
                'status': Task.Status.UNASSIGNED,
                'assigned_to': None,
                'skills': ['Django', 'PostgreSQL'],
            },
            {
                'title': 'Kubernetes Security Audit',
                'description': 'Audit RBAC policies, network policies, and pod security standards.',
                'complexity': 5,
                'priority': Task.Priority.HIGH,
                'deadline': today + timedelta(days=8),
                'status': Task.Status.UNASSIGNED,
                'assigned_to': None,
                'skills': ['Docker', 'Kubernetes', 'Security'],
            },
        ]

        for tspec in tasks_spec:
            task, created = Task.objects.get_or_create(
                title=tspec['title'],
                defaults={
                    'description': tspec['description'],
                    'complexity': tspec['complexity'],
                    'priority': tspec['priority'],
                    'deadline': tspec['deadline'],
                    'status': tspec['status'],
                    'assigned_to': tspec['assigned_to'],
                    'created_by': manager,
                },
            )
            if created:
                task.required_skills.set([skills[s] for s in tspec['skills']])

        invite = jordan.invite_tokens.filter(used_at__isnull=True).first()
        self.stdout.write(self.style.SUCCESS('WorkBalance demo data seeded successfully.'))
        self.stdout.write(f'Demo password for active accounts: {demo_password}')
        self.stdout.write('  Admin:    david.kim@workbalance.io')
        self.stdout.write('  Manager:  elena.rostova@workbalance.io')
        self.stdout.write('  Employee: maya.lin@workbalance.io (50% Balanced)')
        self.stdout.write('  Employee: marcus.vance@workbalance.io (80% Near capacity)')
        self.stdout.write('  Employee: priya.nair@workbalance.io (20% Underutilized)')
        if invite:
            self.stdout.write(f'  Pending invite URL: /activate/{invite.token}/')
