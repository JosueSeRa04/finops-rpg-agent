from decimal import Decimal
from enum import Enum
from typing import Literal, Optional
from pydantic import BaseModel, Field, model_validator


class ExpenseCategory(str, Enum):
    FIJOS = "fijos"
    DEUDAS = "deudas"
    SALUD = "salud"
    PAREJA = "pareja"
    OCIO = "ocio"
    OTROS = "otros"

class MissionCode(str, Enum):
    TECH_BLOCK = "tech_block"           # +10 xp (Lun-Jue 45 min)
    SUNDAY_GOLD = "sunday_gold"         # +20 xp (Bloque de oro en domingo)
    FRIDAY_SLEEP = "friday_sleep"       # +20 xp (Dormir antes de la 1:00 a.m)
    WEEKEND_BUDGET = "weekend_budget"   # +20 xp (Respetar tope de fin de semana)

MISSION_XP_MAP = {
    MissionCode.TECH_BLOCK: 10,
    MissionCode.SUNDAY_GOLD: 20,
    MissionCode.FRIDAY_SLEEP: 20,
    MissionCode.WEEKEND_BUDGET: 20,
}


class ExpenseExtraction(BaseModel):
    description: str = Field(..., min_length=2, max_length=255, description="Descripción corta del gasto")
    category: ExpenseCategory = Field(..., description="Categoría cerrada del gasto")
    amount: Decimal = Field(..., gt=0, description="Monto positivo en MXN")
    is_weekend_budget: bool = Field(
        default=False,
        description="True si el gasto descuenta el tope de fin de semana (salidas, antojos, etc.)",
    )

class XPUpdate(BaseModel):
    mission_code: MissionCode = Field(..., description="Código de la misión completada")
    xp_earned: Optional[int] = Field(default=None, gt=0, description="XP otorgado (Se autocompleta si es None)")
    notes: str = Field(default="", max_length=255, description="Nota breve del avance")

    @model_validator(mode="after")
    def assign_default_xp(self) -> "XPUpdate":
        # Regla determinista: si el LLM no manda XP o manda uno distinto, forzamos el valor oficial
        self.xp_earned = MISSION_XP_MAP[self.mission_code]
        return self

class ParsedMessage(BaseModel):
    """Contrato principal que devolverá el LLM con Structured Outputs."""
    intent: Literal["expense", "xp", "ambiguous", "unknown"]
    expense: Optional[ExpenseExtraction] = None
    xp_update: Optional[XPUpdate] = None
    clarification_question: Optional[str] = Field(
        default=None,
        description="Pregunta concreta al usuario si falta monto, categoría o misión.",
    )

    @model_validator(mode="after")
    def validate_payload_matches_intent(self) -> "ParsedMessage":
        if self.intent == "expense" and self.expense is None:
            raise ValueError("intent='expense' requiere el objeto 'expense'")
        if self.intent == "xp" and self.xp_update is None:
            raise ValueError("intent='xp' requiere el objeto 'xp_update")
        if self.intent == "ambiguous" and not self.clarification_question:
            raise ValueError("intent='ambiguous' requiere 'clarification_question'")
        return self
        