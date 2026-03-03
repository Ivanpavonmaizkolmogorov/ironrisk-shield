from fastapi import APIRouter, Request, HTTPException

from core.config import WEBHOOK_SECRET

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/metatrader")
async def metatrader_webhook(request: Request):
    """Recibe webhooks desde MetaTrader."""
    # Validar secreto
    secret = request.headers.get("X-Webhook-Secret", "")
    if secret != WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Invalid webhook secret")

    payload = await request.json()

    # TODO: Procesar la señal de MetaTrader
    # Ejemplo: { "action": "BUY", "symbol": "EURUSD", "lot": 0.01 }

    return {"status": "received", "payload": payload}


@router.get("/health")
async def health_check():
    """Endpoint de salud del servicio."""
    return {"status": "ok", "service": "ironrisk-shield"}
