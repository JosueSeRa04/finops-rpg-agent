from datetime import date
from decimal import Decimal
from app.finance import (
    calculate_biweekly_free_balance,
    calculate_weekend_budget_left,
    calculate_weekly_xp,
)


def test_biweekly_free_balance_excludes_expired_debts():
    obligations = [
        {"amount": 1000, "frequency": "weekly", "end_date": None, "is_active": True},
        {"amount": 990, "frequency": "monthly", "end_date": date(2027, 8, 31), "is_active": True},
        {"amount": 500, "frequency": "monthly", "end_date": date(2026, 1, 1), "is_active": True},
    ]
    res = calculate_biweekly_free_balance(
        biweekly_income=Decimal("12400"),
        obligations=obligations,
        variable_expenses=[Decimal("400")],
        today=date(2026, 12, 17),
    )

    assert res["fixed_obligations_biweekly"] == 2495.0
    assert res["free_balance"] == 9505.0

def test_weekend_budget_alert_at_80_percent():
    res = calculate_weekend_budget_left(
        weekend_cap=Decimal("1000"),
        weekend_expenses=[Decimal("550"), Decimal("250")],
    )
    assert res["remaining"] == 200.0
    assert res["percent_used"] == 80.0
    assert res["alert_80_triggered"] is True

def test_weekly_xp_status():
    res = calculate_weekly_xp([10, 10, 10, 10, 20, 20])
    assert res["total_xp"] == 80
    assert res["week_won"] is True
    assert res["remaining_to_win"] == 0