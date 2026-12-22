from decimal import Decimal
import pytest
from pydantic import ValidationError

from app.schemas import (
    ExpenseCategory,
    ExpenseExtraction,
    MissionCode,
    ParsedMessage,
    XPUpdate,
)

def test_valid_expense_extraction():
    msg = ParsedMessage(
        intent="expense",
        expense=ExpenseExtraction(
            description="Restaurante Sabado",
            category=ExpenseCategory.PAREJA,
            amount=Decimal("550.0"),
            is_weekend_budget=True,
        ),
    )
    assert msg.expense.amount == Decimal("550.0")
    assert msg.expense.category == ExpenseCategory.PAREJA

def test_rejects_negative_amount_and_invalid_category():
    with pytest.raises(ValidationError):
        ExpenseExtraction(description="Error", category="fiesta", amount=Decimal("100"))

    with pytest.raises(ValidationError):
        ExpenseExtraction(description="Error", category=ExpenseCategory.OCIO, amount=Decimal("-50"))

def test_xp_update_forces_deterministic_points():
    # Aunque el LLM sugiera 999 XP, el validador fuerza 10 XP para tech_block
    xp = XPUpdate(mission_code=MissionCode.TECH_BLOCK, xp_earned=999, notes="Esquemas Pydantic")
    assert xp.xp_earned == 10

def test_ambiguous_requires_clarification_question():
    with pytest.raises(ValidationError):
        ParsedMessage(intent="ambiguos")