# 🛡️ IronRisk Shield

**Micro-SaaS** — Backend para Bot de Telegram con webhooks de MetaTrader.

## 📁 Estructura del Proyecto

```
ironrisk-shield/
├── bot/                  # Lógica del Bot de Telegram
│   ├── __init__.py
│   ├── handlers.py       # Handlers de comandos y mensajes
│   └── bot.py            # Inicialización del bot
├── webhooks/             # Endpoints para recibir webhooks de MetaTrader
│   ├── __init__.py
│   └── routes.py         # Rutas FastAPI
├── core/                 # Configuración y utilidades compartidas
│   ├── __init__.py
│   └── config.py         # Variables de entorno y configuración
├── landing/              # Landing page (HTML/CSS/JS)
│   ├── index.html
│   ├── style.css
│   └── script.js
├── main.py               # Punto de entrada de la aplicación
├── requirements.txt
├── .env.example
└── .gitignore
```

## 🚀 Setup

```bash
# Crear y activar entorno virtual
python -m venv venv
.\venv\Scripts\activate    # Windows

# Instalar dependencias
pip install -r requirements.txt

# Configurar variables de entorno
copy .env.example .env
# Editar .env con tus credenciales

# Ejecutar
python main.py
```

## ⚙️ Configuración

Copia `.env.example` a `.env` y rellena las variables:

- `TELEGRAM_BOT_TOKEN` — Token del bot de Telegram (obtenido de @BotFather)
- `WEBHOOK_SECRET` — Secreto para validar webhooks entrantes

## 📜 Licencia

Proyecto privado — Todos los derechos reservados.
