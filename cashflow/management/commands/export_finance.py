from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from cashflow.backups import export_backup


def finance_user(username):
    users = get_user_model().objects.all()
    if username:
        try:
            return users.get(username=username)
        except get_user_model().DoesNotExist as exc:
            raise CommandError(f"No user named {username}.") from exc
    if users.count() == 1:
        return users.get()
    raise CommandError("Pass --username. More than one person can own finance records.")


class Command(BaseCommand):
    help = "Export one person's finance data to a new UTF-8 JSON file (never overwrites)."

    def add_arguments(self, parser):
        parser.add_argument("path")
        parser.add_argument("--username")

    def handle(self, *args, **options):
        content = export_backup(finance_user(options["username"]))
        try:
            with open(options["path"], "x", encoding="utf-8") as output:
                output.write(content)
        except OSError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS("Finance backup exported."))
