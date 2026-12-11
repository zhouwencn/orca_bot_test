from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Path, Query, Response, status
from pydantic import (
    BaseModel,
    Field,
    StringConstraints,
    ValidationError,
    ValidatorFunctionWrapHandler,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

from .db import CATEGORIES, connect, initialize


Kind = Literal["income", "expense"]
Month = Annotated[str, Query(pattern=r"^[1-9][0-9]{3}-(0[1-9]|1[0-2])$")]
TransactionId = Annotated[int, Path(ge=1, le=9_223_372_036_854_775_807)]


class TransactionInput(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    kind: Kind
    category: str
    amount: Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
    occurred_on: Annotated[date, Field(ge=date(1000, 1, 1))]
    note: Annotated[str, StringConstraints(max_length=200)] = ""

    @field_validator("amount", mode="wrap")
    @classmethod
    def validate_amount(cls, value: object, handler: ValidatorFunctionWrapHandler) -> Decimal:
        try:
            return handler(value)
        except ValidationError as error:
            detail = error.errors()[0]
            if detail["type"] != "greater_than":
                raise
            raise PydanticCustomError("greater_than", "金额必须大于 {gt}", detail["ctx"]) from error

    @model_validator(mode="after")
    def validate_category(self):
        if self.category not in CATEGORIES[self.kind]:
            raise ValueError("分类与收支类型不匹配")
        return self


class Transaction(BaseModel):
    id: int
    title: str
    kind: Kind
    category: str
    amount_cents: int
    occurred_on: date
    note: str


class TransactionPage(BaseModel):
    items: list[Transaction]
    total: int
    page: int
    page_size: int


class CategoryTotal(BaseModel):
    category: str
    amount_cents: int


class MonthlySummary(BaseModel):
    income_cents: int
    expense_cents: int
    balance_cents: int
    expense_by_category: list[CategoryTotal]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize()
    yield


app = FastAPI(title="拾账 API", version="0.1.0", lifespan=lifespan)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/categories")
def categories():
    return CATEGORIES


@app.get("/api/summary", response_model=MonthlySummary)
def summary(month: Month):
    month_bounds = (f"{month}-01", f"{month}-31")
    with connect() as connection:
        connection.execute("BEGIN")
        totals = dict(connection.execute("""
            SELECT kind, SUM(amount_cents)
            FROM transactions
            WHERE occurred_on BETWEEN ? AND ?
            GROUP BY kind
        """, month_bounds).fetchall())
        expenses = connection.execute("""
            SELECT category, SUM(amount_cents) AS amount_cents
            FROM transactions
            WHERE kind = 'expense' AND occurred_on BETWEEN ? AND ?
            GROUP BY category
            ORDER BY amount_cents DESC, category
        """, month_bounds).fetchall()

    income = totals.get("income", 0)
    expense = totals.get("expense", 0)
    return {
        "income_cents": income,
        "expense_cents": expense,
        "balance_cents": income - expense,
        "expense_by_category": [dict(row) for row in expenses],
    }


@app.get("/api/transactions", response_model=TransactionPage)
def transactions(
    month: Month,
    kind: Kind | None = None,
    category: Annotated[str | None, Query(max_length=40)] = None,
    q: Annotated[str, Query(max_length=100)] = "",
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 8,
):
    conditions = ["occurred_on BETWEEN ? AND ?"]
    params = [f"{month}-01", f"{month}-31"]
    if kind:
        conditions.append("kind = ?")
        params.append(kind)
    if category:
        conditions.append("category = ?")
        params.append(category)
    if q:
        conditions.append("(instr(lower(title), lower(?)) > 0 OR instr(lower(note), lower(?)) > 0)")
        params.extend([q, q])

    where = " AND ".join(conditions)
    with connect() as connection:
        connection.execute("BEGIN")
        total = connection.execute(
            f"SELECT COUNT(*) FROM transactions WHERE {where}", params
        ).fetchone()[0]
        rows = connection.execute(f"""
            SELECT * FROM transactions WHERE {where}
            ORDER BY occurred_on DESC, id ASC
            LIMIT ? OFFSET ?
        """, (*params, page_size, (page - 1) * page_size)).fetchall()

    return {"items": [dict(row) for row in rows], "total": total, "page": page, "page_size": page_size}


def transaction_values(payload: TransactionInput):
    return (
        payload.title, payload.kind, payload.category, int(payload.amount * 100),
        payload.occurred_on.isoformat(),
    )


@app.post("/api/transactions", response_model=Transaction, status_code=status.HTTP_201_CREATED)
def create_transaction(payload: TransactionInput):
    with connect() as connection:
        row = connection.execute("""
            INSERT INTO transactions (title, kind, category, amount_cents, occurred_on, note)
            VALUES (?, ?, ?, ?, ?, ?)
            RETURNING *
        """, (*transaction_values(payload), payload.note)).fetchone()
        return dict(row)


@app.put("/api/transactions/{transaction_id}", response_model=Transaction)
def update_transaction(transaction_id: TransactionId, payload: TransactionInput):
    note = payload.note if "note" in payload.model_fields_set else None
    with connect() as connection:
        row = connection.execute("""
            UPDATE transactions
            SET title = ?, kind = ?, category = ?, amount_cents = ?, occurred_on = ?,
                note = COALESCE(?, note)
            WHERE id = ?
            RETURNING *
        """, (*transaction_values(payload), note, transaction_id)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="找不到这笔流水")
        return dict(row)


@app.delete("/api/transactions/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(transaction_id: TransactionId):
    with connect() as connection:
        cursor = connection.execute("DELETE FROM transactions WHERE id = ?", (transaction_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="找不到这笔流水")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
