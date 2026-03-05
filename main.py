"""
🛡️ IronRisk Shield — Punto de entrada principal.

Inicia el servidor FastAPI (webhooks) y el bot de Telegram.
"""

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from core.config import HOST, PORT
from webhooks.routes import router as webhook_router, api_router
import database  # Initialize DB on startup

# --- FastAPI App ---
app = FastAPI(
    title="IronRisk Shield",
    description="Backend para Bot de Telegram con webhooks de MetaTrader",
    version="0.1.0",
)

# Registrar rutas
app.include_router(webhook_router)
app.include_router(api_router)

# Servir landing page como archivos estáticos
app.mount("/", StaticFiles(directory="landing", html=True), name="landing")


if __name__ == "__main__":
    import subprocess
    import sys
    import os

    # Determinar ruta del bot
    bot_path = os.path.join(os.path.dirname(__file__), "telegram_bot.py")

    # Iniciar el bot de Telegram en segundo plano
    telegram_process = subprocess.Popen([sys.executable, bot_path])

    try:
        # Iniciar servidor web FastAPI
        uvicorn.run("main:app", host=HOST, port=PORT, reload=False) # Reload False para evitar forks múltiples del bot
    finally:
        # Al cerrar el servidor web, asegúrate de cerrar el bot de Telegram
        telegram_process.terminate()
