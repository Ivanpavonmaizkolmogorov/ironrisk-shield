import json
import urllib.request
import random
import time
import tkinter as tk
from tkinter import scrolledtext
import threading

WEBHOOK_URL = "http://localhost:8000/api/alert"
SECRET = "ironrisk_secure_token_2025"

def log_message(text_widget, message):
    text_widget.config(state=tk.NORMAL)
    text_widget.insert(tk.END, message + "\n")
    text_widget.see(tk.END)
    text_widget.config(state=tk.DISABLED)

def send_mock_telemetry(magic_number, balance, message, text_widget):
    payload = {
        "magic_number": str(magic_number),
        "balance": balance,
        "equity": balance - random.uniform(0, 50) if balance > 0 else 0,
        "drawdown_money": round(random.uniform(0, 200), 2),
        "stagnation_days": random.randint(0, 10),
        "message": message if message else None
    }

    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(WEBHOOK_URL, data=data)
    req.add_header('Content-Type', 'application/json')
    req.add_header('X-Webhook-Secret', SECRET)

    log_message(text_widget, f"  ➤ Magic {magic_number} | Balance: {balance} | DD: {payload['drawdown_money']}")
    
    try:
        with urllib.request.urlopen(req) as response:
            resp_text = response.read().decode('utf-8')
            resp_json = json.loads(resp_text)
            name = resp_json.get("friendly_name", "?")
            log_message(text_widget, f"    ✓ {response.status} → {name}")
    except Exception as e:
        log_message(text_widget, f"    ❌ Error: {e}")

def run_simulation(text_widget, button):
    button.config(state=tk.DISABLED, text="⏳ Simulando...")
    log_message(text_widget, "\n🚀 Simulación v2 (EA Tonto → Servidor Inteligente)")
    log_message(text_widget, "-"*55)
    
    try:
        send_mock_telemetry(1001, 15000, "", text_widget)
        time.sleep(0.3)
        send_mock_telemetry(1002, 0, "", text_widget)
        time.sleep(0.3)
        send_mock_telemetry(-1, 15000, "", text_widget)
        time.sleep(0.3)
        send_mock_telemetry(0, 8000, "INICIO", text_widget)
        
        log_message(text_widget, "-"*55)
        log_message(text_widget, "✅ ¡Terminado! Revisa Telegram.")
        log_message(text_widget, "   Bot 1002 (bal=0) NO debe aparecer en el menú.")
    except Exception as e:
        log_message(text_widget, f"❌ Error: {e}")
    finally:
        button.config(state=tk.NORMAL, text="🚀 Disparar Simulación")

def run_wipe(text_widget, button):
    button.config(state=tk.DISABLED, text="⏳ Limpiando...")
    log_message(text_widget, "\n🧹 Purgando base de datos...")
    try:
        import sys, os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from database.models import SessionLocal, TelemetryRecord, StrategyConfig
        db = SessionLocal()
        t_count = db.query(TelemetryRecord).delete()
        s_count = db.query(StrategyConfig).delete()
        db.commit()
        db.close()
        log_message(text_widget, f"   ✓ Eliminados {t_count} registros de telemetría y {s_count} configs.")
    except Exception as e:
        log_message(text_widget, f"   ❌ Error: {e}")
    finally:
        button.config(state=tk.NORMAL, text="🧹 Limpiar BBDD")

def start_thread(func, text_widget, button):
    threading.Thread(target=func, args=(text_widget, button), daemon=True).start()

def create_gui():
    root = tk.Tk()
    root.title("IronRisk - Simulador v2")
    root.geometry("680x500")
    root.configure(bg="#2d2d2d")
    
    frame = tk.Frame(root, padx=20, pady=20, bg="#2d2d2d")
    frame.pack(fill=tk.BOTH, expand=True)
    
    lbl = tk.Label(frame, text="🛡️ Simulador IronRisk v2", font=("Segoe UI", 16, "bold"), bg="#2d2d2d", fg="white")
    lbl.pack(pady=(0, 5))
    
    desc = tk.Label(frame, text="EA Tonto → Servidor Inteligente. Simula el arranque de MetaTrader.", wraplength=600, justify="center", bg="#2d2d2d", fg="#aaa")
    desc.pack(pady=(0, 15))
    
    text_area = scrolledtext.ScrolledText(frame, wrap=tk.WORD, height=14, state=tk.DISABLED, bg="#1e1e1e", fg="#00ff00", font=("Consolas", 10))
    text_area.pack(fill=tk.BOTH, expand=True, pady=(0, 15))
    
    btn_frame = tk.Frame(frame, bg="#2d2d2d")
    btn_frame.pack(fill=tk.X)
    
    btn_sim = tk.Button(btn_frame, text="🚀 Disparar Simulación", font=("Segoe UI", 11, "bold"), bg="#0066cc", fg="white", cursor="hand2", relief=tk.FLAT,
                        command=lambda: start_thread(run_simulation, text_area, btn_sim))
    btn_sim.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 5), ipady=6)
    
    btn_wipe = tk.Button(btn_frame, text="🧹 Limpiar BBDD", font=("Segoe UI", 11, "bold"), bg="#cc3300", fg="white", cursor="hand2", relief=tk.FLAT,
                         command=lambda: start_thread(run_wipe, text_area, btn_wipe))
    btn_wipe.pack(side=tk.RIGHT, expand=True, fill=tk.X, padx=(5, 0), ipady=6)
    
    root.lift()
    root.attributes('-topmost', True)
    root.after_idle(root.attributes, '-topmost', False)
    root.mainloop()

if __name__ == "__main__":
    create_gui()
