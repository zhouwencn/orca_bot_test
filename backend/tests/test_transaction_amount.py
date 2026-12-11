import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


TRANSACTIONS = "/api/transactions"
TRANSACTION = {
    "title": "零元支出",
    "kind": "expense",
    "category": "food",
    "amount": "0.00",
    "occurred_on": "2026-10-02",
    "note": "原备注",
}


class TransactionAmountTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(patch("app.db.DB_PATH", Path(directory) / "ledger.sqlite3"))
        self.client = self.enterContext(TestClient(app))

    def transactions(self):
        response = self.client.get(TRANSACTIONS, params={"month": "2026-10", "page_size": 100})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def assert_nonpositive_amount(self, response):
        self.assertEqual(response.status_code, 422, response.text)
        error, = response.json()["detail"]
        self.assertEqual(error["loc"], ["body", "amount"])
        self.assertEqual(error["msg"], "金额必须大于 0")
        self.assertEqual(error["type"], "greater_than")

    def test_create_rejects_nonpositive_amounts(self):
        before = self.transactions()
        for amount in ("-0.01", "0.00"):
            with self.subTest(amount=amount):
                response = self.client.post(TRANSACTIONS, json={**TRANSACTION, "amount": amount})
                self.assert_nonpositive_amount(response)
                self.assertEqual(self.transactions(), before)

    def test_update_rejects_nonpositive_amounts_without_overwriting(self):
        created = self.client.post(TRANSACTIONS, json={**TRANSACTION, "amount": "12.34"})
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(created.json()["amount_cents"], 1234)
        url = f"{TRANSACTIONS}/{created.json()['id']}"
        before = self.transactions()
        for amount in ("-0.01", "0.00"):
            with self.subTest(amount=amount):
                response = self.client.put(url, json={
                    **TRANSACTION, "amount": amount, "title": "修改后的名称", "note": "修改后的备注",
                })
                self.assert_nonpositive_amount(response)
                self.assertEqual(self.transactions(), before)

    def test_create_and_update_accept_one_cent(self):
        created = self.client.post(TRANSACTIONS, json={**TRANSACTION, "amount": "0.01"})
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(created.json()["amount_cents"], 1)

        url = f"{TRANSACTIONS}/{created.json()['id']}"
        updated = self.client.put(url, json={**TRANSACTION, "amount": 0.01, "title": "一分钱"})
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["amount_cents"], 1)
        self.assertEqual(updated.json()["title"], "一分钱")

    def test_create_rejects_positive_amount_smaller_than_one_cent(self):
        before = self.transactions()
        response = self.client.post(TRANSACTIONS, json={**TRANSACTION, "amount": "0.001"})
        self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(response.json()["detail"][0]["type"], "decimal_max_places")
        self.assertEqual(self.transactions(), before)
