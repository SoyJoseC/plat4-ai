import django.db.models.deletion
from django.db import migrations, models


def assign_accounts(apps, schema_editor):
    RecurringIncome = apps.get_model("cashflow", "RecurringIncome")
    Account = apps.get_model("cashflow", "Account")
    for item in RecurringIncome.objects.filter(account__isnull=True):
        account = Account.objects.filter(owner_id=item.owner_id).order_by("pk").first()
        if account is None:
            item.delete()
        else:
            item.account_id = account.pk
            item.save(update_fields=["account"])


class Migration(migrations.Migration):

    dependencies = [
        ("cashflow", "0003_plans"),
    ]

    operations = [
        migrations.AddField(
            model_name="recurringincome",
            name="account",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="recurring_incomes",
                to="cashflow.account",
            ),
        ),
        migrations.RunPython(assign_accounts, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="recurringincome",
            name="account",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="recurring_incomes",
                to="cashflow.account",
            ),
        ),
    ]
