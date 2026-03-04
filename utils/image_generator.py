"""
IronRisk Shield — Generador de imagen termómetro de Drawdown.

Genera una imagen visual con barras de progreso para DD y Stagnation.
Usa Segoe UI Emoji para renderizar emojis nativos a color en Windows.
No usa símbolos de divisa — todo en unidades monetarias genéricas.
"""

import io
import os
from PIL import Image, ImageDraw, ImageFont
from typing import Optional


# --- Colores ---
BG_COLOR = (26, 37, 48)          # #1A2530
CARD_BG = (44, 62, 80)           # #2C3E50
BORDER = (52, 73, 94)            # #34495E
ACCENT = (52, 152, 219)          # #3498DB
WHITE = (255, 255, 255)
LIGHT_GRAY = (149, 165, 180)
DARK_GRAY = (60, 75, 90)

GREEN = (46, 204, 113)           # Bajo control
YELLOW = (241, 196, 15)          # Elevado
RED = (231, 76, 60)              # Crítico
ORANGE = (230, 126, 34)


def _get_color_for_ratio(ratio: float) -> tuple:
    """Devuelve color según el ratio (0.0 - 1.0)."""
    if ratio < 0.4:
        return GREEN
    elif ratio < 0.6:
        return YELLOW
    elif ratio < 0.8:
        return ORANGE
    else:
        return RED

def _draw_icon_text(draw, x, y, icon, text, font_icon, font_text, text_fill, spacing=10, y_icon_offset=-2):
    """Dibuja un emoji seguido de texto."""
    if icon and font_icon:
        draw.text((x, y + y_icon_offset), icon, font=font_icon, embedded_color=True)
        bbox_icon = draw.textbbox((0, 0), icon, font=font_icon)
        icon_w = bbox_icon[2] - bbox_icon[0]
        x_text = x + icon_w + spacing
    else:
        x_text = x
    
    draw.text((x_text, y), text, font=font_text, fill=text_fill)
    
    if icon and font_icon:
        bbox_text = draw.textbbox((0, 0), text, font=font_text)
        text_w = bbox_text[2] - bbox_text[0]
        return icon_w + spacing + text_w
    else:
        bbox = draw.textbbox((0, 0), text, font=font_text)
        return bbox[2] - bbox[0]

def _right_icon_text(draw, y, icon, text, font_icon, font_text, text_fill, right_margin=50, img_w=800, spacing=8, y_icon_offset=-2):
    """Dibuja emoji + texto alineado a la derecha."""
    # Calcular ancho total
    total_w = 0
    if icon and font_icon:
        bbox_icon = draw.textbbox((0, 0), icon, font=font_icon)
        total_w += (bbox_icon[2] - bbox_icon[0]) + spacing
    bbox_text = draw.textbbox((0, 0), text, font=font_text)
    total_w += (bbox_text[2] - bbox_text[0])
    
    x = img_w - right_margin - total_w
    _draw_icon_text(draw, x, y, icon, text, font_icon, font_text, text_fill, spacing, y_icon_offset)


def _right_text(draw, text, y, font, fill, right_margin=50, img_w=800):
    """Dibuja texto alineado a la derecha."""
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    draw.text((img_w - right_margin - tw, y), text, font=font, fill=fill)


def _center_text(draw, text, y, font, fill, x_start, x_end):
    """Dibuja texto centrado entre x_start y x_end."""
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    x = x_start + (x_end - x_start - tw) // 2
    draw.text((x, y), text, font=font, fill=fill)


