from decimal import Decimal

from app.schemas import (
    ExpenseCategory,
    ExpenseExtraction,
    MissionCode,
    ParsedMessage,
    XPUpdate,
)
from app.validation import build_ingestion_preview


def test_valid_expense_is_ready_to_save():
    parsed = ParsedMessage(
        intent="expense",
        expense=ExpenseExtraction(
            description="Hotel sábado",
            category=ExpenseCategory.PAREJA,
            amount=Decimal("550"),
            is_weekend_budget=True,
        ),
    )
    preview = build_ingestion_preview(parsed)
    assert preview.status == "ready_to_save"
    assert preview.can_write_db is True


def test_vague_otros_expense_is_blocked():
    parsed = ParsedMessage(
        intent="expense",
        expense=ExpenseExtraction(
            description="gasté algo",
            category=ExpenseCategory.OTROS,
            amount=Decimal("300"),
            is_weekend_budget=False,
        ),
    )
    preview = build_ingestion_preview(parsed)
    assert preview.status == "needs_clarification"
    assert preview.can_write_db is False
    assert preview.parsed.intent == "ambiguous"


def test_high_amount_expense_asks_confirmation():
    parsed = ParsedMessage(
        intent="expense",
        expense=ExpenseExtraction(
            description="Hotel sábado",
            category=ExpenseCategory.PAREJA,
            amount=Decimal("55000"),
            is_weekend_budget=True,
        ),
    )
    preview = build_ingestion_preview(parsed)
    assert preview.status == "needs_clarification"
    assert preview.can_write_db is False


def test_missing_amount_from_llm_is_blocked():
    parsed = ParsedMessage(
        intent="ambiguous",
        clarification_question="¿Cuánto fue la cena con tu novia?",
    )
    preview = build_ingestion_preview(parsed)
    assert preview.status == "needs_clarification"
    assert preview.can_write_db is False


def test_xp_update_is_ready_to_save_with_official_points():
    parsed = ParsedMessage(
        intent="xp",
        xp_update=XPUpdate(mission_code=MissionCode.TECH_BLOCK, notes="Ambiguity guard"),
    )
    preview = build_ingestion_preview(parsed)
    assert preview.status == "ready_to_save"
    assert preview.can_write_db is True
    assert preview.parsed.xp_update.xp_earned == 10


def test_unknown_message_is_ignored():
    preview = build_ingestion_preview(ParsedMessage(intent="unknown"))
    assert preview.status == "ignored"
    assert preview.can_write_db is False