from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .forms import FundForm, LoanForm, RecurringExpenseForm, RecurringIncomeForm
from .models import Fund, FundMovement, Loan, RecurringExpense, RecurringIncome
from .views import OwnedCreateMixin, OwnerQuerysetMixin, SuccessMessageMixin, UserFormMixin


class FundListView(LoginRequiredMixin, OwnerQuerysetMixin, ListView):
    model = Fund
    template_name = "cashflow/fund_list.html"


class FundCreateView(LoginRequiredMixin, OwnedCreateMixin, UserFormMixin, SuccessMessageMixin, CreateView):
    model = Fund
    form_class = FundForm
    template_name = "cashflow/form.html"
    success_url = reverse_lazy("cashflow:fund-list")
    extra_context = {"title": "Add fund"}


class FundUpdateView(LoginRequiredMixin, OwnerQuerysetMixin, UserFormMixin, SuccessMessageMixin, UpdateView):
    model = Fund
    form_class = FundForm
    template_name = "cashflow/form.html"
    success_url = reverse_lazy("cashflow:fund-list")
    extra_context = {"title": "Edit fund"}


class FundMoveView(LoginRequiredMixin, View):
    def post(self, request, pk):
        fund = get_object_or_404(Fund, pk=pk, owner=request.user)
        try:
            amount = Decimal(request.POST.get("amount", ""))
        except InvalidOperation:
            messages.error(request, "Enter an amount greater than zero.")
            return redirect("cashflow:fund-list")
        direction = request.POST.get("direction")
        movement = FundMovement(fund=fund, amount=amount, direction=direction, movement_date=timezone.localdate())
        if direction not in FundMovement.Direction.values or amount <= 0:
            messages.error(request, "Enter an amount greater than zero.")
            return redirect("cashflow:fund-list")
        if direction == FundMovement.Direction.DECREASE and amount > fund.saved:
            messages.error(request, "You cannot take out more than the fund currently holds.")
            return redirect("cashflow:fund-list")
        movement.save()
        messages.success(request, "Fund updated.")
        return redirect("cashflow:fund-list")


class RecurringIncomeListView(LoginRequiredMixin, OwnerQuerysetMixin, ListView):
    model = RecurringIncome
    template_name = "cashflow/recurring_income_list.html"

    def get_queryset(self):
        return super().get_queryset().select_related("account")


class RecurringIncomeCreateView(LoginRequiredMixin, OwnedCreateMixin, UserFormMixin, SuccessMessageMixin, CreateView):
    model = RecurringIncome
    form_class = RecurringIncomeForm
    template_name = "cashflow/form.html"
    success_url = reverse_lazy("cashflow:recurring-income-list")
    extra_context = {"title": "Add salary or passive income"}


class RecurringIncomeUpdateView(LoginRequiredMixin, OwnerQuerysetMixin, UserFormMixin, SuccessMessageMixin, UpdateView):
    model = RecurringIncome
    form_class = RecurringIncomeForm
    template_name = "cashflow/form.html"
    success_url = reverse_lazy("cashflow:recurring-income-list")
    extra_context = {"title": "Edit salary or passive income"}


class RecurringIncomeDeleteView(LoginRequiredMixin, OwnerQuerysetMixin, DeleteView):
    model = RecurringIncome
    template_name = "cashflow/confirm_delete.html"
    success_url = reverse_lazy("cashflow:recurring-income-list")

    def form_valid(self, form):
        messages.success(self.request, "Salary or passive income deleted.")
        return super().form_valid(form)


class RecurringExpenseListView(LoginRequiredMixin, OwnerQuerysetMixin, ListView):
    model = RecurringExpense
    template_name = "cashflow/recurring_expense_list.html"

    def get_queryset(self):
        return super().get_queryset().select_related("account")


class RecurringExpenseCreateView(LoginRequiredMixin, OwnedCreateMixin, UserFormMixin, SuccessMessageMixin, CreateView):
    model = RecurringExpense
    form_class = RecurringExpenseForm
    template_name = "cashflow/form.html"
    success_url = reverse_lazy("cashflow:recurring-expense-list")
    extra_context = {"title": "Add rent, subscription, or other recurring expense"}


class RecurringExpenseUpdateView(LoginRequiredMixin, OwnerQuerysetMixin, UserFormMixin, SuccessMessageMixin, UpdateView):
    model = RecurringExpense
    form_class = RecurringExpenseForm
    template_name = "cashflow/form.html"
    success_url = reverse_lazy("cashflow:recurring-expense-list")
    extra_context = {"title": "Edit recurring expense"}


class RecurringExpenseDeleteView(LoginRequiredMixin, OwnerQuerysetMixin, DeleteView):
    model = RecurringExpense
    template_name = "cashflow/confirm_delete.html"
    success_url = reverse_lazy("cashflow:recurring-expense-list")

    def form_valid(self, form):
        messages.success(self.request, "Recurring expense deleted.")
        return super().form_valid(form)


class LoanListView(LoginRequiredMixin, OwnerQuerysetMixin, ListView):
    model = Loan
    template_name = "cashflow/loan_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["today"] = timezone.localdate()
        return context


class LoanCreateView(LoginRequiredMixin, OwnedCreateMixin, UserFormMixin, SuccessMessageMixin, CreateView):
    model = Loan
    form_class = LoanForm
    template_name = "cashflow/form.html"
    success_url = reverse_lazy("cashflow:loan-list")
    extra_context = {"title": "Add loan"}


class LoanUpdateView(LoginRequiredMixin, OwnerQuerysetMixin, UserFormMixin, SuccessMessageMixin, UpdateView):
    model = Loan
    form_class = LoanForm
    template_name = "cashflow/form.html"
    success_url = reverse_lazy("cashflow:loan-list")
    extra_context = {"title": "Edit loan"}
