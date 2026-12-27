from django import forms

from .models import Account, Category, Expense, Fund, Income, Loan, RecurringExpense, RecurringIncome, Transfer


class StyledModelForm(forms.ModelForm):
    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs["class"] = "form-check-input"


class AccountForm(StyledModelForm):
    class Meta:
        model = Account
        fields = ["name", "account_type", "opening_balance", "is_active"]


class CategoryForm(StyledModelForm):
    class Meta:
        model = Category
        fields = ["name", "category_type", "description", "is_active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}


class TransactionForm(StyledModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "account" in self.fields:
            self.fields["account"].queryset = Account.objects.filter(is_active=True, owner=self.user)


class IncomeForm(TransactionForm):
    class Meta:
        model = Income
        fields = ["account", "category", "amount", "transaction_date", "payer_name", "note"]
        widgets = {"transaction_date": forms.DateInput(attrs={"type": "date"}), "note": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(
            is_active=True, category_type=Category.Type.INCOME, owner=self.user)


class ExpenseForm(TransactionForm):
    class Meta:
        model = Expense
        fields = ["account", "category", "amount", "transaction_date", "payee_name", "note"]
        widgets = {"transaction_date": forms.DateInput(attrs={"type": "date"}), "note": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(
            is_active=True, category_type=Category.Type.EXPENSE, owner=self.user)


class TransferForm(StyledModelForm):
    class Meta:
        model = Transfer
        fields = ["from_account", "to_account", "amount", "transaction_date", "note"]
        widgets = {"transaction_date": forms.DateInput(attrs={"type": "date"}), "note": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        active = Account.objects.filter(is_active=True, owner=self.user)
        self.fields["from_account"].queryset = active
        self.fields["to_account"].queryset = active


class FundForm(StyledModelForm):
    class Meta:
        model = Fund
        fields = ["name", "target_amount", "is_active"]


class RecurringIncomeForm(StyledModelForm):
    class Meta:
        model = RecurringIncome
        fields = ["name", "kind", "account", "amount", "is_active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["account"].queryset = Account.objects.filter(is_active=True, owner=self.user)
        self.fields["account"].label = "Account it goes to"


class RecurringExpenseForm(StyledModelForm):
    class Meta:
        model = RecurringExpense
        fields = ["name", "kind", "account", "amount", "is_active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["account"].queryset = Account.objects.filter(is_active=True, owner=self.user)
        self.fields["account"].label = "Account it comes from"


class LoanForm(StyledModelForm):
    class Meta:
        model = Loan
        fields = ["name", "principal", "payment_amount", "start_date", "is_active"]
        widgets = {"start_date": forms.DateInput(attrs={"type": "date"})}
