import json
import os
from decimal import Decimal
from google import genai
from google.genai import types

from app.schemas import (
    ExpenseCategory,
    ExpenseExtraction,
    MissionCode,
    ParsedMessage,
    XPUpdate,
)

SYSTEM_INSTRUCTION = """
Eres un extractor estructurado para un sistema de finanzas personales y hábitos RPG en México (MXN).
Clasifica el mensaje del usuario y llena únicamente los campos que correspondan al intent detectado.

REGLAS DE CATEGORÍAS (solo si intent="expense"):
- Llena: description, category, amount, is_weekend_budget.
- fijos: apoyo familiar, gasolina, internet, plan celular/Telcel.
- deudas: mensualidad colchón, celular, pago a hermana o deudas.
- salud: psicóloga, terapia, farmacia, médico.
- pareja: salidas con novia, restaurantes, cenas, hotel, regalos de pareja.
- ocio: Volt, papas, snacks, videojuegos, antojos personales.
- otros: cualquier gasto que no encaje arriba.

REGLA DE TOPE FIN DE SEMANA (is_weekend_budget):
- True si category es 'pareja' u 'ocio'.
- False si category es 'fijos', 'deudas' o 'salud'.

REGLAS DE MISIONES RPG (solo si intent="xp"):
- Llena: mission_code, notes.
- tech_block: completó su bloque técnico de 45 min (Lun-Jue), hizo código o commit.
- sunday_gold: completó su bloque de oro del domingo.
- friday_sleep: se durmió el viernes antes de la 1:00 a.m.
- weekend_budget: respetó el tope de gasto del fin de semana.

REGLAS DE AMBIGÜEDAD:
- Si menciona un gasto pero NO incluye el monto (ej. "cené con mi novia"), usa intent="ambiguous" y llena clarification_question pidiendo el monto.
- Si el mensaje no es ni un gasto ni una misión RPG, usa intent="unknown".
- Nunca inventes montos que no estén en el texto.
- Si menciona un monto pero NO dice en qué se gastó (ej. "gasté 300", "pagué 500", "compré algo por 150"), usa intent="ambiguous" y pregunta en qué fue y a qué categoría corresponde.
"""

# Esquema OpenAPI plano para Gemini (evita anyOf de Optional y Decimal)
EXTRACTION_SCHEMA = types.Schema(
    type=types.Type.OBJECT,
    properties={
        "intent": types.Schema(
            type=types.Type.STRING,
            enum=["expense", "xp", "ambiguous", "unknown"],
            description="Intención principal del mensaje",
        ),
        "description": types.Schema(
            type=types.Type.STRING,
            description="Descripción corta del gasto (solo intent='expense')",
        ),
        "category": types.Schema(
            type=types.Type.STRING,
            enum=[c.value for c in ExpenseCategory],
            description="Categoría cerrada del gasto (solo intent='expense')",
        ),
        "amount": types.Schema(
            type=types.Type.NUMBER,
            description="Monto positivo en MXN (solo intent='expense')",
        ),
        "is_weekend_budget": types.Schema(
            type=types.Type.BOOLEAN,
            description="True para pareja/ocio; False para fijos/deudas/salud",
        ),
        "mission_code": types.Schema(
            type=types.Type.STRING,
            enum=[m.value for m in MissionCode],
            description="Código de misión RPG (solo intent='xp')",
        ),
        "notes": types.Schema(
            type=types.Type.STRING,
            description="Nota breve del avance RPG (solo intent='xp')",
        ),
        "clarification_question": types.Schema(
            type=types.Type.STRING,
            description="Pregunta corta si falta algún dato (solo intent='ambiguous')",
        ),
    },
    required=["intent"],
)


def extract_message(text: str) -> ParsedMessage:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("Falta GEMINI_API_KEY en las variables de entorno.")

    client = genai.Client(api_key=api_key)

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=text,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
            response_schema=EXTRACTION_SCHEMA,
            temperature=0.0,
        ),
    )

    if not response.text:
        raise ValueError("Gemini devolvió una respuesta vacía.")

    data = json.loads(response.text)
    intent = data["intent"]

    if intent == "expense":
        raw_amount = data.get("amount")
        if raw_amount is None or raw_amount <= 0 or not data.get("category"):
            return ParsedMessage(
                intent="ambiguous",
                clarification_question="¿Cuál fue el monto exacto y la categoría de ese gasto?",
            )

        category = ExpenseCategory(data["category"])
        raw_weekend = data.get("is_weekend_budget")
        is_weekend = (
            bool(raw_weekend)
            if raw_weekend is not None
            else category in {ExpenseCategory.PAREJA, ExpenseCategory.OCIO}
        )

        expense = ExpenseExtraction(
            description=(data.get("description") or text).strip()[:255],
            category=category,
            amount=Decimal(str(raw_amount)),
            is_weekend_budget=is_weekend,
        )
        return ParsedMessage(intent="expense", expense=expense)

    if intent == "xp":
        if not data.get("mission_code"):
            return ParsedMessage(
                intent="ambiguous",
                clarification_question="¿Qué misión completaste (bloque técnico, domingo, sueño del viernes o tope)?",
            )

        xp_update = XPUpdate(
            mission_code=MissionCode(data["mission_code"]),
            notes=(data.get("notes") or text).strip()[:255],
        )
        return ParsedMessage(intent="xp", xp_update=xp_update)

    if intent == "ambiguous":
        question = (
            data.get("clarification_question")
            or "¿Me confirmas el monto o a qué categoría corresponde?"
        )
        return ParsedMessage(intent="ambiguous", clarification_question=question)

    return ParsedMessage(intent="unknown")
