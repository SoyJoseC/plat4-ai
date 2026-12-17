from django.contrib import admin

from .models import Account, Category, Expense, Income, Transfer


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
