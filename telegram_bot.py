import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters
from sqlalchemy import func

from core.config import TELEGRAM_BOT_TOKEN
from database.models import SessionLocal, TelemetryRecord, StrategyConfig
from utils.image_generator import generate_thermometer

logger = logging.getLogger("ironrisk_telegram")


# ═══════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════
def get_or_create_config(db, magic_number: str) -> StrategyConfig:
    config = db.query(StrategyConfig).filter(StrategyConfig.magic_number == magic_number).first()
    if not config:
        if magic_number == "-1":
            default_name = "Portfolio Algorítmico"
        elif magic_number == "0":
            default_name = "Operaciones manuales"
        else:
            default_name = f"Bot {magic_number}"
        config = StrategyConfig(magic_number=magic_number, friendly_name=default_name)
        db.add(config)
        db.commit()
        db.refresh(config)
    return config


def build_strategy_keyboard(db, callback_prefix: str):
    """Construye un teclado inline con las estrategias activas."""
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
    keyboard.append([InlineKeyboardButton("🔙 Volver al Menú", callback_data="main_menu")])
    for r in active_bots:
        if (not r.balance or float(r.balance) <= 0.0) and r.magic_number != "0" and r.magic_number != "-1":
            continue
        
        config = get_or_create_config(db, r.magic_number)
        name = config.friendly_name
        
        if r.magic_number == "-1":
            emoji = "🌍"
        elif r.magic_number == "0":
            emoji = "🖐️"
        else:
            emoji = "🤖"
        
        keyboard.append([InlineKeyboardButton(f"{emoji} {name}", callback_data=f'{callback_prefix}_{r.magic_number}')])
    return keyboard


# ═══════════════════════════════════════════
# Helper: registrar mensajes para limpieza
# ═══════════════════════════════════════════
def track_msg(context, message_id):
    """Registra el id de cada mensaje enviado para poder borrarlo con Limpiar Chat."""
    if "sent_messages" not in context.bot_data:
        context.bot_data["sent_messages"] = []
    context.bot_data["sent_messages"].append(message_id)


