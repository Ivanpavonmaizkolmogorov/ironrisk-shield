import logging
from fastapi import APIRouter, Request, HTTPException, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import Optional
import telegram
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from core.config import WEBHOOK_SECRET, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
from utils.image_generator import generate_thermometer
from database.models import SessionLocal, TelemetryRecord, StrategyConfig
from sqlalchemy.orm import Session
from sqlalchemy import func

logger = logging.getLogger("ironrisk")

router = APIRouter(prefix="/webhooks", tags=["webhooks"])
api_router = APIRouter(prefix="/api", tags=["api"])


class AlertPayload(BaseModel):
    """Payload simplificado: solo datos crudos del EA sensor."""
    magic_number: str = Field("0")
    balance: Optional[float] = Field(None)
    equity: Optional[float] = Field(None)
    drawdown_money: float = Field(0.0)
    stagnation_days: Optional[int] = Field(None)
    message: Optional[str] = Field(None)


@router.post("/metatrader")
async def metatrader_webhook(request: Request):
    secret = request.headers.get("X-Webhook-Secret", "")
    if secret != WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Invalid webhook secret")
    payload = await request.json()
    return {"status": "received", "payload": payload}


@router.get("/health")
async def health_check():
    return {"status": "ok", "service": "ironrisk-shield"}


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_or_create_config(db: Session, magic_number: str) -> StrategyConfig:
    """Busca la config del usuario para este magic. Si no existe, la crea con defaults."""
    config = db.query(StrategyConfig).filter(StrategyConfig.magic_number == magic_number).first()
    if not config:
        # Auto-crear config con valores por defecto y nombre genérico
        if magic_number == "-1":
            default_name = "Portfolio Algorítmico"
        elif magic_number == "0":
            default_name = "Operaciones manuales"
        else:
            default_name = f"Bot {magic_number}"
        
        config = StrategyConfig(
            magic_number=magic_number,
            friendly_name=default_name,
            max_drawdown=2000.0,
            dd_multiplier=1.0,
            stagnation_limit=45,
            stag_multiplier=1.0
        )
        db.add(config)
        db.commit()
        db.refresh(config)
    return config


def build_keyboard_from_db(db: Session):
    """Construye el teclado inline de Telegram con las estrategias activas filtradas."""
    latest_subq = db.query(
        TelemetryRecord.magic_number,
        func.max(TelemetryRecord.timestamp).label('max_time')
    ).group_by(TelemetryRecord.magic_number).subquery()
    
    active_bots = db.query(TelemetryRecord).join(
        latest_subq,
        (TelemetryRecord.magic_number == latest_subq.c.magic_number) &
        (TelemetryRecord.timestamp == latest_subq.c.max_time)
    ).all()
    
    keyboard = []
    for r in active_bots:
        if (not r.balance or float(r.balance) <= 0.0) and r.magic_number != "0" and r.magic_number != "-1":
            continue
        
        config = get_or_create_config(db, r.magic_number)
        name = config.friendly_name
        
        if r.magic_number == "-1":
            label = f"🌍 {name}"
        elif r.magic_number == "0":
            label = f"🖐️ {name}"
        else:
            label = f"🤖 {name}"
        keyboard.append([InlineKeyboardButton(label, callback_data=f'status_{r.magic_number}')])
    
    return keyboard


@api_router.post("/alert")
async def drawdown_alert(request: Request, payload: AlertPayload, db: Session = Depends(get_db)):
    """Recibe datos crudos del EA sensor. El servidor aplica la config del usuario."""
    secret = request.headers.get("X-Webhook-Secret", "")
    if secret != WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Invalid webhook secret")

    # Obtener la configuración del usuario para esta estrategia
    config = get_or_create_config(db, payload.magic_number)
    
    effective_max_dd = config.max_drawdown * config.dd_multiplier
    dd_ratio = payload.drawdown_money / effective_max_dd if effective_max_dd > 0 else 0

    if dd_ratio >= 0.8:
        severity = "🔴"
        dd_status = "CRÍTICO"
    elif dd_ratio >= 0.5:
        severity = "🟡"
        dd_status = "ELEVADO"
    else:
        severity = "🟢"
        dd_status = "BAJO CONTROL"

    # --- GESTIÓN DE TELEGRAM ---
    is_startup = False
    is_critical = dd_ratio >= 0.8
    msg_upper = (payload.message or "").upper()
    
    if "INICIO" in msg_upper:
        is_startup = True

    response_status = "telemetry_saved"
    telegram_sent = False

    if is_critical:
        if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
            try:
                bot = telegram.Bot(token=TELEGRAM_BOT_TOKEN)
                margin = max(0.0, float(effective_max_dd - payload.drawdown_money))
                
                image_buffer = generate_thermometer(
                    drawdown_money=payload.drawdown_money,
                    max_drawdown=config.max_drawdown,
                    dd_multiplier=config.dd_multiplier,
                    currency="",
                    stagnation_days=payload.stagnation_days,
                    stagnation_limit=config.stagnation_limit,
                    stag_multiplier=config.stag_multiplier,
                    stagnation_trades=None,
                    system_name=config.friendly_name,
                    symbol="All",
                    balance=payload.balance,
                    equity=payload.equity,
                )
                
                caption = (
                    f"🔴 ALERTA CRÍTICA: {config.friendly_name}\n"
                    f"DD: -{payload.drawdown_money:,.2f} / {effective_max_dd:,.2f}\n"
                    f"Margen: {margin:,.2f}"
                )
                await bot.send_photo(chat_id=TELEGRAM_CHAT_ID, photo=image_buffer, caption=caption)
                telegram_sent = True
                response_status = "critical_alert_sent"
            except Exception as e:
                logger.error(f"Error enviando alerta crítica: {e}")

    elif is_startup:
        if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
            try:
                bot = telegram.Bot(token=TELEGRAM_BOT_TOKEN)
                
                # Menú de arranque: solo los 2 modos — limpio y sin spam de bots
                keyboard = [
                    [InlineKeyboardButton("📊 Consultar Riesgo", callback_data="mode_consult")],
                    [InlineKeyboardButton("⚙️ Configurar Estrategias", callback_data="mode_config")],
                    [InlineKeyboardButton("🧹 Limpiar Chat", callback_data="clean_chat")]
                ]
                
                reply_markup = InlineKeyboardMarkup(keyboard)
                msg = await bot.send_message(
                    chat_id=TELEGRAM_CHAT_ID,
                    text=f"🛡️ *IronRisk Shield Activo*\n\nConexión de MetaTrader detectada.\nSelecciona un modo:",
                    reply_markup=reply_markup,
                    parse_mode="Markdown"
                )
                try:
                    await bot.pin_chat_message(chat_id=TELEGRAM_CHAT_ID, message_id=msg.message_id)
                except Exception:
                    pass
                telegram_sent = True
                response_status = "startup_menu_sent"
            except Exception as e:
                logger.error(f"Error enviando menú de inicio: {e}")

    # --- GUARDAR TELEMETRÍA ---
    record = TelemetryRecord(
        magic_number=payload.magic_number,
        system_name=config.friendly_name,
        symbol="All",
        balance=payload.balance,
        equity=payload.equity,
        drawdown_money=payload.drawdown_money,
        stagnation_days=payload.stagnation_days,
        message=payload.message
    )
    db.add(record)
    db.commit()

    return {
        "status": response_status,
        "telegram_sent": telegram_sent,
        "magic": payload.magic_number,
        "friendly_name": config.friendly_name
    }
