import json
import urllib.request
import random
import time

WEBHOOK_URL = "http://localhost:8000/api/alert"
SECRET = "ironrisk_secure_token_2025"

def send_mock_telemetry(magic_number, system_name, balance, message=""):
    payload = {
        "magic_number": str(magic_number),
        "system_name": system_name,
        "drawdown_money": random.uniform(0, 100),
        "max_drawdown": 2000.0,
        "dd_multiplier": 1.0,
        "stagnation_days": random.randint(0, 10),
        "stagnation_limit": 45,
        "stag_multiplier": 1.0,
        "symbol": "All",
        "balance": balance,
        "equity": balance - random.uniform(0, 100) if balance > 0 else 0,
        "message": message if message else None
    }

    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(WEBHOOK_URL, data=data)
    req.add_header('Content-Type', 'application/json')
    req.add_header('X-Webhook-Secret', SECRET)

    print(f"Enviando MOCK telemetry para {system_name} (Magic {magic_number})...")
    
    try:
        with urllib.request.urlopen(req) as response:
            print(f"Status: {response.status}, Response: {response.read().decode('utf-8')}")
    except Exception as e:
        print(f"Error conectando a {WEBHOOK_URL}: {e}")

if __name__ == "__main__":
    print("🚀 Iniciando Simulación Rápida de MQL5 (Sin MetaTrader)...")
    
    # 1. Enviar telemetría silenciosa primero para poblar la BBDD del backend
    #    Simulamos que el EA ha descubierto varios bots históricamente.
    send_mock_telemetry(1001, "Mi Sistema (Magic 1001)", 15000)
    time.sleep(0.5)
    
    send_mock_telemetry(1002, "Mi Sistema (Magic 1002)", 0) # Bot fantasma (Balance 0), NO debería salir en el menú
    time.sleep(0.5)
    
    send_mock_telemetry(-1, "Mi Sistema (Portfolio Algorítmico)", 15000) # El Portfolio sí tiene dinero
    time.sleep(0.5)
    
    # 2. El último envío simulado es la Operativa Manual (0), que es el ÚNICO que lleva el mensaje de INICIO
    #    para provocar que Telegram envíe un ÚNICO MENÚ, que recogerá a todos los de arriba.
    send_mock_telemetry(0, "Mi Sistema (Operaciones manuales)", 15000, message="Mensaje de INICIO IronRisk Shield.")
    
    print("✅ Simulación terminada. Revisa tu Telegram, debería haber UN SOLO menú.")
    print("El Bot '1002' no debería aparecer porque su balance era 0.")
