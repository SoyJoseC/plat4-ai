import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile

from .backups import BackupError, MODELS, export_backup, import_backup
from .models import Account, Category, Expense, Income, Transfer


class BackupTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ada", password="a-long-secret")
        bank = Account.objects.create(owner=self.user, name="Bank", account_type="bank", opening_balance="100.25")
        cash = Account.objects.create(owner=self.user, name="Cash", account_type="cash", is_active=False)
        salary = Category.objects.create(owner=self.user, name="Salary", category_type="income")
        food = Category.objects.create(owner=self.user, name="Food", category_type="expense", is_active=False)
        Income.objects.create(account=bank, category=salary, amount="50.25", payer_name="José")
        Expense.objects.create(account=bank, category=food, amount="10.10")
        Transfer.objects.create(from_account=bank, to_account=cash, amount="20.20")
        self.content = export_backup(self.user)

    def empty_finance(self):
        for model in reversed(list(MODELS.values())):
            model.objects.all().delete()

    def test_round_trip_preserves_fields_relationships_and_balances(self):
        before = {account.name: account.current_balance for account in Account.objects.all()}
        original_date = Income.objects.get().created_at
        self.empty_finance()
        counts = import_backup(self.content, self.user)
        self.assertEqual(sum(counts.values()), 7)
        self.assertEqual(before, {a.name: a.current_balance for a in Account.objects.all()})
        self.assertEqual(Income.objects.get().payer_name, "José")
        self.assertEqual(Income.objects.get().created_at, original_date)
        self.assertFalse(Account.objects.get(name="Cash").is_active)
        self.assertEqual(Transfer.objects.get().to_account.name, "Cash")
        Account.objects.create(owner=self.user, name="Next", account_type="cash")

    def test_nonempty_database_rejected(self):
        with self.assertRaises(BackupError):
            import_backup(self.content, self.user)
        self.assertEqual(Account.objects.count(), 2)

    def test_invalid_finance_and_reference_roll_back(self):
        self.empty_finance()
        for change in ({"amount": "-1.00"}, {"to_account_id": 99999},
                       {"to_account_id": json.loads(self.content)["data"]["transfers"][0]["from_account_id"]}):
            payload = json.loads(self.content)
            payload["data"]["transfers"][0].update(change)
            with self.subTest(change=change), self.assertRaises(BackupError):
                import_backup(json.dumps(payload), self.user)
            self.assertFalse(Account.objects.exists())

    def test_dry_run_and_malformed_files(self):
        self.empty_finance()
        import_backup(self.content, self.user, dry_run=True)
        self.assertFalse(Account.objects.exists())
        for content in ("not json", "[]", '{"format":"xcd-cashflow","version":2}',
                        '{"version":1,"version":1}'):
            with self.subTest(content=content), self.assertRaises(BackupError):
                import_backup(content, self.user)

    def test_commands_and_no_overwrite(self):
        with TemporaryDirectory() as directory:
            path = str(Path(directory) / "backup.json")
            call_command("export_finance", path, stdout=StringIO())
            with self.assertRaises(CommandError):
                call_command("export_finance", path)
            self.empty_finance()
            call_command("import_finance", path, dry_run=True, stdout=StringIO())
            self.assertFalse(Account.objects.exists())
            call_command("import_finance", path, stdout=StringIO())
            self.assertEqual(Transfer.objects.count(), 1)

    def test_browser_download_and_upload(self):
        self.client.force_login(self.user)
        response = self.client.get("/backups/export/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "no-store")
        self.empty_finance()
        response = self.client.post("/backups/", {
            "backup": SimpleUploadedFile("backup.json", response.content), "confirm": "on"})
        self.assertRedirects(response, "/")
        self.assertEqual(Expense.objects.count(), 1)
