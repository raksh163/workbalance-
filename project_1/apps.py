from django.apps import AppConfig


class Project1Config(AppConfig):
    name = 'project_1'

    def ready(self):
        from . import signals  # noqa: F401
