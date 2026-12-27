from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from .models import Account, Fund, FundMovement, Loan, RecurringExpense, RecurringIncome


class PlanTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ada", password="a-long-secret")
        self.other = User.objects.create_user("grace", password="another-secret")
        self.client.force_login(self.user)

    def test_fund_increase_and_decrease_update_status(self):
        response = self.client.post("/funds/add/", {"name": "Emergency", "target_amount": "1000.00", "is_active": "on"})
        self.assertRedirects(response, "/funds/")
        fund = Fund.objects.get(name="Emergency")
        self.client.post(f"/funds/{fund.pk}/move/", {"amount": "250.00", "direction": "increase"})
        fund.refresh_from_db()
        self.assertEqual(fund.saved, Decimal("250.00"))
        self.assertEqual(fund.progress_percent, 25)
        self.client.post(f"/funds/{fund.pk}/move/", {"amount": "50.00", "direction": "decrease"})
        fund.refresh_from_db()
        self.assertEqual(fund.saved, Decimal("200.00"))
        response = self.client.post(f"/funds/{fund.pk}/move/", {"amount": "999.00", "direction": "decrease"})
        self.assertRedirects(response, "/funds/")
        fund.refresh_from_db()
        self.assertEqual(fund.saved, Decimal("200.00"))
        self.assertEqual(FundMovement.objects.filter(fund=fund).count(), 2)

    def test_other_person_cannot_change_a_fund(self):
        fund = Fund.objects.create(owner=self.user, name="Emergency", target_amount="100.00")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f"/funds/{fund.pk}/edit/").status_code, 404)
        self.client.post(f"/funds/{fund.pk}/move/", {"amount": "10.00", "direction": "increase"})
        fund.refresh_from_db()
        self.assertEqual(fund.saved, Decimal("0.00"))

    def test_salary_and_passive_income_add_to_the_month(self):
        account = Account.objects.create(owner=self.user, name="Bank", account_type=Account.Type.BANK)
        RecurringIncome.objects.create(owner=self.user, account=account, name="Job", kind=RecurringIncome.Kind.SALARY, amount="3000.00")
        RecurringIncome.objects.create(owner=self.user, account=account, name="Rent received", kind=RecurringIncome.Kind.PASSIVE, amount="500.00")
        response = self.client.get("/")
        self.assertEqual(response.context["recurring_income"], Decimal("3500.00"))
        self.assertEqual(response.context["month_income"], Decimal("3500.00"))
        self.assertEqual(response.context["safe_to_spend"], Decimal("3500.00"))

    def test_salary_can_be_deleted(self):
        account = Account.objects.create(owner=self.user, name="Bank", account_type=Account.Type.BANK)
        salary = RecurringIncome.objects.create(owner=self.user, account=account, name="Job", kind=RecurringIncome.Kind.SALARY, amount="3000.00")
        response = self.client.post(f"/income-sources/{salary.pk}/delete/")
        self.assertRedirects(response, "/income-sources/")
        self.assertFalse(RecurringIncome.objects.filter(pk=salary.pk).exists())

    def test_loan_payment_shrinks_the_balance_and_safe_to_spend(self):
        loan = Loan.objects.create(
            owner=self.user, name="Car", principal="1000.00", payment_amount="400.00", start_date=date(2026, 1, 15))
        self.assertEqual(loan.payment_due(date(2026, 1, 20)), Decimal("400.00"))
        self.assertEqual(loan.remaining_balance(date(2026, 1, 20)), Decimal("600.00"))
        self.assertEqual(loan.payment_due(date(2026, 3, 1)), Decimal("200.00"))
        self.assertEqual(loan.remaining_balance(date(2026, 3, 1)), Decimal("0.00"))
        self.assertEqual(loan.payment_due(date(2026, 4, 1)), Decimal("0.00"))
        current = Loan.objects.create(
            owner=self.user, name="Phone", principal="1000.00", payment_amount="400.00",
            start_date=timezone.localdate().replace(day=1))
        response = self.client.get("/")
        self.assertEqual(response.context["loan_due"], current.payment_due())
        self.assertEqual(response.context["safe_to_spend"], Decimal("-400.00"))

    def test_rent_and_subscriptions_count_as_planned_expenses(self):
        account = Account.objects.create(owner=self.user, name="Bank", account_type=Account.Type.BANK)
        RecurringIncome.objects.create(owner=self.user, account=account, name="Job", kind=RecurringIncome.Kind.SALARY, amount="3000.00")
        RecurringExpense.objects.create(owner=self.user, account=account, name="Apartment", kind=RecurringExpense.Kind.RENT, amount="1200.00")
        RecurringExpense.objects.create(owner=self.user, account=account, name="Netflix", kind=RecurringExpense.Kind.SUBSCRIPTION, amount="50.00")
        response = self.client.get("/")
        self.assertEqual(response.context["recurring_expense"], Decimal("1250.00"))
        self.assertEqual(response.context["planned_expenses"], Decimal("1250.00"))
        self.assertEqual(response.context["safe_to_spend"], Decimal("1750.00"))

    def test_recurring_expense_can_be_deleted(self):
        account = Account.objects.create(owner=self.user, name="Bank", account_type=Account.Type.BANK)
        rent = RecurringExpense.objects.create(owner=self.user, account=account, name="Apartment", kind=RecurringExpense.Kind.RENT, amount="1200.00")
        response = self.client.post(f"/recurring-expenses/{rent.pk}/delete/")
        self.assertRedirects(response, "/recurring-expenses/")
        self.assertFalse(RecurringExpense.objects.filter(pk=rent.pk).exists())

