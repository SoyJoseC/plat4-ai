from django.urls import path

from . import backup_views, plan_views, views

app_name = "cashflow"
urlpatterns = [
    path("backups/", backup_views.backups, name="backups"),
    path("backups/export/", backup_views.export, name="export-finance"),
    path("", views.dashboard, name="dashboard"),
    path("accounts/", views.AccountListView.as_view(), name="account-list"),
    path("accounts/add/", views.AccountCreateView.as_view(), name="account-create"),
    path("accounts/<int:pk>/edit/", views.AccountUpdateView.as_view(), name="account-edit"),
    path("categories/", views.CategoryListView.as_view(), name="category-list"),
    path("categories/add/", views.CategoryCreateView.as_view(), name="category-create"),
    path("categories/<int:pk>/edit/", views.CategoryUpdateView.as_view(), name="category-edit"),
    path("income/", views.IncomeListView.as_view(), name="income-list"),
    path("income/add/", views.IncomeCreateView.as_view(), name="income-create"),
    path("income/<int:pk>/edit/", views.IncomeUpdateView.as_view(), name="income-edit"),
    path("income/<int:pk>/delete/", views.IncomeDeleteView.as_view(), name="income-delete"),
    path("expenses/", views.ExpenseListView.as_view(), name="expense-list"),
    path("expenses/add/", views.ExpenseCreateView.as_view(), name="expense-create"),
    path("expenses/<int:pk>/edit/", views.ExpenseUpdateView.as_view(), name="expense-edit"),
    path("expenses/<int:pk>/delete/", views.ExpenseDeleteView.as_view(), name="expense-delete"),
    path("transfers/", views.TransferListView.as_view(), name="transfer-list"),
    path("transfers/add/", views.TransferCreateView.as_view(), name="transfer-create"),
    path("transfers/<int:pk>/edit/", views.TransferUpdateView.as_view(), name="transfer-edit"),
    path("transfers/<int:pk>/delete/", views.TransferDeleteView.as_view(), name="transfer-delete"),
    path("funds/", plan_views.FundListView.as_view(), name="fund-list"),
    path("funds/add/", plan_views.FundCreateView.as_view(), name="fund-create"),
    path("funds/<int:pk>/edit/", plan_views.FundUpdateView.as_view(), name="fund-edit"),
    path("funds/<int:pk>/move/", plan_views.FundMoveView.as_view(), name="fund-move"),
    path("income-sources/", plan_views.RecurringIncomeListView.as_view(), name="recurring-income-list"),
    path("income-sources/add/", plan_views.RecurringIncomeCreateView.as_view(), name="recurring-income-create"),
    path("income-sources/<int:pk>/edit/", plan_views.RecurringIncomeUpdateView.as_view(), name="recurring-income-edit"),
    path("income-sources/<int:pk>/delete/", plan_views.RecurringIncomeDeleteView.as_view(), name="recurring-income-delete"),
    path("loans/", plan_views.LoanListView.as_view(), name="loan-list"),
    path("loans/add/", plan_views.LoanCreateView.as_view(), name="loan-create"),
    path("loans/<int:pk>/edit/", plan_views.LoanUpdateView.as_view(), name="loan-edit"),
]
