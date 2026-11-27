from django.core.management.base import BaseCommand, CommandError

from cashflow.backups import MAX_BYTES, BackupError, import_backup


class Command(BaseCommand):
    help = "Validate and import a finance backup into an empty finance database."

    def add_arguments(self, parser):
        parser.add_argument("path")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        try:
            with open(options["path"], "rb") as source:
                counts = import_backup(source.read(MAX_BYTES + 1), dry_run=options["dry_run"])
        except (OSError, BackupError) as exc:
            raise CommandError(str(exc)) from exc
        action = "Validated (no changes)" if options["dry_run"] else "Imported"
        self.stdout.write(self.style.SUCCESS(f"{action}: {counts}"))