# ═══════════════════════════════════════════
# /start — Menú principal
# ═══════════════════════════════════════════
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("📊 Consultar Drawdown", callback_data="mode_consult")],
        [InlineKeyboardButton("⚙️ Configurar Estrategias", callback_data="mode_config")],
        [InlineKeyboardButton("🧹 Limpiar Chat", callback_data="clean_chat")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    msg = await update.message.reply_text(
        "🛡️ *IronRisk Shield*\n\nSelecciona qué quieres hacer:",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )
    try:
        await context.bot.pin_chat_message(chat_id=update.message.chat_id, message_id=msg.message_id)
    except Exception:
        pass


# ═══════════════════════════════════════════
# Callbacks
# ═══════════════════════════════════════════
async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    
    # — Menú principal
    if data == "main_menu":
        keyboard = [
            [InlineKeyboardButton("📊 Consultar Drawdown", callback_data="mode_consult")],
            [InlineKeyboardButton("⚙️ Configurar Estrategias", callback_data="mode_config")],
            [InlineKeyboardButton("🧹 Limpiar Chat", callback_data="clean_chat")]
        ]
        await query.edit_message_text(
            "🛡️ *IronRisk Shield*\n\nSelecciona qué quieres hacer:",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
        return

    # — Limpiar Chat
    if data == "clean_chat":
        chat_id = query.message.chat_id
        menu_msg_id = query.message.message_id
        to_delete = context.bot_data.get("sent_messages", [])
        deleted = 0
        for msg_id in to_delete:
            if msg_id == menu_msg_id:
                continue  # No borrar el menú anclado
            try:
                await context.bot.delete_message(chat_id=chat_id, message_id=msg_id)
                deleted += 1
            except Exception:
                pass
        context.bot_data["sent_messages"] = []
        # También limpiar las referencias de fotos guardadas por estrategia
        for key in list(context.bot_data.keys()):
            if key.startswith("last_photo_"):
                context.bot_data.pop(key)
        await query.answer(f"✅ Chat limpiado ({deleted} mensajes eliminados)", show_alert=False)
        return

    # — Modo Consultar: lista de bots
    if data == "mode_consult":
        db = SessionLocal()
        try:
            keyboard = build_strategy_keyboard(db, "status")
            await query.edit_message_text(
                "📊 *Consultar Drawdown*\n\nSelecciona una estrategia:",
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode="Markdown"
            )
        finally:
            db.close()
        return

    # — Modo Configurar: lista de bots
    if data == "mode_config":
        db = SessionLocal()
        try:
            keyboard = build_strategy_keyboard(db, "config")
            await query.edit_message_text(
                "⚙️ *Configurar Estrategias*\n\nSelecciona una estrategia para editar:",
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode="Markdown"
            )
        finally:
            db.close()
        return

    # — Consultar una estrategia concreta → Envía imagen
    if data.startswith("status_"):
        magic_str = data.replace("status_", "")
        await send_status_image(query, context, magic_str)
        return

    # — Configurar una estrategia concreta → Muestra parámetros
    if data.startswith("config_"):
        magic_str = data.replace("config_", "")
        await show_config_panel(query, context, magic_str)
        return

    # — Botones de edición de campo
    if data.startswith("edit_"):
        parts = data.split("_", 2)  # edit_<field>_<magic>
        if len(parts) == 3:
            field = parts[1]
            magic_str = parts[2]
            context.user_data["editing_field"] = field
            context.user_data["editing_magic"] = magic_str
            
            field_labels = {
                "name": "✅ Nombre amigable",
                "maxdd": "📉 Max Drawdown ($)",
                "ddmult": "🔢 Multiplicador DD",
                "staglimit": "⏳ Stagnation Límite (días)",
                "stagmult": "🔢 Multiplicador Stagnation"
            }
            label = field_labels.get(field, field)
            
            await query.edit_message_text(
                f"✏️ *Editando: {label}*\n\nEscribe el nuevo valor y envía el mensaje:",
                parse_mode="Markdown"
            )
        return


# ═══════════════════════════════════════════
# Enviar imagen termómetro (Consultar)
# ═══════════════════════════════════════════
async def send_status_image(query, context, magic_str):
    db = SessionLocal()
    try:
        record = db.query(TelemetryRecord).filter(
            TelemetryRecord.magic_number == magic_str
        ).order_by(TelemetryRecord.timestamp.desc()).first()
        
        if not record:
            await context.bot.send_message(chat_id=query.message.chat_id, text="⚠️ No hay datos para esta estrategia.")
            return
        
        config = get_or_create_config(db, magic_str)
        
        # Borrar la foto anterior de esta estrategia si existe
        prev_key = f"last_photo_{magic_str}"
        prev_msg_id = context.bot_data.get(prev_key)
        if prev_msg_id:
            try:
                await context.bot.delete_message(chat_id=query.message.chat_id, message_id=prev_msg_id)
            except Exception:
                pass  # Si expiró o ya fue borrada, ignoramos
        
        loading_msg = await context.bot.send_message(chat_id=query.message.chat_id, text="⏳ Generando reporte...")
        
        image_buffer = generate_thermometer(
            drawdown_money=record.drawdown_money or 0,
            max_drawdown=config.max_drawdown,
            dd_multiplier=config.dd_multiplier,
            currency="",
            stagnation_days=record.stagnation_days,
            stagnation_limit=config.stagnation_limit,
            stag_multiplier=config.stag_multiplier,
            stagnation_trades=None,
            system_name=config.friendly_name,
            symbol="All",
            balance=record.balance,
            equity=record.equity,
        )
        
        effective_max_dd = config.max_drawdown * config.dd_multiplier
        margin = max(0.0, float(effective_max_dd - (record.drawdown_money or 0)))
        caption = (
            f"📊 {config.friendly_name}\n"
            f"DD: {record.drawdown_money or 0:,.2f} / {effective_max_dd:,.2f}\n"
            f"Margen: {margin:,.2f}"
        )
        
        photo_msg = await context.bot.send_photo(
            chat_id=query.message.chat_id,
            photo=image_buffer,
            caption=caption
        )
        
        # Registrar la foto para Limpiar Chat y para reemplazo en la próxima consulta
        track_msg(context, photo_msg.message_id)
        context.bot_data[prev_key] = photo_msg.message_id
        
        try:
            await context.bot.delete_message(chat_id=query.message.chat_id, message_id=loading_msg.message_id)
        except Exception:
            pass
    except Exception as e:
        logger.error(f"Error generando reporte: {e}")
        await context.bot.send_message(chat_id=query.message.chat_id, text="⚠️ Error al generar la imagen.")
    finally:
        db.close()


# ═══════════════════════════════════════════
# Panel de configuración (Configurar)
# ═══════════════════════════════════════════
async def show_config_panel(query, context, magic_str):
    db = SessionLocal()
    try:
        config = get_or_create_config(db, magic_str)
        effective_dd = config.max_drawdown * config.dd_multiplier
        effective_stag = config.stagnation_limit * config.stag_multiplier
        
        text = (
            f"⚙️ *Configuración de {config.friendly_name}*\n"
            f"_(Magic: {magic_str})_\n\n"
            f"📝 Nombre: `{config.friendly_name}`\n"
            f"📉 Max DD: `{config.max_drawdown:,.2f}` (Efectivo: {effective_dd:,.2f})\n"
            f"🔢 Multi DD: `{config.dd_multiplier}x`\n"
            f"⏳ Stagnation: `{config.stagnation_limit}` días (Efectivo: {effective_stag:,.0f})\n"
            f"🔢 Multi Stag: `{config.stag_multiplier}x`\n"
        )
        
        keyboard = [
            [
                InlineKeyboardButton("✅ Editar Nombre", callback_data=f"edit_name_{magic_str}"),
                InlineKeyboardButton("📉 Max Drawdown", callback_data=f"edit_maxdd_{magic_str}")
            ],
            [
                InlineKeyboardButton("🔢 Multiplicador DD", callback_data=f"edit_ddmult_{magic_str}"),
                InlineKeyboardButton("⏳ Stagnation Días", callback_data=f"edit_staglimit_{magic_str}")
            ],
            [
                InlineKeyboardButton("🔢 Multiplicador Stagnation", callback_data=f"edit_stagmult_{magic_str}"),
            ],
            [InlineKeyboardButton("🔙 Volver", callback_data="mode_config")]
        ]
        
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    finally:
        db.close()


# ═══════════════════════════════════════════
# Handler para texto libre (edición de campo)
# ═══════════════════════════════════════════
async def handle_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Captura el texto que el usuario escribe después de pulsar un botón de edición."""
    field = context.user_data.get("editing_field")
    magic_str = context.user_data.get("editing_magic")
    
    if not field or not magic_str:
        return  # No estamos en modo edición, ignorar
    
    new_value = update.message.text.strip()
    
    db = SessionLocal()
    try:
        config = get_or_create_config(db, magic_str)
        
        if field == "name":
            config.friendly_name = new_value
            display = f"📝 Nombre → `{new_value}`"
        elif field == "maxdd":
            config.max_drawdown = float(new_value.replace(",", "").replace("$", ""))
            display = f"📉 Max DD → `{config.max_drawdown:,.2f}`"
        elif field == "ddmult":
            config.dd_multiplier = float(new_value.replace("x", ""))
            display = f"🔢 Multi DD → `{config.dd_multiplier}x`"
        elif field == "staglimit":
            config.stagnation_limit = int(new_value)
            display = f"⏳ Stagnation → `{config.stagnation_limit}` días"
        elif field == "stagmult":
            config.stag_multiplier = float(new_value.replace("x", ""))
            display = f"🔢 Multi Stag → `{config.stag_multiplier}x`"
        else:
            display = "Campo desconocido"
        
        db.commit()
        
        # Limpiar estado de edición
        context.user_data.pop("editing_field", None)
        context.user_data.pop("editing_magic", None)
        
        keyboard = [[InlineKeyboardButton("🔙 Volver a Configuración", callback_data=f"config_{magic_str}")]]
        reply_msg = await update.message.reply_text(
            f"✅ *Actualizado correctamente*\n\n{display}",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
        track_msg(context, reply_msg.message_id)
        # También registrar el mensaje del usuario que escribió el valor
        track_msg(context, update.message.message_id)

    except ValueError:
        await update.message.reply_text("⚠️ Valor no válido. Introduce un número correcto.")
    except Exception as e:
        logger.error(f"Error actualizando config: {e}")
        await update.message.reply_text("⚠️ Error al guardar. Inténtalo de nuevo.")
    finally:
        db.close()


# ═══════════════════════════════════════════
# App Builder
# ═══════════════════════════════════════════
def get_telegram_app():
    if not TELEGRAM_BOT_TOKEN:
        return None
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_input))
    return app

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    app = get_telegram_app()
    if app:
        logger.info("Iniciando Telegram Polling Bot...")
        app.run_polling()
    else:
        logger.error("No se ha configurado TELEGRAM_BOT_TOKEN.")
