from django.core.management.base import BaseCommand, CommandError

from cashflow.backups import MAX_BYTES, BackupError, import_backup
from cashflow.management.commands.export_finance import finance_user


class Command(BaseCommand):
    help = "Validate and import a finance backup into one person's empty books."

    def add_arguments(self, parser):
        parser.add_argument("path")
        parser.add_argument("--username")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        try:
            with open(options["path"], "rb") as source:
                counts = import_backup(
                    source.read(MAX_BYTES + 1), finance_user(options["username"]), dry_run=options["dry_run"])
        except (OSError, BackupError) as exc:
            raise CommandError(str(exc)) from exc
        action = "Validated (no changes)" if options["dry_run"] else "Imported"
        self.stdout.write(self.style.SUCCESS(f"{action}: {counts}"))
