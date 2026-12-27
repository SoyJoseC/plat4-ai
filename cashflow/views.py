from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Sum
from django.shortcuts import render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .forms import AccountForm, CategoryForm, ExpenseForm, IncomeForm, TransferForm
from .models import Account, Category, Expense, Fund, Income, Loan, RecurringExpense, RecurringIncome, Transfer


@login_required
def dashboard(request):
    today = timezone.localdate()
    owner = request.user
    active_accounts = list(Account.objects.filter(is_active=True, owner=owner))
    total_balance = sum((account.current_balance for account in active_accounts), Decimal("0.00"))
    month_filter = {"transaction_date__year": today.year, "transaction_date__month": today.month, "account__owner": owner}
    recorded_income = Income.objects.filter(**month_filter).aggregate(value=Sum("amount"))["value"] or Decimal("0.00")
    recorded_expenses = Expense.objects.filter(**month_filter).aggregate(value=Sum("amount"))["value"] or Decimal("0.00")
    funds = list(Fund.objects.filter(owner=owner, is_active=True))
    recurring = list(RecurringIncome.objects.filter(owner=owner, is_active=True).select_related("account"))
    recurring_bills = list(RecurringExpense.objects.filter(owner=owner, is_active=True).select_related("account"))
    loans = [loan for loan in Loan.objects.filter(owner=owner, is_active=True) if loan.payment_due(today) > 0 or loan.remaining_balance(today) > 0]
    recurring_income = sum((item.amount for item in recurring), Decimal("0.00"))
    recurring_expense = sum((item.amount for item in recurring_bills), Decimal("0.00"))
    loan_due = sum((loan.payment_due(today) for loan in loans), Decimal("0.00"))
    funds_saved = sum((fund.saved for fund in funds), Decimal("0.00"))
    month_income = recorded_income + recurring_income
    planned_expenses = loan_due + recurring_expense
    month_expenses = recorded_expenses + planned_expenses
    context = {
        "accounts": active_accounts,
        "funds": funds,
        "recurring_incomes": recurring,
        "recurring_expenses": recurring_bills,
        "loans": loans,
        "today": today,
        "total_balance": total_balance,
        "month_income": month_income,
        "month_expenses": month_expenses,
        "recurring_income": recurring_income,
        "recurring_expense": recurring_expense,
        "loan_due": loan_due,
        "funds_saved": funds_saved,
        "planned_expenses": planned_expenses,
        "net_cashflow": month_income - month_expenses,
        "safe_to_spend": month_income - planned_expenses,
        "recent_incomes": Income.objects.filter(account__owner=owner).select_related("account", "category")[:5],
        "recent_expenses": Expense.objects.filter(account__owner=owner).select_related("account", "category")[:5],
        "recent_transfers": Transfer.objects.filter(from_account__owner=owner).select_related("from_account", "to_account")[:5],
    }
    return render(request, "cashflow/dashboard.html", context)


class OwnerQuerysetMixin:
    owner_lookup = "owner"

    def get_queryset(self):
        return super().get_queryset().filter(**{self.owner_lookup: self.request.user})


class UserFormMixin:
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class OwnedCreateMixin:
    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class SuccessMessageMixin:
    success_message = "Saved successfully."

    def form_valid(self, form):
        messages.success(self.request, self.success_message)
        return super().form_valid(form)


class AccountListView(LoginRequiredMixin, OwnerQuerysetMixin, ListView):
    model = Account
    template_name = "cashflow/account_list.html"


class AccountCreateView(LoginRequiredMixin, OwnerQuerysetMixin, OwnedCreateMixin, UserFormMixin, SuccessMessageMixin, CreateView):
    model = Account
    form_class = AccountForm
    template_name = "cashflow/form.html"
    success_url = reverse_lazy("cashflow:account-list")
    extra_context = {"title": "Add account"}


class AccountUpdateView(AccountCreateView, UpdateView):
    extra_context = {"title": "Edit account"}


class CategoryListView(LoginRequiredMixin, OwnerQuerysetMixin, ListView):
    model = Category
    template_name = "cashflow/category_list.html"


