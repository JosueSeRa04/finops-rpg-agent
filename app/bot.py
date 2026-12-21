import logging
import os
import httpx
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ALLOWED_USER_ID = int(os.getenv("TELEGRAM_ALLOWED_USER_ID", "0"))
API_BASE_URL = os.getenv("API_BASE_URL", "http://api:8000")

def is_authorized(update: Update) -> bool:
    user = update.effective_user
    return user is not None and user.id == ALLOWED_USER_ID

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    msg = (
        "<b>FinOps RPG Agent activo </b>\n\n"
        "Comandos disponibles:\n"
        "* /saldo - Saldo libre quincenal y tope de fin de semana\n"
        "* /xp - Tu progreso de XP de la semana actual"
    )
    await update.message.reply_text(msg, parse_mode=ParseMode.HTML)


async def saldo_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{API_BASE_URL}/summary")
            resp.raise_for_status()
            data = resp.json()

        bw = data["biweekly"]
        wk = data["weekend"]
        alerta = " <b>ALERTA: Superaste el 80'%' de tu tope</b>\n" if wk["alert_80_triggered"] else "" 

        msg = (
            "<b>Resumen Financiero</b>\n\n"
            f"<b>Quincena actual:</b>\n"
            f" * Ingreso: ${bw['biweekly_income']:,.2f}\n"
            f" * Fijos y deudas: -${bw['fixed_obligations_biweekly']:,.2f}\n"
            f" * Gastos variables: -${bw['variable_expenses']:,.2f}\n"
            f" * <b>Saldo libre: ${bw['free_balance']:,.2f}</b>\n\n"
            f"<b>Tope Fin de Semana:</b>\n"
            f"{alerta}"
            f" * Gastando: ${wk['spent']:,.2f} / ${wk['weekend_cap']:,.2f} ({wk['percent_used']}%)\n"
            f" * <b>Disponible: ${wk['remaining']:,.2f}</b>"
        )
        await update.message.reply_text(msg, parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.error("Error en /saldo: %s", e)
        await update.message.reply_text("Error al consultar /summary en la API.")

async def xp_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{API_BASE_URL}/xp")
            resp.raise_for_status()
            data = resp.json()

        estado = "[] <b>Semana ganada</b>" if data["week_won"] else f"Te faltan <b>{data['remaining_to_win']} XP</b> para ganar la semana."
        msg = (
            "<b>Progreso RGB Semanal</b>\n\n"
            f"* XP acumulado: <b>{data['total_xp']} / {data['target_xp']} XP</b>\n"
            f"* Estado: {estado}"
        )
        await update.message.reply_text(msg, parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.error("Error en /xp: %s", e)
        await update.message.reply_text("Error al consultar /xp en la API.")


def main() -> None:
    if not TOKEN:
        raise ValueError("Falta TELEGRAM_BOT_TOKEN en las variables de entorno")

    app = (
        Application.builder()
        .token(TOKEN)
        .connect_timeout(15.0)
        .read_timeout(15.0)
        .build()
    )
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("saldo", saldo_cmd))
    app.add_handler(CommandHandler("xp", xp_cmd))

    logger.info("Bot iniciado en modo polling...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()