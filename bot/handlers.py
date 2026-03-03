from telegram import Update
from telegram.ext import ContextTypes


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handler para el comando /start."""
    await update.message.reply_text(
        "🛡️ ¡Bienvenido a IronRisk Shield!\n\n"
        "Soy tu asistente de gestión de riesgo para MetaTrader.\n"
        "Usa /help para ver los comandos disponibles."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handler para el comando /help."""
    help_text = (
        "📋 *Comandos disponibles:*\n\n"
        "/start — Iniciar el bot\n"
        "/help — Mostrar esta ayuda\n"
        "/status — Estado del servicio\n"
    )
    await update.message.reply_text(help_text, parse_mode="Markdown")


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handler para el comando /status."""
    await update.message.reply_text("✅ IronRisk Shield está activo y operativo.")
