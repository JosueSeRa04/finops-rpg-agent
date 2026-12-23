from decimal import Decimal
import re
from typing import Literal
from pydantic import BaseModel

from app.schemas import ExpenseCategory, ParsedMessage

VAGUE_DESCRIPTION = {
    "gasto",
    "gaste",
    "gasté",
    "pago",
    "pague",
    "pagué",
    "compra",
    "compré",
    "compre",
    "algo",
    "cosa",
    "cosas",
    "transferencia",
    "varios",
    "otro",
    "otros",
}

HIGH_AMOUNT_THRESHOLD = Decimal("15000.00")

class IngestionPreview(BaseModel):
    status: Literal["ready_to_save", "needs_clarification", "ignored"]
    can_write_db: bool
    parsed: ParsedMessage
    message_to_user: str

def _is_vague_description(description: str) -> bool:
    tokens = re.findall(r"[a-záéíóúñ]+", description.lower())
    if not tokens:
        return True
    meaningful = [t for t in tokens if t not in VAGUE_DESCRIPTION and len(t) > 2]
    return len(meaningful) == 0

def apply_ambiguity_guard(parsed: ParsedMessage) -> ParsedMessage:
    """Regla determinista posterior al LLM para frenar datos incompletos o dudosos."""
    if parsed.intent == "expense" and parsed.expense is not None:
        exp = parsed.expense

        if exp.amount <= 0:
            return ParsedMessage(
                intent="ambiguous",
                clarification_question="¿Cuál fue el monto exacto en MXN de ese gasto?",
            )

        if exp.category == ExpenseCategory.OTROS and _is_vague_description(exp.description):
            return ParsedMessage(
                intent="ambiguous",
                clarification_question=(
                    f"Registraste ${exp.amount:,.2f}, pero falta contexto. "
                    "¿En qué gastaste y a qué categoría va (fijos, deudas, salud, pareja, ocio u otros)?"
                ),
            )

        if exp.amount > HIGH_AMOUNT_THRESHOLD:
            return ParsedMessage(
                intent="ambiguous",
                clarification_question=(
                    f"Detecté un monto alto (${exp.amount:,.2} MXN para '{exp.description}')."
                    "¿El monto es correcto o se fue un digito de más?"
                ),
            )

    return parsed

def build_ingestion_preview(parsed: ParsedMessage) -> IngestionPreview:
    """Empaqueta la decisión antes de tocar PostgreSQL"""
    guarded = apply_ambiguity_guard(parsed)

    if guarded.intent == "expense" and guarded.expense is not None:
        exp = guarded.expense
        scope = "fin de semana" if exp.is_weekend_budget else "fuera del tope de fin de semana"
        return IngestionPreview(
            status="ready_to_save",
            can_write_db=True,
            parsed=guarded,
            message_to_user=(
                f"Listo para guardar gasto: {exp.description} - "
                f"{exp.amount:,.2} MXN [{exp.category.value} | {scope}]."
            ),
        )

    if guarded.intent == "xp" and guarded.xp_update is not None:
        xp = guarded.xp_update
        return IngestionPreview(
            status="ready_to_save",
            can_write_db=True,
            parsed=guarded,
            message_to_user=(
                f"Listo para registra misión: {xp.mission_code.value} (+{xp.xp_earned} XP)."
            ),
        )

    if guarded.intent == "ambiguous":
        return  IngestionPreview(
            status="needs_clarification",
            can_write_db=False,
            parsed=guarded,
            message_to_user=guarded.clarification_question or '¿Me puedes aclarar el dato faltante?',
        )

    return IngestionPreview(
        status="ignored",
        can_write_db=False,
        parsed=guarded,
        message_to_user="No detecté un gastó ni una misión RPG. Usa /saldo, /xp o escribe algo como '200 cena novia'.",
    )