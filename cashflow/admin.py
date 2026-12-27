from django.contrib import admin

from .models import Account, Category, Expense, Fund, Income, Loan, RecurringExpense, RecurringIncome, Transfer


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "account_type", "opening_balance", "is_active")
    list_filter = ("account_type", "is_active")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "category_type", "is_active")
    list_filter = ("category_type", "is_active")


@admin.register(Income)
class IncomeAdmin(admin.ModelAdmin):
    list_display = ("transaction_date", "account", "category", "amount", "payer_name")
    date_hierarchy = "transaction_date"


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("transaction_date", "account", "category", "amount", "payee_name")
    date_hierarchy = "transaction_date"


@admin.register(Transfer)
class TransferAdmin(admin.ModelAdmin):
    list_display = ("transaction_date", "from_account", "to_account", "amount")
    date_hierarchy = "transaction_date"


@admin.register(Fund)
class FundAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "target_amount", "is_active")


@admin.register(RecurringIncome)
class RecurringIncomeAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "kind", "account", "amount", "is_active")


@admin.register(RecurringExpense)
class RecurringExpenseAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "kind", "account", "amount", "is_active")


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "principal", "payment_amount", "start_date", "is_active")
