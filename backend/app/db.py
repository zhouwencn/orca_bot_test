import os
import sqlite3
from contextlib import closing, contextmanager
from datetime import date
from pathlib import Path


DB_PATH = Path(os.environ.get(
    "LEDGER_DB_PATH", Path(__file__).resolve().parents[1] / "data" / "ledger.sqlite3"
))

CATEGORIES = {
    "expense": {
        "food": "餐饮",
        "transport": "交通",
        "shopping": "购物",
        "housing": "居住",
        "entertainment": "娱乐",
        "health": "健康",
        "other-expense": "其他支出",
    },
    "income": {
        "salary": "工资",
        "freelance": "兼职",
        "bonus": "奖金",
        "other-income": "其他收入",
    },
}


@contextmanager
def connect():
    with closing(sqlite3.connect(DB_PATH)) as connection, connection:
        connection.row_factory = sqlite3.Row
        yield connection


def initialize():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        exists = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'transactions'"
        ).fetchone()
        if exists:
            return

        connection.execute("""
            CREATE TABLE transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                kind TEXT NOT NULL CHECK (kind IN ('income', 'expense')),
                category TEXT NOT NULL,
                amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
                occurred_on TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT ''
            )
        """)
        connection.execute("CREATE INDEX transactions_by_date ON transactions (occurred_on)")
        connection.executemany("""
            INSERT INTO transactions (title, kind, category, amount_cents, occurred_on, note)
            VALUES (?, ?, ?, ?, ?, ?)
        """, demo_transactions())


def demo_transactions():
    today = date.today()
    previous_month = date(today.year - (today.month == 1), today.month - 1 or 12, 1)
    examples = [
        ("工作日午餐", "expense", "food", 5800, 0, "和同事一起吃饭"),
        ("地铁通勤", "expense", "transport", 600, 0, ""),
        ("本月工资", "income", "salary", 1280000, 1, "工资到账"),
        ("周末电影", "expense", "entertainment", 9800, 2, ""),
        ("家居用品", "expense", "shopping", 26900, 3, "书桌收纳"),
        ("朋友聚餐", "expense", "food", 22860, 4, ""),
        ("设计稿尾款", "income", "freelance", 160000, 5, ""),
        ("本月房租", "expense", "housing", 280000, 6, ""),
        ("水果和牛奶", "expense", "food", 7650, 6, ""),
        ("话费充值", "expense", "other-expense", 10000, 7, ""),
        ("共享单车", "expense", "transport", 450, 8, ""),
        ("日常药品", "expense", "health", 3900, 9, ""),
    ]
    for anchor in (today, previous_month.replace(day=24)):
        for title, kind, category, amount, offset, note in examples:
            day = anchor.replace(day=max(1, anchor.day - offset))
            yield title, kind, category, amount, day.isoformat(), note
