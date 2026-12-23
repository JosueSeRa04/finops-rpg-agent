import os
from decimal import Decimal
import psycopg
from psycopg.rows import dict_row
from fastapi import FastAPI, HTTPException

from pydantic import BaseModel
from app.extractor import extract_message
from app.schemas import ParsedMessage, ExpenseExtraction, XPUpdate
from app.validation import IngestionPreview, build_ingestion_preview

from app.finance import (
    calculate_biweekly_free_balance,
    calculate_weekend_budget_left,
    calculate_weekly_xp,
)

app = FastAPI(title="FinOps RPG Agent", version="0.1.0")

DATABASE_URL = os.getenv("DATABASE_URL")

class ParsedRequest(BaseModel):
    text: str

@app.get("/health")
def health_check():
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                cur.fetchone()
        return {"status": "ok", "database": "connected"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"DB error: {str(e)}")

@app.get("/summary")
def get_financial_summary():
    try:
        with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT name, amount FROM budgets;")
                budgets = {r["name"]: Decimal(str(r["amount"])) for r in cur.fetchall()}

                cur.execute(
                    "SELECT amount, frequency, end_date, is_active FROM fixed_obligations;"
                )
                obligations = cur.fetchall()

                # Gastos de los últimos 15 días
                cur.execute(
                    """
                    SELECT amount, is_weekend_budget
                    FROM transactions
                    WHERE ocurred_at >= CURRENT_DATE - INTERVAL '15 days';
                    """
                )
                txs = cur.fetchall()

        biweekly_income = budgets.get("ingreso_quincenal", Decimal("0"))
        weekend_cap = budgets.get("tope_fin_de_semana", Decimal("1000"))

        variable_expenses = [t["amount"] for t in txs]
        weekend_expenses = [t["amount"] for t in txs if t["is_weekend_budget"]]

        return {
            "biweekly": calculate_biweekly_free_balance(
                biweekly_income, obligations, variable_expenses
            ),
            "weekend": calculate_weekend_budget_left(weekend_cap, weekend_expenses),
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/xp")
def get_weekly_xp():
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                # XP acumulado desde el lunes de la semana actual
                cur.execute(
                    """
                    SELECT xp_earned
                    FROM xp_logs
                    WHERE logged_at >= date_trunc('week', CURRENT_DATE);
                    """
                )
                entries = [row[0] for row in cur.fetchall()]
        return calculate_weekly_xp(entries)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/parse", response_model=ParsedMessage)
def parse_free_text(req: ParsedRequest):
    try:
        return extract_message(req.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en extracción: {str(e)}")

@app.post("/ingest/preview", response_model=IngestionPreview)
def preview_ingestion(req: ParsedRequest):
    try:
        parsed = extract_message(req.text)
        return build_ingestion_preview(parsed)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en vista previa: {str(e)}")

@app.post("/transactions", status_code=201)
def create_transaction(expense: ExpenseExtraction):
    try:
        with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO transactions (description, category, amount, is_weekend_budget)
                    VALUES (%s, %s::expense_category, %s, %s)
                    RETURNING id, description, category, amount, is_weekend_budget, ocurred_at;
                    """,
                    (
                        expense.description,
                        expense.category.value,
                        expense.amount,
                        expense.is_weekend_budget,
                    ),
                )
                row = cur.fetchone()
        row["amount"] = float(row["amount"])
        return row
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al guardar el gasto: {str(e)}")

@app.post("/xp", status_code=201)
def create_xp_log(xp: XPUpdate):
    try:
        with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO xp_logs (mission_code, xp_earned, notes)
                    VALUES (%s, %s, %s)
                    RETURNING id, mission_code, xp_earned, notes, logged_at; 
                    """,
                    (xp.mission_code.value, xp.xp_earned, xp.notes),
                )
                row = cur.fetchone()
        return row
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al guardar XP: {str(e)}")        