def generate_thermometer(
    drawdown_money: float,
    max_drawdown: float,
    currency: str = "",
    stagnation_days: Optional[int] = None,
    stagnation_limit: Optional[int] = None,
    stagnation_trades: Optional[int] = None,
    system_name: str = "Sistema",
    symbol: Optional[str] = None,
    balance: Optional[float] = None,
    equity: Optional[float] = None,
) -> io.BytesIO:
    """
    Genera una imagen PNG con el termómetro de drawdown.
    Sin símbolos de divisa. Todo genérico en unidades.

    Returns:
        BytesIO con la imagen PNG lista para enviar por Telegram.
    """
    # --- Métricas ---
    dd_ratio = drawdown_money / max_drawdown if max_drawdown > 0 else 0
    margin = max_drawdown - drawdown_money
    has_stagnation = stagnation_days is not None and stagnation_limit is not None
    has_balance = balance is not None or equity is not None

    # --- Layout ---
    W = 800
    LEFT = 40
    RIGHT = W - 40
    BAR_X = LEFT
    BAR_W = RIGHT - LEFT

    # Calcular altura dinámica
    H = 380
    if has_balance:
        H += 28
    if has_stagnation:
        H += 145

    img = Image.new("RGB", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(img)

    # --- Fuentes ---
    try:
        font_title = ImageFont.truetype("arialbd.ttf", 26)
        font_big = ImageFont.truetype("arialbd.ttf", 32)
        font_normal = ImageFont.truetype("arial.ttf", 18)
        font_small = ImageFont.truetype("arial.ttf", 15)
        font_label = ImageFont.truetype("arialbd.ttf", 16)
    except OSError:
        font_title = ImageFont.load_default()
        font_big = font_title
        font_normal = font_title
        font_small = font_title
        font_label = font_title

    # --- Emoji Font ---
    font_emoji = None
    emoji_path = "C:/Windows/Fonts/seguiemj.ttf"
    if os.path.exists(emoji_path):
        try:
            font_emoji = ImageFont.truetype(emoji_path, 22)
            font_emoji_title = ImageFont.truetype(emoji_path, 26)
        except OSError:
            pass

    if not font_emoji:
        font_emoji = font_title
        font_emoji_title = font_title

    y = 20

    # ============================================================
    # HEADER
    # ============================================================
    header_h = 50
    draw.rounded_rectangle(
        (20, y, W - 20, y + header_h),
        radius=10, fill=CARD_BG, outline=BORDER
    )
    
    _draw_icon_text(draw, LEFT, y + 12, "🛡️", "IRONRISK SHIELD", font_emoji_title, font_title, ACCENT, spacing=12)

    # Status badge
    if dd_ratio >= 0.8:
        status_icon = "⚠️"
        status_text = "ALERTA CRITICA"
        status_color = RED
    elif dd_ratio >= 0.5:
        status_icon = "⚡"
        status_text = "DD ELEVADO"
        status_color = YELLOW
    else:
        status_icon = "✅"
        status_text = "DENTRO DEL PLAN"
        status_color = GREEN

    _right_icon_text(draw, y + 16, status_icon, status_text, font_emoji, font_label, status_color, right_margin=40)

    y += header_h + 12

    # ============================================================
    # SYSTEM INFO
    # ============================================================
    display_name = system_name
    if symbol and symbol != system_name:
        display_name += f"  |  {symbol}"

    _draw_icon_text(draw, LEFT, y, "📊", display_name, font_emoji, font_normal, WHITE)
    y += 30

    if has_balance:
        parts = []
        if balance is not None:
            parts.append(f"💰 Balance: {balance:,.2f}")
        if equity is not None:
            parts.append(f"📈 Equity: {equity:,.2f}")
        
        # Draw with emoji support
        if font_emoji:
             draw.text((LEFT, y), "   ".join(parts), font=font_emoji, fill=LIGHT_GRAY, embedded_color=True)
        else:
             fallback = "   ".join(parts).replace("💰", "").replace("📈", "").strip()
             draw.text((LEFT, y), fallback, font=font_small, fill=LIGHT_GRAY)
        
        y += 25

    y += 10

    # ============================================================
    # DRAWDOWN CARD
    # ============================================================
    dd_card_h = 165
    draw.rounded_rectangle(
        (20, y, W - 20, y + dd_card_h),
        radius=12, fill=CARD_BG, outline=BORDER
    )
    card_y = y
    y += 14

    # Title
    _draw_icon_text(draw, LEFT, y, "📉", "DRAWDOWN", font_emoji, font_label, WHITE, y_icon_offset=-4)

    # Margin info
    margin_color = GREEN if dd_ratio < 0.5 else YELLOW if dd_ratio < 0.8 else RED
    _right_text(draw, f"Margen: {margin:,.0f}", y, font_small, margin_color)

    y += 30

    # Progress bar
    bar_h = 32
    bar_color = _get_color_for_ratio(dd_ratio)

    # Bar background
    draw.rounded_rectangle(
        (BAR_X, y, BAR_X + BAR_W, y + bar_h),
        radius=7, fill=DARK_GRAY
    )

    # Bar fill
    fill_w = max(int(BAR_W * min(dd_ratio, 1.0)), 12)
    draw.rounded_rectangle(
        (BAR_X, y, BAR_X + fill_w, y + bar_h),
        radius=7, fill=bar_color
    )

    # Limit marker (red line)
    draw.rectangle(
        (BAR_X + BAR_W - 3, y - 4, BAR_X + BAR_W, y + bar_h + 4),
        fill=RED
    )

    y += bar_h + 10

    # DD value (big text) and limit
    dd_text = f"DD Actual: -{drawdown_money:,.0f}"
    draw.text((BAR_X, y), dd_text, font=font_big, fill=bar_color)

    limit_text = f"Limite: -{max_drawdown:,.0f}"
    _right_text(draw, limit_text, y + 6, font_normal, RED)

    y += 40

    # Scale
    draw.text((BAR_X, y), "0", font=font_small, fill=LIGHT_GRAY)
    _center_text(draw, f"-{max_drawdown / 2:,.0f}", y, font_small, LIGHT_GRAY, BAR_X, BAR_X + BAR_W)
    _right_text(draw, f"-{max_drawdown:,.0f}", y, font_small, LIGHT_GRAY)

    y = card_y + dd_card_h + 10

    # ============================================================
    # STAGNATION CARD
    # ============================================================
    if has_stagnation:
        stag_ratio = stagnation_days / stagnation_limit if stagnation_limit > 0 else 0
        stag_color = _get_color_for_ratio(stag_ratio)

        stag_card_h = 120
        draw.rounded_rectangle(
            (20, y, W - 20, y + stag_card_h),
            radius=12, fill=CARD_BG, outline=BORDER
        )
        card_y = y
        y += 14

        _draw_icon_text(draw, LEFT, y, "⏳", "STAGNATION", font_emoji, font_label, WHITE, y_icon_offset=-4)

        if stagnation_trades is not None:
            _right_text(draw, f"{stagnation_trades} trades sin progreso", y, font_small, LIGHT_GRAY)

        y += 28

        # Bar
        stag_bar_h = 24
        draw.rounded_rectangle(
            (BAR_X, y, BAR_X + BAR_W, y + stag_bar_h),
            radius=6, fill=DARK_GRAY
        )
        stag_fill = max(int(BAR_W * min(stag_ratio, 1.0)), 12)
        draw.rounded_rectangle(
            (BAR_X, y, BAR_X + stag_fill, y + stag_bar_h),
            radius=6, fill=stag_color
        )

        y += stag_bar_h + 8

        stag_text = f"{stagnation_days} dias de {stagnation_limit} max."
        draw.text((BAR_X, y), stag_text, font=font_normal, fill=stag_color)

        y = card_y + stag_card_h + 10

    # ============================================================
    # CALMING MESSAGE
    # ============================================================
    y += 2
    if dd_ratio >= 0.8:
        calm = f"DD en -{drawdown_money:,.0f} -- cerca del limite. Revisa tu cuenta."
        calm_color = RED
    elif dd_ratio >= 0.5:
        calm = "DD elevado pero dentro del plan. Sigue tu estrategia."
        calm_color = YELLOW
    else:
        calm = f"Respira. Tienes {margin:,.0f} de margen. No apagues el bot."
        calm_color = ACCENT

    draw.text((LEFT, y), calm, font=font_normal, fill=calm_color)

    # === Guardar ===
    buffer = io.BytesIO()
    img.save(buffer, format="PNG", quality=95)
    buffer.seek(0)
    return buffer

