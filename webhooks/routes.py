import logging
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import Optional
import telegram

from core.config import WEBHOOK_SECRET, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
from utils.image_generator import generate_thermometer

logger = logging.getLogger("ironrisk")

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

# --- Router para /api ---
api_router = APIRouter(prefix="/api", tags=["api"])


class AlertPayload(BaseModel):
    """Modelo de datos para alertas de drawdown y stagnation."""
    drawdown_money: float = Field(..., description="Drawdown actual en unidades monetarias")
    max_drawdown: float = Field(..., description="Drawdown máximo permitido en unidades monetarias")
    currency: str = Field("", description="Símbolo de moneda (vacío = genérico)")
    stagnation_days: Optional[int] = Field(None, description="Días de estancamiento actuales")
    stagnation_limit: Optional[int] = Field(None, description="Límite máximo de días de estancamiento")
    stagnation_trades: Optional[int] = Field(None, description="Trades sin progreso")
    symbol: Optional[str] = Field(None, description="Par o símbolo afectado")
    message: Optional[str] = Field(None, description="Mensaje personalizado")
    balance: Optional[float] = Field(None, description="Balance actual")
    equity: Optional[float] = Field(None, description="Equity actual")


@router.post("/metatrader")
async def metatrader_webhook(request: Request):
    """Recibe webhooks desde MetaTrader."""
    secret = request.headers.get("X-Webhook-Secret", "")
    if secret != WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Invalid webhook secret")

    payload = await request.json()
    return {"status": "received", "payload": payload}


@router.get("/health")
async def health_check():
    """Endpoint de salud del servicio."""
    return {"status": "ok", "service": "ironrisk-shield"}


@api_router.post("/alert")
async def drawdown_alert(request: Request, payload: AlertPayload):
    """
    Recibe una alerta de drawdown/stagnation desde MetaTrader y notifica vía Telegram.

    Headers requeridos:
        X-Webhook-Secret: secreto de autenticación

    Body (JSON):
        drawdown_money (float): drawdown actual en unidades monetarias
        max_drawdown (float): drawdown máximo permitido
        currency (str): "$" o "€"
        stagnation_days (int, opcional): días de estancamiento
        stagnation_limit (int, opcional): límite máximo de días
        stagnation_trades (int, opcional): trades sin progreso
        symbol (str, opcional): par afectado
        balance (float, opcional): balance actual
        equity (float, opcional): equity actual
    """
    # Validar secreto
    secret = request.headers.get("X-Webhook-Secret", "")
    if secret != WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Invalid webhook secret")

    c = payload.currency
    dd_ratio = payload.drawdown_money / payload.max_drawdown if payload.max_drawdown > 0 else 0

    # Severidad basada en ratio DD actual / DD máximo
    if dd_ratio >= 0.8:
        severity = "🔴"
        dd_status = "CRÍTICO"
    elif dd_ratio >= 0.5:
        severity = "🟡"
        dd_status = "ELEVADO"
    else:
        severity = "🟢"
        dd_status = "BAJO CONTROL"

    alert_msg = (
        f"{severity} *ALERTA DE MONITORIZACIÓN*\n\n"
        f"📉 *Drawdown:*\n"
        f"   Actual: -{c}{payload.drawdown_money:,.0f} de {c}{payload.max_drawdown:,.0f} máx.\n"
        f"   Estado: {dd_status}\n"
    )

    # Stagnation
    if payload.stagnation_days is not None:
        stag_limit = payload.stagnation_limit or 45
        stag_ratio = payload.stagnation_days / stag_limit if stag_limit > 0 else 0
        stag_icon = "🔴" if stag_ratio >= 0.8 else "🟡" if stag_ratio >= 0.5 else "🟢"
        alert_msg += (
            f"\n⏳ *Stagnation:*\n"
            f"   {stag_icon} {payload.stagnation_days} días de {stag_limit} máx.\n"
        )
        if payload.stagnation_trades is not None:
            alert_msg += f"   Trades sin progreso: {payload.stagnation_trades}\n"

    if payload.symbol:
        alert_msg += f"\n💱 Símbolo: {payload.symbol}\n"
    if payload.balance:
        alert_msg += f"💰 Balance: {c}{payload.balance:,.2f}\n"
    if payload.equity:
        alert_msg += f"📊 Equity: {c}{payload.equity:,.2f}\n"
    if payload.message:
        alert_msg += f"\n💬 {payload.message}\n"

    # Generar imagen del termómetro
    image_buffer = generate_thermometer(
        drawdown_money=payload.drawdown_money,
        max_drawdown=payload.max_drawdown,
        currency=c,
        stagnation_days=payload.stagnation_days,
        stagnation_limit=payload.stagnation_limit,
        stagnation_trades=payload.stagnation_trades,
        system_name=payload.symbol or "Mi Sistema",
        symbol=payload.symbol,
        balance=payload.balance,
        equity=payload.equity,
    )

    # Intentar enviar a Telegram como FOTO
    if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
        try:
            bot = telegram.Bot(token=TELEGRAM_BOT_TOKEN)

            # Construir caption corto
            margin = payload.max_drawdown - payload.drawdown_money
            caption = (
                f"Alerta -- {payload.symbol or 'Sistema'}\n"
                f"DD: -{payload.drawdown_money:,.0f} / {payload.max_drawdown:,.0f}\n"
                f"Margen: {margin:,.0f}"
            )

            await bot.send_photo(
                chat_id=TELEGRAM_CHAT_ID,
                photo=image_buffer,
                caption=caption,
            )
            logger.info(f"Imagen enviada: DD={c}{payload.drawdown_money}")
            return {
                "status": "alert_sent",
                "drawdown_money": payload.drawdown_money,
                "max_drawdown": payload.max_drawdown,
                "currency": c,
                "telegram": True,
                "image": True
            }
        except Exception as e:
            logger.error(f"Error enviando a Telegram: {e}")
            return {
                "status": "alert_logged",
                "drawdown_money": payload.drawdown_money,
                "telegram": False,
                "error": str(e)
            }
    else:
        logger.warning("TELEGRAM_BOT_TOKEN o TELEGRAM_CHAT_ID no configurados")
        return {
            "status": "alert_logged",
            "drawdown_money": payload.drawdown_money,
            "max_drawdown": payload.max_drawdown,
            "currency": c,
            "telegram": False,
            "note": "Telegram no configurado — alerta solo registrada en logs"
        }


@api_router.get("/alert/preview")
async def preview_thermometer(
    drawdown_money: float = 800,
    max_drawdown: float = 1961,
    currency: str = "",
    stagnation_days: int = 12,
    stagnation_limit: int = 45,
    symbol: str = "Scalper EURUSD",
    balance: float = 10250,
    equity: float = 9450,
):
    """
    Preview del termómetro — abre esta URL en el navegador para ver la imagen.
    No requiere autenticación.

    Ejemplo: /api/alert/preview?drawdown_money=800&max_drawdown=1961
    """
    image_buffer = generate_thermometer(
        drawdown_money=drawdown_money,
        max_drawdown=max_drawdown,
        currency=currency,
        stagnation_days=stagnation_days,
        stagnation_limit=stagnation_limit,
        system_name=symbol,
        symbol=None,
        balance=balance,
        equity=equity,
    )
    return StreamingResponse(image_buffer, media_type="image/png")
