from decimal import Decimal

from django.contrib import messages
from django.db.models import Sum
from django.shortcuts import render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .forms import AccountForm, CategoryForm, ExpenseForm, IncomeForm, TransferForm
from .models import Account, Category, Expense, Income, Transfer


def dashboard(request):
    today = timezone.localdate()
    active_accounts = list(Account.objects.filter(is_active=True))
    total_balance = sum((account.current_balance for account in active_accounts), Decimal("0.00"))
    month_filter = {"transaction_date__year": today.year, "transaction_date__month": today.month}
    month_income = Income.objects.filter(**month_filter).aggregate(value=Sum("amount"))["value"] or Decimal("0.00")
    month_expenses = Expense.objects.filter(**month_filter).aggregate(value=Sum("amount"))["value"] or Decimal("0.00")
    context = {
        "accounts": active_accounts,
        "total_balance": total_balance,
        "month_income": month_income,
        "month_expenses": month_expenses,
        "net_cashflow": month_income - month_expenses,
        # MVP only. Future versions can also subtract upcoming bills, savings
        # commitments, and sinking funds.
        "safe_to_spend": total_balance - month_expenses,
        "recent_incomes": Income.objects.select_related("account", "category")[:5],
        "recent_expenses": Expense.objects.select_related("account", "category")[:5],
        "recent_transfers": Transfer.objects.select_related("from_account", "to_account")[:5],
    }
    return render(request, "cashflow/dashboard.html", context)


class SuccessMessageMixin:
    success_message = "Saved successfully."

    def form_valid(self, form):
        messages.success(self.request, self.success_message)
        return super().form_valid(form)


class AccountListView(ListView):
    model = Account
    template_name = "cashflow/account_list.html"


class AccountCreateView(SuccessMessageMixin, CreateView):
    model = Account
    form_class = AccountForm
    template_name = "cashflow/form.html"
    success_url = reverse_lazy("cashflow:account-list")
    extra_context = {"title": "Add account"}


class AccountUpdateView(AccountCreateView, UpdateView):
    extra_context = {"title": "Edit account"}


class CategoryListView(ListView):
    model = Category
    template_name = "cashflow/category_list.html"


class CategoryCreateView(SuccessMessageMixin, CreateView):
    model = Category
    form_class = CategoryForm
    template_name = "cashflow/form.html"
    success_url = reverse_lazy("cashflow:category-list")
    extra_context = {"title": "Add category"}


class CategoryUpdateView(CategoryCreateView, UpdateView):
    extra_context = {"title": "Edit category"}


class TransactionListView(ListView):
    paginate_by = 25
    template_name = "cashflow/transaction_list.html"

    def get_queryset(self):
        queryset = super().get_queryset()
        fields = ["account", "category"] if self.model is not Transfer else ["from_account", "to_account"]
        return queryset.select_related(*fields)


class TransactionCreateView(SuccessMessageMixin, CreateView):
    template_name = "cashflow/form.html"


class TransactionUpdateView(SuccessMessageMixin, UpdateView):
    template_name = "cashflow/form.html"


class TransactionDeleteView(DeleteView):
    template_name = "cashflow/confirm_delete.html"

    def form_valid(self, form):
        messages.success(self.request, "Transaction deleted.")
        return super().form_valid(form)


class IncomeListView(TransactionListView):
    model = Income
    extra_context = {"title": "Money In", "kind": "income", "create_url_name": "cashflow:income-create"}


class IncomeCreateView(TransactionCreateView):
    model = Income
    form_class = IncomeForm
    success_url = reverse_lazy("cashflow:income-list")
    extra_context = {"title": "Add money in"}


class IncomeUpdateView(TransactionUpdateView):
    model = Income
    form_class = IncomeForm
    success_url = reverse_lazy("cashflow:income-list")
    extra_context = {"title": "Edit money in"}


class IncomeDeleteView(TransactionDeleteView):
    model = Income
    success_url = reverse_lazy("cashflow:income-list")


class ExpenseListView(TransactionListView):
    model = Expense
    extra_context = {"title": "Money Out", "kind": "expense", "create_url_name": "cashflow:expense-create"}


class ExpenseCreateView(TransactionCreateView):
    model = Expense
    form_class = ExpenseForm
    success_url = reverse_lazy("cashflow:expense-list")
    extra_context = {"title": "Add expense"}


class ExpenseUpdateView(TransactionUpdateView):
    model = Expense
    form_class = ExpenseForm
    success_url = reverse_lazy("cashflow:expense-list")
    extra_context = {"title": "Edit expense"}


class ExpenseDeleteView(TransactionDeleteView):
    model = Expense
    success_url = reverse_lazy("cashflow:expense-list")


class TransferListView(TransactionListView):
    model = Transfer
    extra_context = {"title": "Transfers", "kind": "transfer", "create_url_name": "cashflow:transfer-create"}


class TransferCreateView(TransactionCreateView):
    model = Transfer
    form_class = TransferForm
    success_url = reverse_lazy("cashflow:transfer-list")
    extra_context = {"title": "Add transfer"}


class TransferUpdateView(TransactionUpdateView):
    model = Transfer
    form_class = TransferForm
    success_url = reverse_lazy("cashflow:transfer-list")
    extra_context = {"title": "Edit transfer"}


class TransferDeleteView(TransactionDeleteView):
    model = Transfer
    success_url = reverse_lazy("cashflow:transfer-list")
