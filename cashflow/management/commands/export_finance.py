from django.core.management.base import BaseCommand, CommandError

from cashflow.backups import export_backup


class Command(BaseCommand):
    help = "Export all finance data to a new UTF-8 JSON file (never overwrites)."

    def add_arguments(self, parser):
        parser.add_argument("path")

    def handle(self, *args, **options):
        content = export_backup()
        try:
            with open(options["path"], "x", encoding="utf-8") as output:
                output.write(content)
        except OSError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS("Finance backup exported."))
