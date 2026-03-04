from telegram import Update
from telegram.ext import ContextTypes


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handler para el comando /start con enfoque en protección."""
    user = update.effective_user
    await update.message.reply_text(
        f"🛡️ *IronRisk Shield Activo*\n\n"
        f"Hola {user.first_name}, estoy vigilando tu cuenta.\n\n"
        "📊 *Tu configuración:*\n"
        "Max Drawdown: 2,000\n"
        "Stagnation máx: 45 días\n\n"
        "DD actual: -320\n"
        "Stagnation actual: 5 días\n"
        "Estado: DENTRO DEL PLAN\n\n"
        "_Todo bajo control. No toques nada._",
        parse_mode="Markdown"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handler para el comando /help."""
    help_text = (
        "📋 *Comandos disponibles:*\n\n"
        "/start — Activar el guardaespaldas\n"
        "/help — Mostrar esta ayuda\n"
        "/status — Estado de tu cuenta\n"
        "/config — Ver tu configuración de riesgo\n"
    )
    await update.message.reply_text(help_text, parse_mode="Markdown")


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handler para el comando /status con datos demo realistas."""
    await update.message.reply_text(
        "📊 *Estado de tu cuenta:*\n\n"
        "Balance: 10,250.00\n"
        "Equity: 9,930.00\n\n"
        "📉 *Drawdown:*\n"
        "   Actual: -320 de 2,000 máx.\n"
        "   ▓▓▓░░░░░░░░░░░░ 16%\n\n"
        "⏳ *Stagnation:*\n"
        "   Actual: 5 días de 45 máx.\n"
        "   ▓░░░░░░░░░░░░░░ 11%\n\n"
        "Profit hoy: +48.20\n"
        "Operaciones abiertas: 3\n\n"
        "✅ _Todo bajo control. IronRisk vigila por ti._",
        parse_mode="Markdown"
    )
