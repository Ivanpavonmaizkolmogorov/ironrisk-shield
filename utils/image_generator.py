"""
IronRisk Shield — Generador de imagen termómetro de Drawdown (UI Premium).

Genera una imagen visual con barras de progreso para DD y Stagnation.
Diseño basado en sliders tipo "píldora" con gradientes fluidos.
"""

import io
import os
from PIL import Image, ImageDraw, ImageFont, ImageChops
from typing import Optional


# --- Colores ---
BG_COLOR = (26, 37, 48)          # Fondo oscuro
CARD_BG = (35, 48, 62)           # Tarjeta
BORDER = (52, 73, 94)            
ACCENT = (52, 152, 219)          
TEXT_MAIN = (235, 240, 245)
TEXT_DIM = (160, 175, 190)
WHITE = (255, 255, 255)
LIGHT_GRAY = (149, 165, 180)
DARK_GRAY = (60, 75, 90)

GREEN = (46, 204, 113)
YELLOW = (241, 196, 15)
RED = (231, 76, 60)
ORANGE = (230, 126, 34)


def _get_color_for_ratio(ratio: float) -> tuple:
    if ratio < 0.4:
        return GREEN
    elif ratio < 0.7:
        return YELLOW
    elif ratio < 0.9:
        return ORANGE
    else:
        return RED

def _draw_icon_text(draw, x, y, icon, text, font_icon, font_text, text_fill, spacing=10, y_icon_offset=-2):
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
        return icon_w + spacing + (bbox_text[2] - bbox_text[0])
    else:
        bbox = draw.textbbox((0, 0), text, font=font_text)
        return bbox[2] - bbox[0]

def _align_right(draw, text, x_end, y, font, fill):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    x_start = x_end - tw
    draw.text((x_start, y), text, font=font, fill=fill)
    return x_start

