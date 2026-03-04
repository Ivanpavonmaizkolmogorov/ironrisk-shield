"""
🛡️ IronRisk Shield — Punto de entrada principal.

Inicia el servidor FastAPI (webhooks) y el bot de Telegram.
"""

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from core.config import HOST, PORT
from webhooks.routes import router as webhook_router, api_router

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
    uvicorn.run("main:app", host=HOST, port=PORT, reload=True)
