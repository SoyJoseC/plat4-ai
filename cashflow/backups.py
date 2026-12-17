"""Portable finance-only backups. Stop other writers during export/import."""
import json
from datetime import datetime

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import IntegrityError, models, transaction
from django.utils import timezone

from .models import Account, Category, Expense, Income, Transfer

MODELS = {"accounts": Account, "categories": Category, "incomes": Income,
          "expenses": Expense, "transfers": Transfer}
MAX_BYTES = 20 * 1024 * 1024


class BackupError(ValueError):
    pass


class BackupEncoder(DjangoJSONEncoder):
    def default(self, value):
        if isinstance(value, datetime):
            return value.isoformat()
        return super().default(value)


def _owned(owner):
    return {
        "accounts": Account.objects.filter(owner=owner),
        "categories": Category.objects.filter(owner=owner),
        "incomes": Income.objects.filter(account__owner=owner),
        "expenses": Expense.objects.filter(account__owner=owner),
        "transfers": Transfer.objects.filter(from_account__owner=owner),
    }


def _file_fields(model):
    return {field.attname: field for field in model._meta.fields if field.name != "owner"}


def _rows(queryset):
    rows = []
    for row in queryset.order_by("pk").values():
        row.pop("owner_id", None)
        rows.append(row)
    return rows


def export_backup(owner):
    with transaction.atomic():
        data = {name: _rows(queryset) for name, queryset in _owned(owner).items()}
    return json.dumps({"format": "xcd-cashflow", "version": 1, "currency": "XCD",
                       "exported_at": timezone.now(), "data": data},
                      cls=BackupEncoder, ensure_ascii=False, indent=2)


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise BackupError("Duplicate JSON keys are not allowed.")
        result[key] = value
    return result


def import_backup(content, owner, *, dry_run=False):
    if len(content) > MAX_BYTES:
        raise BackupError("Backup exceeds the 20 MB limit.")
    try:
        payload = json.loads(content, object_pairs_hook=_unique_keys)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise BackupError("Invalid UTF-8 JSON backup.") from exc
    if (not isinstance(payload, dict) or payload.get("format") != "xcd-cashflow"
            or type(payload.get("version")) is not int or payload["version"] != 1
            or payload.get("currency") != "XCD"):
        raise BackupError("Expected an XCD Cashflow version 1 backup.")
    data = payload.get("data")
    if not isinstance(data, dict) or set(data) != set(MODELS):
        raise BackupError("Backup must contain all five finance collections.")
    try:
        with transaction.atomic():
            if any(queryset.exists() for queryset in _owned(owner).values()):
                raise BackupError("Import requires an empty finance database. Existing data was not changed.")
            # New primary keys are allocated by the destination database. This
            # avoids PostgreSQL sequence problems while preserving relationships.
            id_maps = {}
            counts = {}
            for name, model in MODELS.items():
                rows = data[name]
                if not isinstance(rows, list):
                    raise BackupError(f"{name} must be a list.")
                fields = _file_fields(model)
                mapping = id_maps[model] = {}
                for index, row in enumerate(rows, 1):
                    if not isinstance(row, dict) or set(row) != set(fields):
                        raise BackupError(f"{name} record {index}: missing or unknown fields.")
                    values = {}
                    for key, field in fields.items():
                        value = row[key]
                        if key == "id" or field.is_relation:
                            valid = type(value) is int and value > 0
                        elif isinstance(field, models.BooleanField):
                            valid = type(value) is bool
                        else:
                            valid = isinstance(value, str)
                        if not valid:
                            raise BackupError(f"{name} record {index}: invalid {key} type.")
                        if field.is_relation:
                            value = id_maps[field.related_model].get(value)
                            if value is None:
                                raise BackupError(f"{name} record {index}: unknown {key} reference.")
                        values[key] = field.to_python(value)
                    source_id = values.pop("id")
                    if source_id in mapping:
                        raise BackupError(f"{name}: duplicate record ID.")
                    for key in ("created_at", "updated_at"):
                        if timezone.is_naive(values[key]):
                            raise BackupError(f"{name}: {key} must include a timezone.")
                    if model in (Account, Category):
                        values["owner"] = owner
                    obj = model(**values)
                    obj.full_clean()
                    obj.save()
                    # auto_now/auto_now_add are bypassed only for validated audit
                    # timestamps, so a migration retains the original history.
                    model.objects.filter(pk=obj.pk).update(
                        created_at=values["created_at"], updated_at=values["updated_at"])
                    mapping[source_id] = obj.pk
                counts[name] = len(rows)
            if dry_run:
                transaction.set_rollback(True)
            return counts
    except (ValidationError, IntegrityError, ObjectDoesNotExist, ValueError, OverflowError) as exc:
        if isinstance(exc, BackupError):
            raise
        raise BackupError("Backup failed finance validation; no records were imported.") from exc
