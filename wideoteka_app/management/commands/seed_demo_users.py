import os
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction


EMPLOYEE_PERMISSIONS = {
    "view_customer", "add_customer", "change_customer",
    "view_movie", "view_rental", "add_rental", "change_rental",
}
MANAGER_PERMISSIONS = {
    f"{action}_{model}"
    for model in ("customer", "rental", "movie", "genre", "actor", "director")
    for action in ("view", "add", "change", "delete")
} | {"can_access_dashboard"}


def require_local_demo_database():
    database = connection.settings_dict
    explicit_path = os.environ.get("VIDEO_CLUB_DATABASE")
    if (
        not settings.DEBUG or os.environ.get("VIDEO_CLUB_DEMO") != "1"
        or database["ENGINE"] != "django.db.backends.sqlite3" or not explicit_path
    ):
        raise CommandError("Use an explicit demo.sqlite3 database with VIDEO_CLUB_DEMO=1 and DEBUG enabled.")

    path = Path(explicit_path).resolve()
    if path.name != "demo.sqlite3" or path != Path(database["NAME"]).resolve():
        raise CommandError("This command only runs against the separate demo.sqlite3 database.")


class Command(BaseCommand):
    help = "Create three accounts with public passwords in a local demo database."

    @transaction.atomic
    def handle(self, *args, **options):
        require_local_demo_database()
        user_model = get_user_model()
        roles = (
            ("demo-manager", "DemoManager123!", "Demo Managers", True, MANAGER_PERMISSIONS),
            ("demo-employee", "DemoEmployee123!", "Demo Employees", False, EMPLOYEE_PERMISSIONS),
        )
        if user_model.objects.exists() or Group.objects.filter(name__in=[role[2] for role in roles]).exists():
            raise CommandError("Use a demo database without existing users or demo groups.")

        for username, password, group_name, staff, codenames in roles:
            permissions = Permission.objects.filter(
                content_type__app_label="wideoteka_app", codename__in=codenames,
            )
            if set(permissions.values_list("codename", flat=True)) != codenames:
                raise CommandError("Required permissions are missing. Run migrate first.")
            group = Group.objects.create(name=group_name)
            group.permissions.set(permissions)
            user = user_model.objects.create_user(username=username, password=password, is_staff=staff)
            user.groups.add(group)
        user_model.objects.create_superuser(username="demo-admin", password="DemoAdmin123!")
        self.stdout.write(self.style.SUCCESS("Created demo-admin, demo-manager, and demo-employee."))
