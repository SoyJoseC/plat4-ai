from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase

from .models import Account, Category, Expense, Income, Transfer


class CashflowRulesTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ada", password="a-long-secret")
        self.other = User.objects.create_user("grace", password="another-secret")
        self.bank = Account.objects.create(owner=self.user, name="Bank", account_type=Account.Type.BANK, opening_balance=Decimal("1000.00"))
        self.cash = Account.objects.create(owner=self.user, name="Cash", account_type=Account.Type.CASH, opening_balance=Decimal("100.00"))
        self.income_category = Category.objects.create(owner=self.user, name="Salary", category_type=Category.Type.INCOME)
        self.expense_category = Category.objects.create(owner=self.user, name="Groceries", category_type=Category.Type.EXPENSE)

    def test_income_increases_account_balance(self):
        Income.objects.create(account=self.bank, category=self.income_category, amount=Decimal("500.00"))
        self.assertEqual(self.bank.current_balance, Decimal("1500.00"))

    def test_expense_decreases_account_balance(self):
        Expense.objects.create(account=self.bank, category=self.expense_category, amount=Decimal("125.50"))
        self.assertEqual(self.bank.current_balance, Decimal("874.50"))

    def test_transfer_updates_both_balances_without_changing_total(self):
        total_before = self.bank.current_balance + self.cash.current_balance
        Transfer.objects.create(from_account=self.bank, to_account=self.cash, amount=Decimal("200.00"))
        self.assertEqual(self.bank.current_balance, Decimal("800.00"))
        self.assertEqual(self.cash.current_balance, Decimal("300.00"))
        self.assertEqual(self.bank.current_balance + self.cash.current_balance, total_before)

    def test_transfer_accounts_must_differ(self):
        with self.assertRaises(ValidationError):
            Transfer(from_account=self.bank, to_account=self.bank, amount=Decimal("10.00")).full_clean()

    def test_zero_and_negative_amounts_are_invalid(self):
        for amount in (Decimal("0.00"), Decimal("-1.00")):
            with self.subTest(amount=amount), self.assertRaises(ValidationError):
                Income(account=self.bank, category=self.income_category, amount=amount).full_clean()

    def test_categories_must_match_transaction_type(self):
        with self.assertRaises(ValidationError):
            Income(account=self.bank, category=self.expense_category, amount=Decimal("1.00")).full_clean()
        with self.assertRaises(ValidationError):
            Expense(account=self.bank, category=self.income_category, amount=Decimal("1.00")).full_clean()

    def test_main_pages_render(self):
        self.client.force_login(self.user)
        home = self.client.get("/")
        self.assertContains(home, "Copyright by SoyJoseC")
        self.assertContains(home, f"v{settings.APP_VERSION}")
        for url in ("/", "/accounts/", "/accounts/add/", "/categories/", "/categories/add/", "/income/", "/income/add/", "/expenses/", "/expenses/add/", "/transfers/", "/transfers/add/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_anonymous_visitors_are_sent_to_login(self):
        response = self.client.get("/")
        self.assertRedirects(response, "/login/?next=/")

    def test_signup_creates_a_private_set_of_books(self):
        response = self.client.post("/signup/", {
            "username": "newperson",
            "password1": "a-very-private-pass",
            "password2": "a-very-private-pass",
        })
        self.assertRedirects(response, "/")
        self.assertEqual(self.client.get("/accounts/").status_code, 200)
        self.assertNotContains(self.client.get("/accounts/"), "Bank")
        self.assertEqual(self.client.get(f"/accounts/{self.bank.pk}/edit/").status_code, 404)

    def test_another_person_cannot_open_these_accounts(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f"/accounts/{self.bank.pk}/edit/").status_code, 404)
