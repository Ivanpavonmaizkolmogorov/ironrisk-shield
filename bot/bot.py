from telegram.ext import Application, CommandHandler

from core.config import TELEGRAM_BOT_TOKEN
from bot.handlers import start, help_command, status


def create_bot() -> Application:
    """Crea y configura la instancia del bot de Telegram."""
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Registrar handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("status", status))

    return app
