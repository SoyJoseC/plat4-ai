from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone

POSITIVE_AMOUNT = MinValueValidator(Decimal("0.01"), "Amount must be greater than zero.")


class TimestampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Account(TimestampedModel):
    class Type(models.TextChoices):
        CASH = "cash", "Cash"
        BANK = "bank", "Bank"
        SAVINGS = "savings", "Savings"
        CREDIT = "credit", "Credit"
        BUSINESS = "business", "Business"
        OTHER = "other", "Other"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="accounts")
    name = models.CharField(max_length=100)
    account_type = models.CharField(max_length=20, choices=Type.choices)
    opening_balance = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["owner", "name"], name="unique_account_name_per_owner")]

    def __str__(self):
        return self.name

    @property
    def current_balance(self):
        def total(queryset):
            return queryset.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        return (
            self.opening_balance
            + total(self.incomes.all())
            - total(self.expenses.all())
            + total(self.incoming_transfers.all())
            - total(self.outgoing_transfers.all())
        )


class Category(TimestampedModel):
    class Type(models.TextChoices):
        INCOME = "income", "Income"
        EXPENSE = "expense", "Expense"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="categories")
    name = models.CharField(max_length=100)
    category_type = models.CharField(max_length=10, choices=Type.choices)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["category_type", "name"]
        constraints = [models.UniqueConstraint(fields=["owner", "name", "category_type"], name="unique_category_per_owner")]

    def __str__(self):
        return f"{self.name} ({self.get_category_type_display()})"


class TransactionBase(TimestampedModel):
    amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[POSITIVE_AMOUNT])
    transaction_date = models.DateField(default=timezone.localdate)
    note = models.TextField(blank=True)

    class Meta:
        abstract = True
        ordering = ["-transaction_date", "-created_at"]


class Income(TransactionBase):
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="incomes")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="incomes")
    payer_name = models.CharField("Source / payer", max_length=150, blank=True)

    class Meta(TransactionBase.Meta):
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name="income_amount_positive")]

    def clean(self):
        super().clean()
        if self.category_id and self.category.category_type != Category.Type.INCOME:
            raise ValidationError({"category": "Choose an income category."})
        if self.account_id and self.category_id and self.account.owner_id != self.category.owner_id:
            raise ValidationError("Account and category must belong to the same person.")

    def __str__(self):
        return f"{self.transaction_date}: {self.payer_name or self.category.name} - XCD {self.amount}"


class Expense(TransactionBase):
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="expenses")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="expenses")
    payee_name = models.CharField("Payee", max_length=150, blank=True)

    class Meta(TransactionBase.Meta):
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name="expense_amount_positive")]

    def clean(self):
        super().clean()
        if self.category_id and self.category.category_type != Category.Type.EXPENSE:
            raise ValidationError({"category": "Choose an expense category."})
        if self.account_id and self.category_id and self.account.owner_id != self.category.owner_id:
            raise ValidationError("Account and category must belong to the same person.")

    def __str__(self):
        return f"{self.transaction_date}: {self.payee_name or self.category.name} - XCD {self.amount}"


class Transfer(TransactionBase):
    from_account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="outgoing_transfers")
    to_account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="incoming_transfers")

    class Meta(TransactionBase.Meta):
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="transfer_amount_positive"),
            models.CheckConstraint(condition=~models.Q(from_account=models.F("to_account")), name="transfer_accounts_differ"),
        ]

    def clean(self):
        super().clean()
        if self.from_account_id and self.from_account_id == self.to_account_id:
            raise ValidationError({"to_account": "Destination must differ from source account."})
        if self.from_account_id and self.to_account_id and self.from_account.owner_id != self.to_account.owner_id:
            raise ValidationError("Both accounts must belong to the same person.")

    def __str__(self):
        return f"{self.transaction_date}: {self.from_account} to {self.to_account} - XCD {self.amount}"