class CategoryCreateView(LoginRequiredMixin, OwnerQuerysetMixin, OwnedCreateMixin, UserFormMixin, SuccessMessageMixin, CreateView):
    model = Category
    form_class = CategoryForm
    template_name = "cashflow/form.html"
    success_url = reverse_lazy("cashflow:category-list")
    extra_context = {"title": "Add category"}


class CategoryUpdateView(CategoryCreateView, UpdateView):
    extra_context = {"title": "Edit category"}


class TransactionListView(LoginRequiredMixin, OwnerQuerysetMixin, ListView):
    paginate_by = 25
    template_name = "cashflow/transaction_list.html"

    def get_queryset(self):
        queryset = super().get_queryset()
        fields = ["account", "category"] if self.model is not Transfer else ["from_account", "to_account"]
        return queryset.select_related(*fields)


class TransactionCreateView(LoginRequiredMixin, UserFormMixin, SuccessMessageMixin, CreateView):
    template_name = "cashflow/form.html"


class TransactionUpdateView(LoginRequiredMixin, UserFormMixin, SuccessMessageMixin, UpdateView):
    template_name = "cashflow/form.html"


class TransactionDeleteView(LoginRequiredMixin, OwnerQuerysetMixin, DeleteView):
    template_name = "cashflow/confirm_delete.html"

    def form_valid(self, form):
        messages.success(self.request, "Transaction deleted.")
        return super().form_valid(form)


class IncomeListView(TransactionListView):
    owner_lookup = "account__owner"
    model = Income
    extra_context = {"title": "Money In", "kind": "income", "create_url_name": "cashflow:income-create"}


class IncomeCreateView(OwnerQuerysetMixin, TransactionCreateView):
    owner_lookup = "account__owner"
    model = Income
    form_class = IncomeForm
    success_url = reverse_lazy("cashflow:income-list")
    extra_context = {"title": "Add money in"}


class IncomeUpdateView(OwnerQuerysetMixin, TransactionUpdateView):
    owner_lookup = "account__owner"
    model = Income
    form_class = IncomeForm
    success_url = reverse_lazy("cashflow:income-list")
    extra_context = {"title": "Edit money in"}


class IncomeDeleteView(TransactionDeleteView):
    owner_lookup = "account__owner"
    model = Income
    success_url = reverse_lazy("cashflow:income-list")


class ExpenseListView(TransactionListView):
    owner_lookup = "account__owner"
    model = Expense
    extra_context = {"title": "Money Out", "kind": "expense", "create_url_name": "cashflow:expense-create"}


class ExpenseCreateView(OwnerQuerysetMixin, TransactionCreateView):
    owner_lookup = "account__owner"
    model = Expense
    form_class = ExpenseForm
    success_url = reverse_lazy("cashflow:expense-list")
    extra_context = {"title": "Add expense"}


class ExpenseUpdateView(OwnerQuerysetMixin, TransactionUpdateView):
    owner_lookup = "account__owner"
    model = Expense
    form_class = ExpenseForm
    success_url = reverse_lazy("cashflow:expense-list")
    extra_context = {"title": "Edit expense"}


class ExpenseDeleteView(TransactionDeleteView):
    owner_lookup = "account__owner"
    model = Expense
    success_url = reverse_lazy("cashflow:expense-list")


class TransferListView(TransactionListView):
    owner_lookup = "from_account__owner"
    model = Transfer
    extra_context = {"title": "Transfers", "kind": "transfer", "create_url_name": "cashflow:transfer-create"}


class TransferCreateView(OwnerQuerysetMixin, TransactionCreateView):
    owner_lookup = "from_account__owner"
    model = Transfer
    form_class = TransferForm
    success_url = reverse_lazy("cashflow:transfer-list")
    extra_context = {"title": "Add transfer"}


class TransferUpdateView(OwnerQuerysetMixin, TransactionUpdateView):
    owner_lookup = "from_account__owner"
    model = Transfer
    form_class = TransferForm
    success_url = reverse_lazy("cashflow:transfer-list")
    extra_context = {"title": "Edit transfer"}


class TransferDeleteView(TransactionDeleteView):
    owner_lookup = "from_account__owner"
    model = Transfer
    success_url = reverse_lazy("cashflow:transfer-list")
