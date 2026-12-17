from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from .backups import MAX_BYTES, BackupError, export_backup, import_backup


class ImportForm(forms.Form):
    backup = forms.FileField(label="Finance backup (.json)", widget=forms.ClearableFileInput(
        attrs={"accept": ".json", "class": "form-control"}))
    confirm = forms.BooleanField(label="I am restoring into an empty finance database.")

    def clean_backup(self):
        upload = self.cleaned_data["backup"]
        if upload.size > MAX_BYTES:
            raise forms.ValidationError("Backup exceeds the 20 MB limit.")
        return upload


@login_required
@require_http_methods(["GET", "POST"])
def backups(request):
    form = ImportForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        try:
            counts = import_backup(form.cleaned_data["backup"].read(MAX_BYTES + 1), request.user)
        except BackupError as exc:
            form.add_error("backup", str(exc))
        else:
            messages.success(request, f"Imported {sum(counts.values())} finance records.")
            return redirect("cashflow:dashboard")
    return render(request, "cashflow/backups.html", {"form": form})


@login_required
@require_GET
def export(request):
    response = HttpResponse(export_backup(request.user), content_type="application/json; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="cashflow-backup.json"'
    response["Cache-Control"] = "no-store"
    return response
