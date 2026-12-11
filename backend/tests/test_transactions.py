from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import db
from app.main import app


class TransactionUpdateTests(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(db, "DB_PATH", Path(directory) / "ledger.sqlite3"))
        self.client = self.enterContext(TestClient(app))
        self.payload = {
            "title": "餐饮复现",
            "kind": "expense",
            "category": "food",
            "amount": "30.00",
            "occurred_on": "2026-10-02",
            "note": "原备注",
        }
        response = self.client.post("/api/transactions", json=self.payload)
        self.assertEqual(response.status_code, 201)
        self.created = response.json()
        self.assertEqual(self.created["note"], "原备注")
        self.path = f"/api/transactions/{self.created['id']}"

    def assert_saved_transaction(self, payload, expected):
        updated = self.client.put(self.path, json=payload)
        with self.subTest(method="PUT"):
            self.assertEqual(updated.status_code, 200)
            self.assertEqual(updated.json(), expected)

        with self.subTest(method="GET"):
            listing = self.client.get(
                "/api/transactions", params={"month": "2026-10", "page_size": 100}
            )
            self.assertEqual(listing.status_code, 200)
            rows = [row for row in listing.json()["items"] if row["id"] == self.created["id"]]
            self.assertEqual(rows, [expected])

    def test_explicit_empty_note_is_saved(self):
        self.assert_saved_transaction(
            {**self.payload, "note": ""}, {**self.created, "note": ""}
        )

    def test_nonempty_note_and_other_fields_are_updated(self):
        self.assert_saved_transaction(
            {
                "title": "工资调整",
                "kind": "income",
                "category": "salary",
                "amount": "42.50",
                "occurred_on": "2026-10-03",
                "note": "新备注",
            },
            {
                "id": self.created["id"],
                "title": "工资调整",
                "kind": "income",
                "category": "salary",
                "amount_cents": 4250,
                "occurred_on": "2026-10-03",
                "note": "新备注",
            },
        )

    def test_omitted_note_keeps_existing_note(self):
        payload = self.payload.copy()
        del payload["note"]
        payload["title"] = "更新名称"
        self.assert_saved_transaction(payload, {**self.created, "title": "更新名称"})

    def test_null_note_is_rejected(self):
        response = self.client.put(self.path, json={**self.payload, "note": None})
        self.assertEqual(response.status_code, 422)
