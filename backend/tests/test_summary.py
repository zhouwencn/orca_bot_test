from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import db
from app.main import app


class MonthlySummaryTests(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(db, "DB_PATH", Path(directory) / "ledger.sqlite3"))
        self.enterContext(patch.object(db, "demo_transactions", return_value=[]))
        self.client = self.enterContext(TestClient(app))

    def add_transaction(self, occurred_on, category, amount, *, kind="expense"):
        response = self.client.post("/api/transactions", json={
            "title": category,
            "kind": kind,
            "category": category,
            "amount": amount,
            "occurred_on": occurred_on,
        })
        self.assertEqual(response.status_code, 201, response.text)

    def summary(self, month):
        response = self.client.get("/api/summary", params={"month": month})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_summary_includes_expenses_on_first_day(self):
        self.add_transaction("2027-01-01", "food", "30.00")
        self.add_transaction("2027-01-02", "transport", "20.00")

        self.assertEqual(self.summary("2027-01"), {
            "income_cents": 0,
            "expense_cents": 5000,
            "balance_cents": -5000,
            "expense_by_category": [
                {"category": "food", "amount_cents": 3000},
                {"category": "transport", "amount_cents": 2000},
            ],
        })

    def test_short_month_includes_last_day_and_excludes_income_from_expense_categories(self):
        self.add_transaction("2027-02-28", "food", "12.50")
        self.add_transaction("2027-02-28", "salary", "40.00", kind="income")

        self.assertEqual(self.summary("2027-02"), {
            "income_cents": 4000,
            "expense_cents": 1250,
            "balance_cents": 2750,
            "expense_by_category": [{"category": "food", "amount_cents": 1250}],
        })

    def test_summary_and_list_keep_adjacent_months_separate_across_new_year(self):
        self.add_transaction("2026-12-31", "shopping", "7.00")
        self.add_transaction("2027-01-01", "food", "30.00")
        self.add_transaction("2027-01-31", "transport", "20.00")
        self.add_transaction("2027-02-01", "health", "9.00")

        cases = (
            ("2026-12", ["2026-12-31"], [{"category": "shopping", "amount_cents": 700}]),
            ("2027-01", ["2027-01-31", "2027-01-01"], [
                {"category": "food", "amount_cents": 3000},
                {"category": "transport", "amount_cents": 2000},
            ]),
            ("2027-02", ["2027-02-01"], [{"category": "health", "amount_cents": 900}]),
        )
        for month, expected_dates, expected_categories in cases:
            with self.subTest(month=month):
                response = self.client.get(
                    "/api/transactions", params={"month": month, "kind": "expense"}
                )
                self.assertEqual(response.status_code, 200, response.text)
                listing = response.json()
                self.assertEqual(listing["total"], len(expected_dates))
                self.assertEqual(
                    [item["occurred_on"] for item in listing["items"]], expected_dates
                )

                summary = self.summary(month)
                self.assertEqual(
                    summary["expense_cents"], sum(item["amount_cents"] for item in listing["items"])
                )
                self.assertEqual(summary["expense_by_category"], expected_categories)
