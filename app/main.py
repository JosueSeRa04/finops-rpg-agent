import os
from decimal import Decimal
import psycopg
from psycopg.rows import dict_row
from fastapi import FastAPI, HTTPException

from pydantic import BaseModel
from app.extractor import extract_message
from app.schemas import ParsedMessage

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