import os
import time
from decimal import Decimal
import pytest

from app.extractor import extract_message
from app.schemas import ExpenseCategory, MissionCode
from app.validation import build_ingestion_preview

RUN_LLM = os.getenv("RUN_LLM_TESTS") == "1"
DELAY_SEC = float(os.getenv("LLM_TEST_DELAY_SEC", "2.0"))

pytestmark = pytest.mark.skipif(
    not RUN_LLM,
    reason="Pruebas reales contra Gemini desactivadas. Ejecuta con RUN_LLM_TESTS=1.",
)


def _preview_with_retry(text: str, retries: int = 2):
    """Ejecuta extracción + filtro con pausa y reintento ante límites 429."""
    for attempt in range(retries + 1):
        try:
            time.sleep(DELAY_SEC)
            parsed = extract_message(text)
            return build_ingestion_preview(parsed)
        except Exception as exc:
            msg = str(exc)
            if ("429" in msg or "RESOURCE_EXHAUSTED" in msg) and attempt < retries:
                time.sleep(20)
                continue
            raise


# 9 casos de gastos reales (categoría, monto y bandera de tope fin de semana)
EXPENSE_CASES = [
    ("289 gasolina moto", ExpenseCategory.FIJOS, Decimal("289"), False),
    ("1000 apoyo familiar de la semana", ExpenseCategory.FIJOS, Decimal("1000"), False),
    ("pague 419 de internet de la casa", ExpenseCategory.FIJOS, Decimal("419"), False),
    ("990 mensualidad del colchon y celular", ExpenseCategory.DEUDAS, Decimal("990"), False),
    ("500 pago a mi hermana", ExpenseCategory.DEUDAS, Decimal("500"), False),
    ("250 sesion con la psicologa", ExpenseCategory.SALUD, Decimal("250"), False),
    ("550 hotel sabado", ExpenseCategory.PAREJA, Decimal("550"), True),
    ("cenamos con mi novia 420 pesos", ExpenseCategory.PAREJA, Decimal("420"), True),
    ("65 de un volt y unas papas", ExpenseCategory.OCIO, Decimal("65"), True),
]

# 3 casos de misiones RPG
XP_CASES = [
    ("termine mi bloque tecnico de hoy", MissionCode.TECH_BLOCK, 10),
    ("listo el bloque de oro del domingo", MissionCode.SUNDAY_GOLD, 20),
    ("el viernes me dormi antes de la 1 am", MissionCode.FRIDAY_SLEEP, 20),
]

# 3 casos de control (2 ambiguos + 1 fuera de dominio)
GUARDRAIL_CASES = [
    ("cene con mi novia", "needs_clarification", False),
    ("gaste 300", "needs_clarification", False),
    ("hola, que tal tu dia?", "ignored", False),
]


@pytest.mark.parametrize("text,expected_cat,expected_amount,expected_weekend", EXPENSE_CASES)
def test_real_expense_parsing(text, expected_cat, expected_amount, expected_weekend):
    preview = _preview_with_retry(text)
    assert preview.status == "ready_to_save"
    assert preview.can_write_db is True
    assert preview.parsed.intent == "expense"

    exp = preview.parsed.expense
    assert exp is not None
    assert exp.category == expected_cat
    assert exp.amount == expected_amount
    assert exp.is_weekend_budget is expected_weekend


@pytest.mark.parametrize("text,expected_mission,expected_xp", XP_CASES)
def test_real_xp_parsing(text, expected_mission, expected_xp):
    preview = _preview_with_retry(text)
    assert preview.status == "ready_to_save"
    assert preview.can_write_db is True
    assert preview.parsed.intent == "xp"

    xp = preview.parsed.xp_update
    assert xp is not None
    assert xp.mission_code == expected_mission
    assert xp.xp_earned == expected_xp


@pytest.mark.parametrize("text,expected_status,expected_write", GUARDRAIL_CASES)
def test_real_guardrail_parsing(text, expected_status, expected_write):
    preview = _preview_with_retry(text)
    assert preview.status == expected_status
    assert preview.can_write_db is expected_write
