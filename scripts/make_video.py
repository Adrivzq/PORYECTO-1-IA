"""Builds the demo video (marketing tour + use cases, testing and internals).

Everything is drawn with Pillow from the real application screenshots, the project figures and the real
benchmark / test results; the narration is synthesised with the Windows speech engine (SAPI) and the
frames are piped to ffmpeg.

    python scripts/make_video.py --lang en --assets <folder from capture_video_assets.py>
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1920, 1080, 24
OVERLAP, LEAD, TAIL = 0.5, 0.65, 0.45
FONTS = Path("C:/Windows/Fonts")
SPEECH_RATE = 2  # SAPI rate, -10 (slow) .. 10 (fast)
VOICES = {"en": "Microsoft Zira Desktop", "es": "Microsoft Helena Desktop"}

TEAL, BLUE, AMBER, RED, GREEN, VIOLET = (14, 165, 164), (59, 130, 246), (245, 158, 11), (239, 68, 68), (34, 197, 94), (139, 92, 246)
WHITE, MUTED, INK = (255, 255, 255), (170, 190, 198), (11, 27, 36)

LANG = "en"
ASSETS = ROOT / "docs" / "video" / "assets"


def L(en: str, es: str) -> str:
    return en if LANG == "en" else es


# ----------------------------------------------------------------------------- drawing helpers
def ease(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def ease_out(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def lerp(a: float, b: float, x: float) -> float:
    return a + (b - a) * x


_fonts: dict = {}


def font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    key = (kind, size)
    if key not in _fonts:
        name = {"reg": "segoeui.ttf", "bold": "segoeuib.ttf", "light": "segoeuil.ttf", "mono": "consola.ttf", "monob": "consolab.ttf"}[kind]
        _fonts[key] = ImageFont.truetype(str(FONTS / name), size)
    return _fonts[key]


def fmt_int(n: float) -> str:
    return f"{n:,.0f}" if LANG == "en" else f"{n:,.0f}".replace(",", ".")


def fmt_dec(n: float, digits: int = 1) -> str:
    text = f"{n:,.{digits}f}"
    return text if LANG == "en" else text.replace(",", "§").replace(".", ",").replace("§", ".")


def money(n: float) -> str:
    return f"€{fmt_int(n)}" if LANG == "en" else f"{fmt_int(n)} €"


def make_background() -> Image.Image:
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(0, 1, W)[None, :]
    c0, c1 = np.array([7, 20, 30]), np.array([13, 46, 56])
    base = c0 + (c1 - c0) * (y[..., None] * 0.8 + x[..., None] * 0.2)
    base = base + np.exp(-(((x - 0.86) ** 2) / 0.07 + ((y - 0.08) ** 2) / 0.10))[..., None] * np.array([8, 62, 74])
    return Image.fromarray(np.clip(base, 0, 255).astype("uint8"))


_cards: dict = {}


def card_assets(w: int, h: int, radius: int = 18):
    if (w, h) not in _cards:
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
        shadow = Image.new("L", (w + 160, h + 160), 0)
        ImageDraw.Draw(shadow).rounded_rectangle((80, 80, w + 80, h + 80), radius, fill=170)
        _cards[(w, h)] = (mask, shadow.filter(ImageFilter.GaussianBlur(26)))
    return _cards[(w, h)]


def paste_card(img: Image.Image, content: Image.Image, x: int, y: int) -> None:
    mask, shadow = card_assets(*content.size)
    img.paste((0, 0, 0), (x - 80, y - 66), shadow)
    img.paste(content, (x, y), mask)


def text(draw, xy, s, kind="reg", size=32, fill=WHITE, anchor="la", alpha=1.0):
    fill = tuple(fill)[:3] + (int(255 * alpha),)
    draw.text(xy, s, font=font(kind, size), fill=fill, anchor=anchor)


def wrap(s: str, fnt: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines, current = [], ""
    for word in s.split():
        trial = f"{current} {word}".strip()
        if fnt.getlength(trial) <= width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def chip(draw, x, y, s, fill=TEAL, fg=WHITE, size=26, kind="bold", alpha=1.0, pad=(16, 8)):
    fnt = font(kind, size)
    w = int(fnt.getlength(s)) + pad[0] * 2
    h = size + pad[1] * 2 + 4
    draw.rounded_rectangle((x, y, x + w, y + h), h // 2, fill=tuple(fill) + (int(235 * alpha),))
    draw.text((x + pad[0], y + h // 2), s, font=fnt, fill=tuple(fg) + (int(255 * alpha),), anchor="lm")
    return w, h


def logo(img: Image.Image, cx: int, cy: int, size: int, alpha: float = 1.0) -> None:
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    gradient = Image.new("RGB", (size, size))
    gd = ImageDraw.Draw(gradient)
    for i in range(size):
        t = i / size
        gd.line((0, i, size, i), fill=(int(lerp(14, 59, t)), int(lerp(165, 130, t)), int(lerp(164, 246, t))))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), size // 4, fill=int(255 * alpha))
    layer.paste(gradient, (0, 0), mask)
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((size * (0.16 + 0.68 * t), size * (0.52 - 0.2 * math.sin(t * math.pi * 2) * (0.5 + 0.5 * (1 - abs(2 * t - 1))))))
    d.line(pts, fill=(255, 255, 255, int(255 * alpha)), width=max(3, size // 12), joint="curve")
    img.paste(layer, (cx - size // 2, cy - size // 2), layer)


# ----------------------------------------------------------------------------- screenshot view helpers
_images: dict = {}


def load(path: Path) -> Image.Image:
    key = str(path)
    if key not in _images:
        _images[key] = Image.open(path).convert("RGB")
    return _images[key]


def shot(name: str) -> Image.Image:
    for base in (ASSETS, ROOT / "docs" / "screenshots"):
        if (base / name).exists():
            return load(base / name)
    raise FileNotFoundError(name)


def figure_path(name: str) -> Path:
    folder = ROOT / "docs" / ("figures_en" if LANG == "en" else "figures")
    return folder / name


class View:
    """A card showing a screenshot, with a camera that moves from v0 to v1 (centre x, centre y, zoom)."""

    def __init__(self, img: Image.Image, rect, v0=(0.5, 0.5, 1.0), v1=(0.5, 0.5, 1.0)):
        self.img, self.rect, self.v0, self.v1 = img, rect, v0, v1
        self.box = (0, 0, 1, 1)

    def draw(self, canvas: Image.Image, k: float) -> None:
        cx, cy, z = (lerp(a, b, ease(k)) for a, b in zip(self.v0, self.v1))
        size = 1 / z
        x0 = min(max(cx - size / 2, 0), 1 - size)
        y0 = min(max(cy - size / 2, 0), 1 - size)
        self.box = (x0, y0, size)
        sw, sh = self.img.size
        x, y, w, h = self.rect
        crop = self.img.resize((w, h), Image.BILINEAR, box=(x0 * sw, y0 * sh, (x0 + size) * sw, (y0 + size) * sh))
        paste_card(canvas, crop, x, y)

    def to_screen(self, px: float, py: float) -> tuple[float, float]:
        x0, y0, size = self.box
        sw, sh = self.img.size
        x, y, w, h = self.rect
        return x + (px / sw - x0) / size * w, y + (py / sh - y0) / size * h

    def highlight(self, canvas, t, start, end, box, label, color=AMBER):
        """Box around a part of the screenshot plus a caption chip in the card corner, fading in at `start` and out at `end`."""
        a = ease_out((t - start) / 0.4)
        if end is not None:
            a *= 1 - ease_out((t - end) / 0.4)
        if a <= 0.01:
            return
        d = ImageDraw.Draw(canvas, "RGBA")
        x0, y0 = self.to_screen(box[0], box[1])
        x1, y1 = self.to_screen(box[2], box[3])
        d.rounded_rectangle((x0, y0, x1, y1), 10, fill=color + (int(34 * a),), outline=color + (int(255 * a),), width=5)
        chip(d, self.rect[0] + 24, self.rect[1] + 20, label, fill=color, fg=INK if color == AMBER else WHITE, size=30, alpha=a)


# ----------------------------------------------------------------------------- common overlays
def brand(img: Image.Image, part: int, strip: bool = False) -> None:
    logo(img, 70, 62, 56)
    d = ImageDraw.Draw(img, "RGBA")
    if strip:
        names = {1: L("Product tour", "Visita al producto"), 2: L("Use cases, testing & inside", "Casos de uso, pruebas y funcionamiento")}
        text(d, (112, 62), L("PART", "PARTE") + f" {part} · " + names[part], "bold", 26, TEAL, "lm")
        return
    text(d, (36, 108), L("PART", "PARTE") + f" {part}", "bold", 20, TEAL)
    names = {1: L("Product tour", "Visita al producto"), 2: L("Use cases,\ntesting &\ninside", "Casos de uso,\npruebas y\nfuncionamiento")}
    d.multiline_text((36, 136), names[part], font=font("reg", 20), fill=MUTED + (255,), spacing=4)


def fig_card(img: Image.Image, path: Path, rect, k: float = 0.0, zoom: float = 0.0) -> None:
    pic = load(path)
    x, y, w, h = rect
    scale = min(w / pic.width, h / pic.height) * (1 + zoom * ease(k))
    sized = pic.resize((int(pic.width * scale), int(pic.height * scale)), Image.LANCZOS)
    frame_w, frame_h = min(sized.width, w), min(sized.height, h)
    sized = sized.crop(((sized.width - frame_w) // 2, (sized.height - frame_h) // 2, (sized.width + frame_w) // 2, (sized.height + frame_h) // 2))
    paste_card(img, sized, x + (w - frame_w) // 2, y + (h - frame_h) // 2)


def stat_rows(img, rows, x, y, t, start=0.6, gap=0.55, row_h=104, width=700):
    """Right-hand list of big numbers that appear one after another."""
    d = ImageDraw.Draw(img, "RGBA")
    for i, (value, label, color) in enumerate(rows):
        a = ease_out((t - start - i * gap) / 0.5)
        if a <= 0:
            continue
        oy = y + i * row_h + (1 - a) * 18
        d.rounded_rectangle((x, oy, x + width, oy + row_h - 14), 16, fill=(255, 255, 255, int(20 * a)), outline=color + (int(160 * a),), width=2)
        d.rounded_rectangle((x, oy, x + 10, oy + row_h - 14), 5, fill=color + (int(255 * a),))
        text(d, (x + 34, oy + 6), value, "bold", 44, WHITE, alpha=a)
        text(d, (x + 34, oy + 58), label, "reg", 22, MUTED, alpha=a)


def stat_tiles(img, tiles, x, y, t, start=1.0, gap=0.8, width=460, height=150, spacing=30):
    """Horizontal row of big-number tiles."""
    d = ImageDraw.Draw(img, "RGBA")
    for i, (value, label, color) in enumerate(tiles):
        a = ease_out((t - start - i * gap) / 0.5)
        if a <= 0:
            continue
        tx, ty = x + i * (width + spacing), y + (1 - a) * 16
        d.rounded_rectangle((tx, ty, tx + width, ty + height), 16, fill=(255, 255, 255, int(20 * a)), outline=color + (int(170 * a),), width=2)
        d.rounded_rectangle((tx, ty, tx + 10, ty + height), 5, fill=color + (int(255 * a),))
        text(d, (tx + 30, ty + 12), value, "bold", 42, WHITE, alpha=a)
        for k, line in enumerate(wrap(label, font("reg", 22), width - 50)[:3]):
            text(d, (tx + 30, ty + 68 + k * 28), line, "reg", 22, MUTED, alpha=a)


def heading(img, title, subtitle=None, y=40, x=240):
    d = ImageDraw.Draw(img, "RGBA")
    text(d, (x, y), title, "bold", 46, WHITE)
    if subtitle:
        text(d, (x, y + 58), subtitle, "reg", 26, MUTED)


FULL = (240, 20, 1440, 900)
SPLIT = (40, 150, 1120, 700)


def fleet_card(size, k: float) -> Image.Image:
    """Fleet timetable of the 500-order plan, drawn from the real API response (kept in uc3_plan.json)."""
    w, h = size
    card = Image.new("RGB", size, (247, 250, 252))
    d = ImageDraw.Draw(card, "RGBA")
    kp, routes = PLAN500["kpis"], PLAN500["routes"]
    dark, grey = (11, 27, 36), (95, 115, 125)
    text(d, (36, 24), L(f"Minimum fleet: {kp['fleet']} trucks", f"Flota mínima: {kp['fleet']} camiones"), "bold", 34, dark)
    text(d, (36, 70), L(f"{kp['fleet_refrigerated']} refrigerated + {kp['fleet_conventional']} conventional · {kp['trips']} trips · estimated investment €{kp['investment'] / 1e6:.2f}M",
                         f"{kp['fleet_refrigerated']} frigoríficos + {kp['fleet_conventional']} convencionales · {kp['trips']} viajes · inversión estimada {fmt_dec(kp['investment'] / 1e6, 2)} M€"),
         "reg", 20, grey)
    trucks = {}
    for r in routes:
        trucks.setdefault(r["truck"], {"kind": r["kind"], "trips": []})["trips"].append(r)
    order = sorted(trucks, key=lambda i: (trucks[i]["kind"] != "refrigerated", i))
    t0 = min(r["start"] for r in routes)
    t1 = max(r["start"] + r["duration"] for r in routes)
    left, right, top, bottom = 120, w - 36, 130, h - 80
    scale = (right - left) / (t1 - t0)
    for day in range(int((t1 - t0) // 24) + 2):
        gx = left + day * 24 * scale
        if gx <= right:
            d.line((gx, top - 8, gx, bottom), fill=(205, 215, 220, 255), width=1)
            text(d, (gx + 4, top - 30), L(f"day {day + 1}", f"día {day + 1}"), "reg", 16, grey)
    row_h = (bottom - top) / len(order)
    reveal_x = left + k * (right - left)
    for i, truck in enumerate(order):
        y = top + i * row_h
        kind_color = BLUE if trucks[truck]["kind"] == "refrigerated" else AMBER
        d.rectangle((left, y + row_h * 0.2, right, y + row_h * 0.8), fill=(232, 238, 241, 255))
        text(d, (left - 12, y + row_h / 2), f"#{i + 1}", "reg", 14, grey, "rm")
        for r in trucks[truck]["trips"]:
            x0 = left + (r["start"] - t0) * scale
            x1 = min(left + (r["start"] + r["duration"] - t0) * scale, reveal_x)
            if x1 > x0:
                d.rounded_rectangle((x0, y + row_h * 0.2, x1, y + row_h * 0.8), 4, fill=kind_color + (255,))
    lx = left
    for name, color in ((L(f"Refrigerated truck ({kp['fleet_refrigerated']})", f"Camión frigorífico ({kp['fleet_refrigerated']})"), BLUE),
                        (L(f"Conventional truck ({kp['fleet_conventional']})", f"Camión convencional ({kp['fleet_conventional']})"), AMBER)):
        d.rounded_rectangle((lx, h - 50, lx + 28, h - 30), 5, fill=color + (255,))
        text(d, (lx + 40, h - 40), name, "reg", 20, dark, "lm")
        lx += 40 + int(font("reg", 20).getlength(name)) + 50
    return card


# ----------------------------------------------------------------------------- scenes
def sc_hook(img, t, dur):
    d = ImageDraw.Draw(img, "RGBA")
    a = ease_out(t / 1.0)
    logo(img, W // 2, 330 - int((1 - a) * 30), 190, a)
    text(d, (W // 2, 520), "IA Delivery", "bold", 124, WHITE, "mm", ease_out((t - 0.3) / 0.8))
    text(d, (W // 2, 620), L("Perishable-goods route planner", "Planificador de rutas para mercancías perecederas"), "light", 48, TEAL, "mm", ease_out((t - 0.8) / 0.8))
    text(d, (W // 2, 740), L("Fresh food. Smart routes. Fewer trucks.", "Producto fresco. Rutas inteligentes. Menos camiones."), "reg", 36, MUTED, "mm", ease_out((t - 1.6) / 0.8))


def sc_problem(img, t, dur):
    brand(img, 1)
    fig_card(img, figure_path("mapa_destinos.png"), (250, 70, 940, 800))
    rows = [("1,547", L("delivery destinations across mainland Spain", "destinos de entrega en la España peninsular"), TEAL),
            ("3", L("temperature zones: ambient, chilled, frozen", "zonas de temperatura: ambiente, refrigerado, congelado"), BLUE),
            (L("1 clock", "1 reloj"), L("per order: it must arrive before it expires", "por pedido: debe llegar antes de caducar"), AMBER),
            ("1 → ?", L("trucks to buy, and which route for each", "camiones que comprar y qué ruta hace cada uno"), VIOLET)]
    rows[0] = (fmt_int(1547), rows[0][1], rows[0][2])
    stat_rows(img, rows, 1230, 150, t, start=1.2, gap=1.3, row_h=150, width=640)


def sc_solution(img, t, dur):
    brand(img, 1)
    view = View(shot("02_resultados.png"), FULL, (0.5, 0.5, 1.0), (0.29, 0.40, 1.7))
    view.draw(img, min(t / (dur * 0.6), 1))
    view.highlight(img, t, 3.0, 7.0, (38, 170, 405, 268), L("Minimum fleet needed", "Flota mínima necesaria"), TEAL)
    view.highlight(img, t, 7.5, None, (38, 278, 405, 585), L("Cost, savings and on-time delivery", "Coste, ahorro y entregas a tiempo"), AMBER)

def sc_roads(img, t, dur):
    brand(img, 1)
    view = View(shot("03_ruta_calles_reales.png"), FULL, (0.5, 0.5, 1.0), (0.62, 0.6, 1.55))
    view.draw(img, t / dur)
    view.highlight(img, t, 3.5, 8.0, (445, 883, 995, 915), L("Legal speed limits: 90 / 80 km/h", "Límites legales: 90 / 80 km/h"), AMBER)
    view.highlight(img, t, 8.5, None, (38, 410, 405, 975), L("Every stop, arrival time and shelf life", "Cada parada, hora y vida útil"), TEAL)

def sc_fleet(img, t, dur):
    brand(img, 1)
    view = View(shot("04_flota_gantt.png"), FULL, (0.5, 0.5, 1.0), (0.66, 0.78, 1.7))
    view.draw(img, min(t / (dur * 0.6), 1))
    view.highlight(img, t, 2.5, None, (445, 660, 1582, 912), L("Each truck is reused after every trip", "Cada camión se reutiliza tras cada viaje"), TEAL)

def sc_cold(img, t, dur):
    brand(img, 1)
    card = fleet_card((FULL[2], 800), min(t / (dur * 0.65), 1))
    paste_card(img, card, FULL[0], FULL[1])
    d = ImageDraw.Draw(img, "RGBA")
    labels = [(L("Ambient", "Ambiente"), AMBER), (L("Chilled", "Refrigerado"), BLUE), (L("Frozen", "Congelado"), VIOLET)]
    intro = L("A refrigerated truck has three compartments:", "Un camión frigorífico tiene tres compartimentos:")
    text(d, (FULL[0], 852), intro, "reg", 26, MUTED, "lm")
    x = FULL[0] + int(font("reg", 26).getlength(intro)) + 24
    for i, (name, color) in enumerate(labels):
        a = ease_out((t - 4.0 - i * 0.7) / 0.4)
        if a > 0:
            w, _ = chip(d, x, 828, name, color, WHITE, 28, alpha=a)
            x += w + 18

def sc_sim(img, t, dur, ctx=None):
    brand(img, 1)
    frames = sorted((ASSETS / "sim").glob("f*.jpg"))
    idx = min(int(t * 10) % len(frames), len(frames) - 1) if frames else 0
    view = View(load(frames[idx]) if frames else shot("05_simulacion_camiones.png"), FULL, (0.5, 0.5, 1.0), (0.5, 0.55, 1.12))
    view.draw(img, t / dur)
    view.highlight(img, t, 1.5, None, (633, 922, 1385, 972), L("Play the plan: up to 36 h of operation per second", "Reproduce el plan: hasta 36 h de operación por segundo"), AMBER)

def sc_engines(img, t, dur):
    brand(img, 1)
    view = View(shot("06_comparativa_motores.png"), FULL, (0.5, 0.5, 1.0), (0.5, 0.5, 1.45))
    view.draw(img, min(t / (dur * 0.5), 1))
    view.highlight(img, t, 3.0, 7.0, (370, 413, 1230, 492), L("Google OR-Tools: best cost", "Google OR-Tools: mejor coste"), TEAL)
    view.highlight(img, t, 7.5, None, (370, 502, 1230, 560), L("Own neural network: +3 % in 4 s", "Red neuronal propia: +3 % en 4 s"), VIOLET)

def sc_benefits(img, t, dur):
    brand(img, 1)
    d = ImageDraw.Draw(img, "RGBA")
    text(d, (W // 2, 120), L("A typical day: 100 orders across Spain", "Un día típico: 100 pedidos por España"), "bold", 54, WHITE, "mm", ease_out(t / 0.6))
    tiles = [(L("Transport cost", "Coste de transporte"), 198636, 67701, "€", TEAL), (L("Trucks to buy", "Camiones a comprar"), 14, 7, "", BLUE),
             (L("Orders on time", "Pedidos a tiempo"), 100, 100, "%", GREEN)]
    for i, (name, before, after, unit, color) in enumerate(tiles):
        x = 190 + i * 520
        a = ease_out((t - 0.5 - i * 0.35) / 0.6)
        if a <= 0:
            continue
        y = 250 + (1 - a) * 30
        d.rounded_rectangle((x, y, x + 480, y + 520), 28, fill=(255, 255, 255, int(22 * a)), outline=color + (int(190 * a),), width=3)
        text(d, (x + 240, y + 52), name, "reg", 32, MUTED, "mm", a)
        k = ease_out((t - 1.5 - i * 0.35) / 2.2)
        value = lerp(before, after, k)
        shown = money(value) if unit == "€" else (f"{fmt_int(value)} %" if unit == "%" else fmt_int(value))
        text(d, (x + 240, y + 190), shown, "bold", 84 if unit == "€" else 100, WHITE, "mm", a)
        if before != after:
            was = (money(before) if unit == "€" else fmt_int(before))
            text(d, (x + 240, y + 290), L("was ", "antes ") + was, "reg", 30, MUTED, "mm", a)
            pct = round(100 * (after - before) / before)
            chip(d, x + 240 - 70, y + 350, f"{pct} %".replace("-", "−"), GREEN, INK, 44, alpha=ease_out((t - 3.2 - i * 0.2) / 0.4))
        else:
            text(d, (x + 240, y + 290), L("every order before it expires", "todo antes de caducar"), "reg", 28, MUTED, "mm", a)
    text(d, (W // 2, 840), L("Google OR-Tools plan vs. one truck per order · benchmark of the project (docs/benchmark.json)",
                              "Plan de Google OR-Tools frente a un camión por pedido · benchmark del proyecto (docs/benchmark.json)"),
         "reg", 24, MUTED, "mm", ease_out((t - 3.5) / 0.6))


def sc_cta(img, t, dur):
    d = ImageDraw.Draw(img, "RGBA")
    a = ease_out(t / 0.8)
    logo(img, W // 2, 360, 150, a)
    text(d, (W // 2, 520), "IA Delivery", "bold", 104, WHITE, "mm", a)
    text(d, (W // 2, 620), L("Fresh deliveries. Smarter routes.", "Entregas frescas. Rutas más inteligentes."), "light", 52, TEAL, "mm", ease_out((t - 0.4) / 0.8))
    text(d, (W // 2, 760), L("Next: use cases, testing and how it works inside", "A continuación: casos de uso, pruebas y funcionamiento interno"), "reg", 32, MUTED, "mm", ease_out((t - 1.4) / 0.8))


def sc_part2(img, t, dur):
    d = ImageDraw.Draw(img, "RGBA")
    a = ease_out(t / 0.8)
    text(d, (W // 2, 400), L("PART 2", "PARTE 2"), "bold", 44, TEAL, "mm", a)
    text(d, (W // 2, 500), L("Use cases, testing", "Casos de uso, pruebas"), "bold", 96, WHITE, "mm", ease_out((t - 0.2) / 0.8))
    text(d, (W // 2, 610), L("and how it works inside", "y cómo funciona por dentro"), "light", 64, WHITE, "mm", ease_out((t - 0.5) / 0.8))


def sc_uc1(img, t, dur):
    brand(img, 2, True)
    view = View(shot("02_resultados.png"), SPLIT, (0.5, 0.5, 1.0), (0.5, 0.5, 1.0))
    view.draw(img, t / dur)
    d = ImageDraw.Draw(img, "RGBA")
    text(d, (1230, 76), L("Use case 1 · Daily plan", "Caso de uso 1 · Plan diario"), "bold", 38, TEAL)
    text(d, (1230, 124), L("100 orders · OR-Tools · 10 s", "100 pedidos · OR-Tools · 10 s"), "reg", 26, MUTED)
    stat_rows(img, [(L("31 trips · 7 trucks", "31 viajes · 7 camiones"), L("all refrigerated, reused between trips", "todos frigoríficos, reutilizados entre viajes"), TEAL),
                    (money(67701), L("transport cost · 47,096 km", "coste de transporte · 47.096 km"), AMBER),
                    ("100 %", L("delivered before expiry", "entregado antes de caducar"), GREEN),
                    ("−66 %", L("vs one truck per order", "frente a un camión por pedido"), BLUE)], 1230, 190, t, 1.0, 0.9, 112, 640)


def sc_uc2(img, t, dur):
    brand(img, 2, True)
    view = View(shot("10_frescura_estricta.png"), SPLIT, (0.5, 0.5, 1.0), (0.2, 0.3, 1.6))
    view.draw(img, min(t / (dur * 0.7), 1))
    d = ImageDraw.Draw(img, "RGBA")
    text(d, (1230, 76), L("Use case 2 · Strict freshness", "Caso de uso 2 · Frescura estricta"), "bold", 38, TEAL)
    text(d, (1230, 124), L("only 20 % of shelf life may be used · neural network", "solo se puede usar el 20 % de la vida útil · red neuronal"), "reg", 24, MUTED)
    a1, a2 = ease_out((t - 1.5) / 0.6), ease_out((t - 3.5) / 0.6)
    for i, (name, before, after, color) in enumerate([(L("Trucks", "Camiones"), "8", "13", BLUE), (L("Transport cost", "Coste de transporte"), money(69803), money(78176), AMBER)]):
        y = 200 + i * 200
        a = a1 if i == 0 else a2
        if a <= 0:
            continue
        d.rounded_rectangle((1230, y, 1870, y + 170), 18, fill=(255, 255, 255, int(20 * a)), outline=color + (int(170 * a),), width=2)
        text(d, (1260, y + 14), name, "reg", 26, MUTED, alpha=a)
        text(d, (1260, y + 62), before, "bold", 52, MUTED, alpha=a)
        text(d, (1260 + int(font("bold", 52).getlength(before)) + 24, y + 62), "→", "bold", 52, color, alpha=a)
        text(d, (1260 + int(font("bold", 52).getlength(before)) + 90, y + 62), after, "bold", 52, WHITE, alpha=a)
    a3 = ease_out((t - 5.5) / 0.6)
    chip(d, 1230, 610, L("+12 % cost, still 100 % on time", "+12 % de coste, 100 % a tiempo"), GREEN, INK, 30, alpha=a3)


def sc_uc3(img, t, dur):
    brand(img, 2, True)
    card = fleet_card((SPLIT[2], SPLIT[3]), min(t / (dur * 0.6), 1))
    paste_card(img, card, SPLIT[0], SPLIT[1])
    d = ImageDraw.Draw(img, "RGBA")
    text(d, (1230, 76), L("Use case 3 · Stress test", "Caso de uso 3 · Prueba de carga"), "bold", 38, TEAL)
    text(d, (1230, 124), L("500 orders · half need cold · OR-Tools 15 s", "500 pedidos · la mitad con frío · OR-Tools 15 s"), "reg", 24, MUTED)
    rows = [(f"{UC3['fleet']}", L("trucks decided by the model", "camiones decididos por el modelo"), BLUE),
            (f"{UC3['mix']}", L("refrigerated + conventional", "frigoríficos + convencionales"), TEAL),
            (UC3["cost"], L("transport cost", "coste de transporte"), AMBER),
            ("100 %", L("delivered before expiry", "entregado antes de caducar"), GREEN)]
    stat_rows(img, rows, 1230, 190, t, 1.0, 0.9, 112, 640)

def sc_uc4(img, t, dur):
    brand(img, 2)
    view = View(shot("13_pedidos_propios.png"), FULL, (0.5, 0.5, 1.0), (0.5, 0.55, 1.35))
    view.draw(img, min(t / (dur * 0.5), 1))
    view.highlight(img, t, 2.0, 6.0, (755, 437, 1230, 595), L("Paste or upload your orders (CSV)", "Pega o sube tus pedidos (CSV)"), TEAL)
    view.highlight(img, t, 6.5, None, (370, 610, 1230, 652), L("Every error is reported line by line", "Cada error se indica por línea"), RED)

def sc_scale(img, t, dur):
    brand(img, 2)
    heading(img, L("Performance: from 25 to 500 orders", "Rendimiento: de 25 a 500 pedidos"), L("Consolidated plans cost about a third of one truck per order", "Los planes consolidados cuestan alrededor de un tercio de un camión por pedido"))
    fig_card(img, figure_path("benchmark_escalabilidad.png"), (240, 180, 1440, 480))
    stat_tiles(img, [("−69 %", L("cost at 500 orders: OR-Tools, 35 trucks instead of 68", "coste con 500 pedidos: OR-Tools, 35 camiones en vez de 68"), TEAL),
                     ("8 s", L("neural network at 500 orders (OR-Tools uses its 30 s limit)", "red neuronal con 500 pedidos (OR-Tools usa su límite de 30 s)"), VIOLET),
                     ("100 %", L("of plans validated: capacity, expiry, one truck per order", "de planes validados: capacidad, caducidad, un camión por pedido"), GREEN)],
               240, 700, t, 1.5, 1.2, 460, 160, 30)

def sc_tests(img, t, dur):
    brand(img, 2)
    x, y, w, h = 240, 70, 1440, 800
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle((x - 6, y - 6, x + w + 6, y + h + 6), 22, fill=(0, 0, 0, 90))
    d.rounded_rectangle((x, y, x + w, y + h), 18, fill=(13, 20, 27, 255), outline=(60, 80, 90, 255), width=2)
    d.rounded_rectangle((x, y, x + w, y + 46), 18, fill=(30, 42, 50, 255))
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse((x + 22 + i * 30, y + 15, x + 38 + i * 30, y + 31), fill=c + (255,))
    text(d, (x + w // 2, y + 24), "python -m pytest", "mono", 20, MUTED, "mm")
    typed = max(0, int((t - 0.3) * 120))
    ty = y + 70
    shown = 0
    for line, color in TERMINAL:
        if shown >= typed:
            break
        part = line[: typed - shown]
        shown += len(line) + 1
        text(d, (x + 30, ty), part, "mono", 24, color)
        ty += 33
    if int(t * 2) % 2 == 0:
        d.rectangle((x + 30, ty, x + 44, ty + 26), fill=(200, 220, 230, 220))
    # level chips
    for i, (label, n, color) in enumerate(TEST_LEVELS):
        a = ease_out((t - dur * 0.55 - i * 0.5) / 0.5)
        if a > 0:
            chip(d, x + 30 + i * 450, y + h - 80, f"{label}: {n}", color, INK if color == AMBER else WHITE, 30, alpha=a)


def sc_arch(img, t, dur):
    brand(img, 2)
    heading(img, L("Inside: architecture", "Por dentro: arquitectura"), L("A static web app, a FastAPI back end and three interchangeable route engines", "Una web estática, un back end FastAPI y tres motores de rutas intercambiables"))
    fig_card(img, figure_path("arquitectura.png"), (240, 190, 1440, 700))


def sc_nn(img, t, dur):
    brand(img, 2)
    fig_card(img, figure_path("red_neuronal.png"), (250, 100, 900, 700))
    d = ImageDraw.Draw(img, "RGBA")
    text(d, (700, 830), L("Simplified schematic: the trained network has 128-128-64 hidden neurons", "Esquema simplificado: la red entrenada tiene capas ocultas de 128-128-64"), "reg", 22, MUTED, "mm")
    text(d, (1230, 76), L("Our own neural network", "Nuestra red neuronal"), "bold", 38, TEAL)
    stat_rows(img, [("17", L("features per candidate stop", "características por parada candidata"), BLUE),
                    ("128-128-64", L("hidden layers · 27,137 weights · softmax", "capas ocultas · 27.137 pesos · softmax"), VIOLET),
                    ("108,182", L("decisions imitated from OR-Tools (1,800 scenarios)", "decisiones imitadas de OR-Tools (1.800 escenarios)"), AMBER),
                    ("16×", L("attempts at runtime, keep the cheapest plan", "intentos al planificar, nos quedamos con el más barato"), TEAL)], 1230, 150, t, 1.2, 1.5, 112, 640)


def sc_training(img, t, dur):
    brand(img, 2)
    heading(img, L("Training results (40 unseen scenarios)", "Resultados del entrenamiento (40 escenarios nuevos)"),
            L("Honest result: close to the optimiser, not better. Next step: DAgger-style retraining.", "Resultado honesto: cerca del optimizador, no mejor. Siguiente paso: reentrenar al estilo DAgger."))
    fig_card(img, figure_path("mejora_entrenamiento.png"), (240, 180, 1440, 500))
    stat_tiles(img, [("59 % → 67 %", L("top-1 agreement with OR-Tools", "acierto top-1 con OR-Tools"), TEAL),
                     ("+5.1 % → +4.4 %" if LANG == "en" else "+5,1 % → +4,4 %", L("cost gap vs OR-Tools (16 attempts)", "brecha de coste vs OR-Tools (16 intentos)"), VIOLET),
                     (L("26 of 40", "26 de 40"), L("scenarios where 16 attempts beat nearest neighbour", "escenarios donde 16 intentos superan al vecino más próximo"), AMBER)],
               240, 700, t, 1.5, 1.4, 460, 160, 30)

def sc_close(img, t, dur):
    d = ImageDraw.Draw(img, "RGBA")
    a = ease_out(t / 0.8)
    logo(img, W // 2, 250, 120, a)
    text(d, (W // 2, 370), "IA Delivery", "bold", 84, WHITE, "mm", a)
    items = [(L("Source code", "Código fuente"), "github.com/Adrivzq/PORYECTO-1-IA"),
             (L("Documentation", "Documentación"), L("Project report · User manual · Installation guide (EN / ES)", "Memoria · Manual de usuario · Guía de instalación (EN / ES)")),
             (L("Quality", "Calidad"), f"{TEST_TOTAL} " + L("automated tests · ", "pruebas automáticas · ") + f"{TEST_COVERAGE} % " + L("coverage", "cobertura")),
             (L("Run it", "Ejecútalo"), "pip install -r requirements.txt  ·  python run.py")]
    for i, (label, value) in enumerate(items):
        k = ease_out((t - 0.8 - i * 0.6) / 0.6)
        if k <= 0:
            continue
        y = 480 + i * 100
        text(d, (330, y), label, "bold", 30, TEAL, alpha=k)
        text(d, (700, y), value, "mono" if i in (0, 3) else "reg", 32, WHITE, alpha=k)
    text(d, (W // 2, 960), L("Master in AI & Big Data · Project 1 · IA DELIVERY SL", "Máster en IA y Big Data · Proyecto 1 · IA DELIVERY SL"), "reg", 26, MUTED, "mm", ease_out((t - 3.5) / 0.8))


# Filled in at start-up from the real results
UC3 = {"fleet": "?", "mix": "?", "cost": "?"}
PLAN500: dict = {}
TERMINAL: list = []
TEST_LEVELS: list = []
TEST_TOTAL, TEST_COVERAGE = 0, 0


SCENES = [
    dict(key="hook", part=1, draw=sc_hook, min=5.0,
         en="Fresh food has an expiry date. Your delivery plan has to respect it, and still be cheap. This is IA Delivery.",
         es="La comida fresca caduca. Tu plan de reparto tiene que respetarlo y, aun así, salir barato. Esto es IA Delivery."),
    dict(key="problem", part=1, draw=sc_problem, min=8,
         en='Every day, a food producer in Mataró delivers hundreds of perishable orders to more than fifteen hundred destinations across Spain. Each order has its own expiry clock, and some need cold. Planning that by hand means too many trucks, wasted fuel and late food.',
         es='Cada día, un productor de alimentos de Mataró entrega cientos de pedidos perecederos en más de mil quinientos destinos de España. Cada pedido tiene su reloj de caducidad y algunos necesitan frío. Planificarlo a mano supone demasiados camiones, combustible desperdiciado y producto que llega tarde.'),
    dict(key="solution", part=1, draw=sc_solution, min=8,
         en="IA Delivery solves it in seconds. Choose the orders, press Calculate routes, and the planner decides which truck takes what, in which order, and when it leaves.",
         es="IA Delivery lo resuelve en segundos. Eliges los pedidos, pulsas Calcular rutas y el planificador decide qué camión lleva qué, en qué orden y cuándo sale."),
    dict(key="roads", part=1, draw=sc_roads, min=8,
         en="Routes follow real roads, coloured by speed, and trucks never exceed ninety kilometres per hour on motorways or eighty on regular roads. "
            "Click a route to see every stop, its arrival time and the shelf life left.",
         es="Las rutas siguen carreteras reales, coloreadas por velocidad, y los camiones nunca superan los noventa kilómetros por hora en autovía ni los ochenta en carretera convencional. "
            "Pulsa una ruta para ver cada parada, su hora de llegada y la vida útil que queda."),
    dict(key="fleet", part=1, draw=sc_fleet, min=8,
         en="It also answers the big investment question: how many trucks do we need to buy? The fleet diagram reuses each truck as soon as it is back at the plant. "
            "Here, seven trucks do the work of fourteen.",
         es="También responde a la gran pregunta de inversión: ¿cuántos camiones hay que comprar? El diagrama de flota reutiliza cada camión en cuanto vuelve a la planta. "
            "Aquí, siete camiones hacen el trabajo de catorce."),
    dict(key="cold", part=1, draw=sc_cold, min=8,
         en="The fleet is mixed. Refrigerated trucks, with three compartments for ambient, chilled and frozen goods, go only on trips that need cold. Everything else travels in cheaper conventional trucks.",
         es="La flota es mixta. Los camiones frigoríficos, con tres compartimentos para ambiente, refrigerado y congelado, solo salen en los viajes que necesitan frío. El resto viaja en camiones convencionales, más baratos."),
    dict(key="sim", part=1, draw=sc_sim, min=7,
         en="Press play and watch the trucks drive their routes, up to thirty-six hours of operation per second.",
         es="Pulsa reproducir y mira cómo los camiones recorren sus rutas, hasta treinta y seis horas de operación por segundo."),
    dict(key="engines", part=1, draw=sc_engines, min=9,
         en="Compare engines side by side: Google OR-Tools, our own neural network, a nearest-neighbour heuristic, and the one-truck-per-order baseline. "
            "The neural network lands within three percent of the best plan in about four seconds.",
         es="Compara los motores uno junto a otro: Google OR-Tools, nuestra propia red neuronal, una heurística de vecino más próximo y la referencia de un camión por pedido. "
            "La red neuronal queda a un tres por ciento del mejor plan en unos cuatro segundos."),
    dict(key="benefits", part=1, draw=sc_benefits, min=9,
         en='The result, on a typical day of one hundred orders: transport cost falls from one hundred and ninety-nine thousand euros to sixty-eight thousand. The fleet is cut in half, and every order arrives before it expires.',
         es='El resultado, en un día típico de cien pedidos: el coste de transporte baja de ciento noventa y nueve mil euros a sesenta y ocho mil. La flota se reduce a la mitad y todos los pedidos llegan antes de caducar.'),
    dict(key="cta", part=1, draw=sc_cta, min=4.5,
         en="IA Delivery. Fresh deliveries, smarter routes.",
         es="IA Delivery. Entregas frescas, rutas más inteligentes."),
    dict(key="part2", part=2, draw=sc_part2, min=4.0,
         en="Part two: use cases, testing, and how it works inside.",
         es="Segunda parte: casos de uso, pruebas y cómo funciona por dentro."),
    dict(key="uc1", part=2, draw=sc_uc1, min=9,
         en='Use case one: the daily plan. One hundred orders, ten seconds of OR-Tools: thirty-one trips, seven refrigerated trucks, sixty-seven thousand seven hundred euros, all on time.',
         es='Caso de uso uno: el plan diario. Cien pedidos y diez segundos de OR-Tools: treinta y un viajes, siete camiones frigoríficos, sesenta y siete mil setecientos euros, todo a tiempo.'),
    dict(key="uc2", part=2, draw=sc_uc2, min=9,
         en='Use case two: a demanding customer who accepts only twenty percent of shelf life consumed. The neural network needs thirteen trucks instead of eight and costs twelve percent more, still all on time.',
         es='Caso de uso dos: un cliente exigente que solo acepta consumir el veinte por ciento de la vida útil. La red neuronal necesita trece camiones en lugar de ocho y cuesta un doce por ciento más, todo a tiempo.'),
    dict(key="uc3", part=2, draw=sc_uc3, min=9,
         en="Use case three: a stress test with five hundred orders, half of them needing cold. The model decides the whole mixed fleet and every plan is validated against capacity and expiry.",
         es="Caso de uso tres: una prueba de carga con quinientos pedidos, la mitad con frío. El modelo decide toda la flota mixta y cada plan se valida contra capacidad y caducidad."),
    dict(key="uc4", part=2, draw=sc_uc4, min=9,
         en="Use case four: your own orders. Paste or upload a CSV and the system checks every line, tells you exactly what is wrong, and plans the rest.",
         es="Caso de uso cuatro: tus propios pedidos. Pega o sube un CSV y el sistema revisa cada línea, te dice exactamente qué falla y planifica el resto."),
    dict(key="scale", part=2, draw=sc_scale, min=10,
         en="Performance scales well. From twenty-five to five hundred orders, consolidated plans cost about a third of one truck per order. "
            "The neural network answers in about eight seconds even at five hundred orders.",
         es="El rendimiento escala bien. De veinticinco a quinientos pedidos, los planes consolidados cuestan alrededor de un tercio de un camión por pedido. "
            "La red neuronal responde en unos ocho segundos incluso con quinientos pedidos."),
    dict(key="tests", part=2, draw=sc_tests, min=11,
         en='Testing: {total} automated tests on three levels, unit, integration against the real API and database, and acceptance scenarios from the project statement, with {coverage} percent code coverage.',
         es='Pruebas: {total} pruebas automáticas en tres niveles, unitarias, de integración contra la API y la base de datos reales, y de aceptación con escenarios del enunciado, con un {coverage} por ciento de cobertura.'),
    dict(key="arch", part=2, draw=sc_arch, min=9,
         en='Inside, a static web app talks to a FastAPI back end. Planning is a pipeline: load orders, build the instance with expiry deadlines, run an engine, validate the plan, and compute the fleet.',
         es='Por dentro, una web estática habla con un back end FastAPI. Planificar es una tubería: cargar pedidos, construir la instancia con sus plazos de caducidad, ejecutar un motor, validar el plan y calcular la flota.'),
    dict(key="nn", part=2, draw=sc_nn, min=11,
         en='Our own neural network scores every candidate next stop from seventeen features and picks one with a softmax. It learns by imitation of OR-Tools, over eighteen hundred scenarios.',
         es='Nuestra red neuronal puntúa cada parada candidata con diecisiete características y elige una con un softmax. Aprende por imitación de OR-Tools, sobre mil ochocientos escenarios.'),
    dict(key="training", part=2, draw=sc_training, min=11,
         en='A second training round raised agreement with OR-Tools from fifty-nine to sixty-seven percent, and cut the cost gap to four point four. Honestly: it gets close to the optimiser, but does not beat it.',
         es='Una segunda ronda de entrenamiento subió el acierto con OR-Tools del cincuenta y nueve al sesenta y siete por ciento y bajó la brecha de coste al cuatro coma cuatro. Con honestidad: se acerca al optimizador, pero no lo supera.'),
    dict(key="close", part=2, draw=sc_close, min=9,
         en="Everything is open: source code on GitHub, a project report, a user manual and an installation guide in English and Spanish. Install it in five minutes and plan your first route.",
         es="Todo está abierto: código en GitHub, memoria del proyecto, manual de usuario y guía de instalación en inglés y español. Instálalo en cinco minutos y planifica tu primera ruta."),
]

PRONUNCIATION = {
    "en": [("CSV", "C S V"), ("OR-Tools", "O R Tools"), ("IA Delivery", "I A Delivery"), ("Mataró", "Mataro"), ("FastAPI", "Fast A P I")],
    "es": [("CSV", "C S V"), ("OR-Tools", "O erre Tools"), ("IA Delivery", "I A Delivery"), ("FastAPI", "Fast A P I")],
}


# ----------------------------------------------------------------------------- speech
def synthesise(texts: list[str], folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    jobs = []
    for i, s in enumerate(texts):
        for a, b in PRONUNCIATION[LANG]:
            s = s.replace(a, b)
        jobs.append({"wav": str(folder / f"s{i:02d}.wav"), "text": s})
    jobs_path = folder / "jobs.json"
    payload = json.dumps(jobs, ensure_ascii=False)
    stamp_path = folder / "voice.txt"
    voice_key = f"{VOICES[LANG]}|{SPEECH_RATE}"
    if (jobs_path.exists() and jobs_path.read_text(encoding="utf-8") == payload and stamp_path.exists()
            and stamp_path.read_text(encoding="utf-8") == voice_key and all(Path(j["wav"]).exists() for j in jobs)):
        return [Path(j["wav"]) for j in jobs]  # narration unchanged since the last run
    jobs_path.write_text(payload, encoding="utf-8")
    stamp_path.write_text(voice_key, encoding="utf-8")
    script = folder / "speak.ps1"
    script.write_text(
        "param($Jobs,$Voice,$Rate)\nAdd-Type -AssemblyName System.Speech\n$s = New-Object System.Speech.Synthesis.SpeechSynthesizer\n"
        "$s.SelectVoice($Voice)\n$s.Rate = [int]$Rate\n"
        "foreach ($j in (Get-Content -Raw -Encoding UTF8 $Jobs | ConvertFrom-Json)) { $s.SetOutputToWaveFile($j.wav); $s.Speak($j.text) }\n$s.SetOutputToNull()\n",
        encoding="utf-8")
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), "-Jobs", str(jobs_path),
                    "-Voice", VOICES[LANG], "-Rate", str(SPEECH_RATE)], check=True)
    return [Path(j["wav"]) for j in jobs]


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as f:
        rate, channels, width = f.getframerate(), f.getnchannels(), f.getsampwidth()
        data = np.frombuffer(f.readframes(f.getnframes()), dtype=np.int16 if width == 2 else np.uint8).astype(np.float32)
    if width == 1:
        data = (data - 128) * 256
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data / 32768.0, rate


# ----------------------------------------------------------------------------- subtitles
def split_subtitles(s: str, limit: int = 100) -> list[str]:
    sentences = re.split(r"(?<=[.!?])\s+", s.strip())
    chunks = []
    for sentence in sentences:
        if len(sentence) <= limit:
            chunks.append(sentence)
            continue
        parts, current = re.split(r"(?<=[,;:])\s+", sentence), ""
        for part in parts:
            if current and len(current) + len(part) + 1 > limit:
                chunks.append(current)
                current = part
            else:
                current = f"{current} {part}".strip()
        if current:
            chunks.append(current)
    return chunks


_sub_cache: dict = {}


def subtitle_layer(chunk: str) -> Image.Image:
    if chunk not in _sub_cache:
        fnt = font("reg", 38)
        lines = wrap(chunk, fnt, 1580)
        lh = 54
        height = lh * len(lines) + 30
        width = int(max(fnt.getlength(line) for line in lines)) + 80
        layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.rounded_rectangle((0, 0, width - 1, height - 1), 22, fill=(4, 12, 18, 215))
        for i, line in enumerate(lines):
            d.text((width // 2, 15 + lh * i + lh // 2), line, font=fnt, fill=(255, 255, 255, 255), anchor="mm")
        _sub_cache[chunk] = layer
    return _sub_cache[chunk]


# ----------------------------------------------------------------------------- real data for the cards
def load_real_data() -> None:
    global TEST_TOTAL, TEST_COVERAGE
    results = json.loads((ROOT / "docs" / "test_results.json").read_text(encoding="utf-8"))
    cases = results["cases"]
    TEST_TOTAL, TEST_COVERAGE = len(cases), round(results["coverage_total"], 1)
    levels = {"unit": 0, "integration": 0, "acceptance": 0}
    per_file: dict = {}
    for case in cases:
        level = case["file"].split(".")[1]
        levels[level] += 1
        per_file.setdefault(case["file"], []).append("." if case["status"] == "passed" else "F")
    TEST_LEVELS[:] = [(L("Unit", "Unitarias"), levels["unit"], TEAL), (L("Integration", "Integración"), levels["integration"], BLUE),
                      (L("Acceptance", "Aceptación"), levels["acceptance"], AMBER)]
    ok = (120, 220, 160)
    TERMINAL[:] = [("$ python -m pytest", (230, 240, 245)), ("======================= test session starts =======================", MUTED)]
    done = 0
    for name in sorted(per_file, key=lambda n: ({"unit": 0, "integration": 1, "acceptance": 2}[n.split(".")[1]], n)):
        marks = "".join(per_file[name])
        done += len(marks)
        path = name.replace(".", "/") + ".py"
        TERMINAL.append((f"{path:<48}{marks:<14}[{round(100 * done / TEST_TOTAL):>3}%]", ok))
    TERMINAL.append(("", MUTED))
    TERMINAL.append((f"======================== {TEST_TOTAL} passed ========================", (120, 230, 160)))
    TERMINAL.append((f"coverage: {TEST_COVERAGE} % of src/   ·   unit + integration + acceptance", MUTED))
    # 500-order stress test: real plan returned by the API for data/BDIADelivery_prueba_500_mitad_frio.csv
    PLAN500.update(json.loads((ASSETS / "uc3_plan.json").read_text(encoding="utf-8")))
    kp = PLAN500["kpis"]
    UC3.update({"fleet": str(kp["fleet"]), "mix": f"{kp['fleet_refrigerated']} + {kp['fleet_conventional']}", "cost": money(kp["cost"])})


# ----------------------------------------------------------------------------- main
def main() -> None:
    global LANG, ASSETS
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang", choices=("en", "es"), default="en")
    parser.add_argument("--assets", type=Path, default=ASSETS)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--work", type=Path, default=None, help="folder for the narration and timeline files")
    parser.add_argument("--still", default=None, help="scene:fraction pairs, comma separated, rendered as PNG to --work and exit")
    parser.add_argument("--part", type=int, choices=(1, 2), default=None, help="render only one part")
    args = parser.parse_args()
    LANG, ASSETS = args.lang, args.assets
    work = args.work or (ROOT / "docs" / "video" / "_work" / LANG)
    out = args.out or (ROOT / "docs" / "video" / f"IA_Delivery_Demo_{LANG.upper()}.mp4")
    load_real_data()

    scenes = [s for s in SCENES if args.part is None or s["part"] == args.part]
    for s in scenes:
        s["say"] = fill_text(s[LANG])
    wavs = synthesise([s["say"] for s in scenes], work)
    t0, timeline = 0.0, []
    audio_len = []
    for s, wav in zip(scenes, wavs):
        data, rate = read_wav(wav)
        audio_len.append(len(data) / rate)
        s["audio"] = (data, rate)
        s["dur"] = max(s["min"], LEAD + len(data) / rate + TAIL)
        s["start"] = t0
        t0 += s["dur"] - OVERLAP
    total = t0 + OVERLAP
    print(f"{LANG}: {len(scenes)} scenes, {total:.1f} s, narration {sum(audio_len):.1f} s", flush=True)

    # narration track
    sr = 44100
    track = np.zeros(int(total * sr) + sr, dtype=np.float32)
    for s in scenes:
        data, rate = s["audio"]
        resampled = np.interp(np.arange(0, len(data) * sr / rate) * rate / sr, np.arange(len(data)), data).astype(np.float32)
        begin = int((s["start"] + LEAD) * sr)
        track[begin:begin + len(resampled)] += resampled * 0.92
        s["subs"] = []
        chunks = split_subtitles(s["say"])
        weights = np.array([max(len(c), 1) for c in chunks], dtype=float)
        edges = np.concatenate([[0], np.cumsum(weights) / weights.sum()]) * (len(data) / rate)
        for c, a, b in zip(chunks, edges[:-1], edges[1:]):
            s["subs"].append((c, s["start"] + LEAD + a, s["start"] + LEAD + b))
    work.mkdir(parents=True, exist_ok=True)
    wav_path = work / "narration.wav"
    with wave.open(str(wav_path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes((np.clip(track, -1, 1) * 32767).astype(np.int16).tobytes())
    srt = []
    n = 0
    for s in scenes:
        for c, a, b in s["subs"]:
            n += 1
            srt.append(f"{n}\n{stamp(a)} --> {stamp(b)}\n{c}\n")
    (out.with_suffix(".srt")).parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".srt").write_text("\n".join(srt), encoding="utf-8")

    background = make_background()

    def frame_at(T: float) -> Image.Image:
        active = [s for s in scenes if s["start"] <= T < s["start"] + s["dur"]] or [scenes[-1]]
        canvases = []
        for s in active:
            img = background.copy()
            s["draw"](img, T - s["start"], s["dur"])
            canvases.append((s, img))
        img = canvases[0][1]
        if len(canvases) > 1:
            blend = ease((T - canvases[1][0]["start"]) / OVERLAP)
            img = Image.blend(canvases[0][1], canvases[1][1], blend)
        for s in active:
            for c, a, b in s["subs"]:
                if a - 0.05 <= T <= b:
                    k = min(1.0, (T - a + 0.05) / 0.2, (b - T) / 0.12 + 0.2)
                    layer = subtitle_layer(c)
                    alpha = layer.split()[3].point(lambda v, k=k: int(v * max(0.0, min(k, 1.0))))
                    img.paste(layer.convert("RGB"), ((W - layer.width) // 2, 1080 - layer.height - 34), alpha)
        fade = min(T / 0.5, (total - T) / 0.9, 1.0)
        if fade < 1.0:
            img = Image.blend(Image.new("RGB", (W, H), (4, 10, 14)), img, max(fade, 0.0))
        return img

    if args.still:
        for item in args.still.split(","):
            key, fraction = item.split(":")
            s = next(s for s in scenes if s["key"] == key)
            frame_at(s["start"] + float(fraction) * s["dur"]).save(work / f"still_{key}_{fraction}.png")
            print("still", key, fraction)
        return

    ffmpeg = find_ffmpeg()
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(wav_path), "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-shortest", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    frames = int(total * FPS)
    for i in range(frames):
        proc.stdin.write(frame_at(i / FPS).tobytes())
        if i % 240 == 0:
            print(f"frame {i}/{frames}", flush=True)
    proc.stdin.close()
    proc.wait()
    print("written", out, f"{out.stat().st_size / 1e6:.1f} MB")


def fill_text(s: str) -> str:
    return s.format(total=TEST_TOTAL, coverage=str(TEST_COVERAGE).replace(".", "," if LANG == "es" else "."))


def stamp(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def find_ffmpeg() -> str:
    import os
    import shutil
    if os.environ.get("FFMPEG"):
        return os.environ["FFMPEG"]
    if shutil.which("ffmpeg"):
        return "ffmpeg"
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        sys.exit("ffmpeg not found: install it or run `pip install imageio-ffmpeg`")


if __name__ == "__main__":
    main()
