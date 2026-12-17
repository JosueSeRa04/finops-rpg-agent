from datetime import date
from decimal import Decimal
from typing import Iterable


def normalize_to_biweekly(amount: Decimal, frequency: str) -> Decimal:
    """Convierte cualquier obligación fija a su equivalente quincenal"""
    if frequency == 'weekly':
        return amount * Decimal("2")
    if frequency == 'biweekly':
        return amount
    if frequency == 'monthly':
        return amount / Decimal("2")
    raise ValueError(f"Frecuencia no soportada: {frequency}")

def calculate_biweekly_free_balance(
    biweekly_income: Decimal,
    obligations: Iterable[dict],
    variable_expenses: Iterable[Decimal],
    today: date | None = None,
) -> dict:
    """Calcula el saldo libre real de la quincena descontando fijos vigentes y gastos."""
    ref_date = today or date.today()
    fixed_total = Decimal("0")

    for ob in obligations:
        if not ob.get("is_active", True):
            continue
        end_date = ob.get("end_date")
        if end_date is not None and end_date < ref_date:
            continue
        fixed_total += normalize_to_biweekly(Decimal(str(ob["amount"])), ob["frequency"])

    variable_total = sum((Decimal(str(x)) for x in variable_expenses), Decimal("0"))
    free_balance = biweekly_income - fixed_total - variable_total

    return {
        "biweekly_income": float(biweekly_income),
        "fixed_obligations_biweekly": float(fixed_total),
        "variable_expenses": float(variable_total),
        "free_balance": float(free_balance),
    }

def calculate_weekend_budget_left(
        weekend_cap: Decimal,
        weekend_expenses: Iterable[Decimal],
) -> dict:
    """Calcula cuánto queda del tope de fin de semana y el porcentaje usado."""
    spent = sum((Decimal(str(x)) for x in weekend_expenses), Decimal("0"))
    remaining = weekend_cap - spent
    pct_used = float((spent / weekend_cap) * 100) if weekend_cap > 0 else 0.0

    return {
        "weekend_cap": float(weekend_cap),
        "spent": float(spent),
        "remaining": float(remaining),
        "percent_used": round(pct_used, 2),
        "alert_80_triggered": pct_used >= 80.0,
    }

def calculate_weekly_xp(xp_entries: Iterable[int], target: int = 80) -> dict:
    """Calcula el XP semanal acumulado y si la semana ya está ganada."""
    total_xp = sum(xp_entries)
    return {
        "total_xp": total_xp,
        "target_xp": target,
        "remaining_to_win": max(0, target - total_xp),
        "week_won": total_xp >= target,
    }