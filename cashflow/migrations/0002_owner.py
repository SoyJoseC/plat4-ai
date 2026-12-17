import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def assign_existing_rows(apps, schema_editor):
    User = apps.get_model(*settings.AUTH_USER_MODEL.split("."))
    Account = apps.get_model("cashflow", "Account")
    Category = apps.get_model("cashflow", "Category")
    if not Account.objects.exists() and not Category.objects.exists():
        return
    user = User.objects.order_by("pk").first()
    if user is None:
        raise RuntimeError("Create a user before migrating finance records that have no owner.")
    Account.objects.filter(owner__isnull=True).update(owner_id=user.pk)
    Category.objects.filter(owner__isnull=True).update(owner_id=user.pk)


class Migration(migrations.Migration):

    dependencies = [
        ("cashflow", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="account",
            name="owner",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="accounts", to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name="category",
            name="owner",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="categories", to=settings.AUTH_USER_MODEL),
        ),
        migrations.RunPython(assign_existing_rows, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="account",
            name="owner",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="accounts", to=settings.AUTH_USER_MODEL),
        ),
        migrations.AlterField(
            model_name="category",
            name="owner",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="categories", to=settings.AUTH_USER_MODEL),
        ),
        migrations.AlterField(
            model_name="account",
            name="name",
            field=models.CharField(max_length=100),
        ),
        migrations.RemoveConstraint(
            model_name="category",
            name="unique_category_per_type",
        ),
        migrations.AddConstraint(
            model_name="account",
            constraint=models.UniqueConstraint(fields=("owner", "name"), name="unique_account_name_per_owner"),
        ),
        migrations.AddConstraint(
            model_name="category",
            constraint=models.UniqueConstraint(fields=("owner", "name", "category_type"), name="unique_category_per_owner"),
        ),
    ]