def _draw_slider_pill(img, x, y, width, height, ratio, current_val_text, limit_val_text, font_small, font_bold, limit_top_text=""):
    """Dibuja la barra estilo píldora con gradiente, borde y slider."""
    draw = ImageDraw.Draw(img)
    
    # 1. Crear máscara de la píldora base
    mask = Image.new("L", (width, height), 0)
    draw_mask = ImageDraw.Draw(mask)
    draw_mask.rounded_rectangle((0, 0, width, height), radius=height//2, fill=255)
    
    # 2. Crear gradiente (Verde -> Amarillo -> Rojo)
    gradient = Image.new("RGBA", (width, height), (0,0,0,0))
    draw_grad = ImageDraw.Draw(gradient)
    
    for i in range(width):
        r = i / width
        if r < 0.5:
            rt = r * 2
            c = (int(46 + (241-46)*rt), int(204 + (196-204)*rt), int(113 + (15-113)*rt), 255)
        else:
            rt = (r - 0.5) * 2
            c = (int(241 + (231-241)*rt), int(196 + (76-196)*rt), int(15 + (60-15)*rt), 255)
        draw_grad.line([(i, 0), (i, height)], fill=c)
        
    # 3. Crear máscara de llenado (hasta donde llega el DD)
    fill_w = max(int(width * min(ratio, 1.0)), height)
    fill_mask = Image.new("L", (width, height), 0)
    draw_fill_mask = ImageDraw.Draw(fill_mask)
    draw_fill_mask.rounded_rectangle((0, 0, fill_w, height), radius=height//2, fill=255)
    
    # 4. Combinar máscaras y pegar
    final_mask = ImageChops.darker(mask, fill_mask)
    img.paste(gradient, (x, y), final_mask)
    
    # 5. Dibujar borde de contorno
    # Fondo oscuro para la parte vacía
    draw_hollow = ImageDraw.Draw(img)
    draw_hollow.rounded_rectangle((x, y, x + width, y + height), radius=height//2, outline=(100, 115, 130), width=4)
    
    # 6. Dibujar Limit Marker (Rojo)
    limit_x = x + width - height//2
    draw_hollow.line([(limit_x, y - 10), (limit_x, y + height + 10)], fill=RED, width=4)
    draw_hollow.ellipse((limit_x - 5, y - 15, limit_x + 5, y - 5), fill=RED)
    draw_hollow.ellipse((limit_x - 5, y + height + 5, limit_x + 5, y + height + 15), fill=RED)
    
    # Textos de Límite (Alineados a la derecha del marcador)
    if limit_top_text:
        _align_right(draw_hollow, limit_top_text, limit_x + 10, y - 55, font_small, TEXT_DIM)
        
    _align_right(draw_hollow, f"Límite: {limit_val_text}", limit_x + 10, y - 35, font_small, RED)
    
    limit_text_clean = str(limit_val_text).replace("-", "")
    lim_start_x = _align_right(draw_hollow, limit_text_clean, limit_x + 10, y + height + 20, font_small, TEXT_MAIN)

    # 7. Dibujar Handle (Gris claro)
    handle_x = x + fill_w - height//2
    if handle_x > limit_x - 10:  # Evitar que se superpongan visualmente demasiado
        handle_x = limit_x - 10
        
    handle_color = (200, 210, 220)
    draw_hollow.line([(handle_x, y - 10), (handle_x, y + height + 10)], fill=handle_color, width=4)
    draw_hollow.ellipse((handle_x - 5, y - 15, handle_x + 5, y - 5), fill=handle_color)
    draw_hollow.ellipse((handle_x - 5, y + height + 5, handle_x + 5, y + height + 15), fill=handle_color)
    
    # Textos de Current (Debajo y Centrado - Dinámico para evitar overlap)
    bbox = draw_hollow.textbbox((0, 0), current_val_text, font=font_bold)
    tw = bbox[2] - bbox[0]
    
    text_x = handle_x - tw // 2
    
    # Evitar overlap con el límite derecho
    if text_x + tw > lim_start_x - 15:
        text_x = lim_start_x - 15 - tw
        
    # Evitar overlap con cero (y dejar margen)
    if text_x < x + 40:
        text_x = x + 40
        
    draw_hollow.text((text_x, y + height + 18), current_val_text, font=font_bold, fill=TEXT_MAIN)
    
    # Escala Cero
    draw_hollow.text((x + 15, y + height + 20), "0", font=font_small, fill=TEXT_MAIN)


def generate_thermometer(
    drawdown_money: float,
    max_drawdown: float,
    dd_multiplier: float = 1.0,
    currency: str = "",
    stagnation_days: Optional[int] = None,
    stagnation_limit: Optional[int] = None,
    stag_multiplier: float = 1.0,
    stagnation_trades: Optional[int] = None,
    system_name: str = "Sistema",
    symbol: Optional[str] = None,
    balance: Optional[float] = None,
    equity: Optional[float] = None,
) -> io.BytesIO:
    """ Generador premium de termómetros de riesgo. """
    
    effective_max_drawdown = max_drawdown * dd_multiplier
    dd_ratio = drawdown_money / effective_max_drawdown if effective_max_drawdown > 0 else 0
    margin = effective_max_drawdown - drawdown_money
    has_stag = False
    
    if stagnation_days is not None and stagnation_limit is not None and stagnation_limit > 0:
        has_stag = True

    W = 850
    LEFT = 50
    RIGHT = W - 50
    BAR_W = RIGHT - LEFT

    # Calcular altura dinámica
    H = 555
    if has_stag: H += 130
    if balance is not None: H += 40

    img = Image.new("RGB", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(img)

    # Fuentes
    try:
        font_xxl = ImageFont.truetype("arialbd.ttf", 40)
        font_big = ImageFont.truetype("arialbd.ttf", 32)
        font_title = ImageFont.truetype("arialbd.ttf", 26)
        font_normal = ImageFont.truetype("arial.ttf", 24)
        font_bold = ImageFont.truetype("arialbd.ttf", 22)
        font_small = ImageFont.truetype("arial.ttf", 20)
    except OSError:
        font_xxl = font_big = font_title = font_normal = font_bold = font_small = ImageFont.load_default()

    font_emoji = None
    emoji_path = "C:/Windows/Fonts/seguiemj.ttf"
    if os.path.exists(emoji_path):
        try:
             font_emoji = ImageFont.truetype(emoji_path, 34)
             font_emoji_small = ImageFont.truetype(emoji_path, 26)
        except OSError: pass
    if not font_emoji:
        font_emoji = font_emoji_small = font_title

    y = 30

    # 1. Header (Logo / Nombre)
    draw.rounded_rectangle((20, 20, W-20, H-20), radius=16, fill=CARD_BG, outline=BORDER, width=2)
    
    _draw_icon_text(draw, LEFT, y, "🛡️", "IronRisk Shield_bot", font_emoji, font_big, TEXT_MAIN, spacing=15, y_icon_offset=-4)
    y += 45
    
    _draw_icon_text(draw, LEFT, y, "📊", "Alerta de Monitorización", font_emoji_small, font_title, TEXT_MAIN, spacing=15)
    y += 50
    
    # 2. System Name
    draw.text((LEFT, y), system_name, font=font_big, fill=TEXT_MAIN)
    y += 50

    if balance is not None:
        draw.text((LEFT, y), f"Balance: {balance:,.2f}   Equity: {equity:,.2f}" if equity else f"Balance: {balance:,.2f}", font=font_normal, fill=TEXT_DIM)
        y += 40

    y += 30

    # 3. DRAWDOWN SLIDER
    current_val_txt = f"DD Actual: -{drawdown_money:,.2f}"
    limit_val_txt = f"-{effective_max_drawdown:,.2f}"
    limit_top_txt = f"Base {max_drawdown:,.2f} x {dd_multiplier:g}" if dd_multiplier != 1.0 else ""
    
    _draw_slider_pill(img, LEFT, y, BAR_W, 36, dd_ratio, current_val_txt, limit_val_txt, font_small, font_bold, limit_top_text=limit_top_txt)
    y += 100

    # 4. STAGNATION SLIDER (Opcional)
    if has_stag and stagnation_days is not None and stagnation_limit is not None:
        y += 30
        effective_stag_limit = stagnation_limit * stag_multiplier
        stag_ratio = stagnation_days / effective_stag_limit if effective_stag_limit > 0 else 0
        current_stag_txt = f"Actual: {stagnation_days} días"
        limit_stag_txt = f"{effective_stag_limit:g} días"
        limit_stag_top = f"Base {stagnation_limit} x {stag_multiplier:g}" if stag_multiplier != 1.0 else ""
        
        _draw_slider_pill(img, LEFT, y, BAR_W, 36, stag_ratio, current_stag_txt, limit_stag_txt, font_small, font_bold, limit_top_text=limit_stag_top)
        y += 100

    y += 20

    # 5. MARGEN TEXTO
    draw.text((LEFT, y), f"Margen disponible: {margin:,.2f}", font=font_big, fill=TEXT_MAIN)
    y += 50

    # 6. MENSAJE FINAL
    if dd_ratio >= 0.8:
        calm = f"¡Alerta! Tu límite efectivo de {effective_max_drawdown:,.2f} está en riesgo.\nRevisa tu cuenta inmediatamente."
        calm_color = RED
        badge_icon = "⚠️"
        badge_text = "ALERTA CRÍTICA"
        badge_bg = (200, 50, 50)
    elif dd_ratio >= 0.5:
        calm = f"Precaución. Aún tienes {margin:,.2f} de margen,\npero el Drawdown es elevado."
        calm_color = YELLOW
        badge_icon = "⚡"
        badge_text = "DD ELEVADO"
        badge_bg = (200, 150, 0)
    else:
        calm = f"Respira. Aún tienes {margin:,.2f} de margen antes\nde alcanzar tu límite histórico."
        calm_color = ACCENT
        badge_icon = "✅"
        badge_text = "DENTRO DEL PLAN"
        badge_bg = (30, 120, 60)

    # Soporte multilinea
    for line in calm.split('\n'):
        draw.text((LEFT, y), line, font=font_title, fill=calm_color)
        y += 35
        
    y += 20

    # 7. BADGE FINAL
    bbox = draw.textbbox((0, 0), badge_text, font=font_big)
    tw = bbox[2] - bbox[0]
    
    # Emoji width
    ew = 0
    if font_emoji_small:
         ebbox = draw.textbbox((0,0), badge_icon, font=font_emoji_small)
         ew = ebbox[2] - ebbox[0]
         
    badge_w = ew + tw + 40
    badge_h = 50
    draw.rounded_rectangle((LEFT, y, LEFT + badge_w, y + badge_h), radius=8, fill=badge_bg)
    _draw_icon_text(draw, LEFT + 15, y + 8, badge_icon, badge_text, font_emoji_small, font_bold, WHITE, spacing=10)

    # Save
    buffer = io.BytesIO()
    img.save(buffer, format="PNG", quality=95)
    buffer.seek(0)
    return buffer