class Fund(TimestampedModel):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="funds")
    name = models.CharField(max_length=100)
    target_amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[POSITIVE_AMOUNT])
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["owner", "name"], name="unique_fund_name_per_owner")]

    def __str__(self):
        return self.name

    @property
    def saved(self):
        def total(direction):
            return self.movements.filter(direction=direction).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        return total(FundMovement.Direction.INCREASE) - total(FundMovement.Direction.DECREASE)

    @property
    def progress_percent(self):
        if self.target_amount <= 0:
            return 0
        return min(100, int(self.saved * 100 / self.target_amount))


class FundMovement(TimestampedModel):
    class Direction(models.TextChoices):
        INCREASE = "increase", "Increase"
        DECREASE = "decrease", "Decrease"

    fund = models.ForeignKey(Fund, on_delete=models.CASCADE, related_name="movements")
    amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[POSITIVE_AMOUNT])
    direction = models.CharField(max_length=10, choices=Direction.choices)
    movement_date = models.DateField(default=timezone.localdate)
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["-movement_date", "-created_at"]

    def clean(self):
        super().clean()
        if self.direction == self.Direction.DECREASE and self.fund_id and self.amount > self.fund.saved:
            raise ValidationError({"amount": "You cannot take out more than the fund currently holds."})


class RecurringIncome(TimestampedModel):
    class Kind(models.TextChoices):
        SALARY = "salary", "Salary"
        PASSIVE = "passive", "Passive income"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recurring_incomes")
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="recurring_incomes")
    name = models.CharField(max_length=100)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    amount = models.DecimalField("Amount each month", max_digits=14, decimal_places=2, validators=[POSITIVE_AMOUNT])
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["kind", "name"]
        constraints = [models.UniqueConstraint(fields=["owner", "name"], name="unique_recurring_income_per_owner")]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if self.account_id and self.owner_id and self.account.owner_id != self.owner_id:
            raise ValidationError({"account": "Choose one of your own accounts."})


class RecurringExpense(TimestampedModel):
    class Kind(models.TextChoices):
        RENT = "rent", "Rent"
        SUBSCRIPTION = "subscription", "Subscription"
        OTHER = "other", "Other"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recurring_expenses")
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="recurring_expenses")
    name = models.CharField(max_length=100)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    amount = models.DecimalField("Amount each month", max_digits=14, decimal_places=2, validators=[POSITIVE_AMOUNT])
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["kind", "name"]
        constraints = [models.UniqueConstraint(fields=["owner", "name"], name="unique_recurring_expense_per_owner")]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if self.account_id and self.owner_id and self.account.owner_id != self.owner_id:
            raise ValidationError({"account": "Choose one of your own accounts."})


class Loan(TimestampedModel):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="loans")
    name = models.CharField(max_length=100)
    principal = models.DecimalField(max_digits=14, decimal_places=2, validators=[POSITIVE_AMOUNT])
    payment_amount = models.DecimalField("Payment each month", max_digits=14, decimal_places=2, validators=[POSITIVE_AMOUNT])
    start_date = models.DateField(default=timezone.localdate)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["owner", "name"], name="unique_loan_name_per_owner")]

    def __str__(self):
        return self.name

    def months_due(self, today):
        if today < self.start_date:
            return 0
        return (today.year - self.start_date.year) * 12 + today.month - self.start_date.month + 1

    def remaining_balance(self, today=None):
        today = today or timezone.localdate()
        principal = Decimal(self.principal)
        paid = Decimal(self.payment_amount) * self.months_due(today)
        return max(principal - paid, Decimal("0.00"))

    def payment_due(self, today=None):
        today = today or timezone.localdate()
        if not self.is_active:
            return Decimal("0.00")
        due_count = self.months_due(today)
        if due_count == 0:
            return Decimal("0.00")
        payment = Decimal(self.payment_amount)
        before = Decimal(self.principal) - payment * (due_count - 1)
        if before <= 0:
            return Decimal("0.00")
        return min(payment, before)
