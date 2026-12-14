"""SpacePilot-LCD (240 x 64, monochrom): Bildaufbau, Textlayout und Übertragungskodierung.

Protokoll (Feature-Reports, je 8 Byte inkl. Report-ID):
  0x0C [bank, spalte, 0]       Schreibposition setzen (bank 0..7 = 8-Pixel-Streifen)
  0x0D [7 Spaltenbytes]        7 Spalten schreiben, Bit 0 = oberstes Pixel; Position zählt mit
Ein Vollbild braucht ~300 Reports (~2,4 s). Daher werden nur geänderte Spalten übertragen.
Dieses Modul ist plattformunabhängig und wird ohne Gerät getestet.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

W, H = 240, 64
BANKS = H // 8
REP_POS, REP_DATA = 0x0C, 0x0D
CHUNK = 7
LAST_START = W - CHUNK          # 233: letzter Startpunkt, an dem noch 7 Spalten passen


# ------------------------------------------------------------------ Bild <-> Bänke
def image_to_banks(img):
    """PIL-Bild (beliebiger Modus, 240x64) -> bytes(8*240), Bank-weise Spaltenbytes."""
    if img.size != (W, H):
        raise ValueError("Bild muss %dx%d groß sein" % (W, H))
    px = img.convert("1").load()
    out = bytearray(BANKS * W)
    for bank in range(BANKS):
        base = bank * W
        for x in range(W):
            b = 0
            for k in range(8):
                if px[x, bank * 8 + k]:
                    b |= 1 << k
            out[base + x] = b
    return bytes(out)


def banks_to_image(banks):
    img = Image.new("1", (W, H), 0)
    px = img.load()
    for bank in range(BANKS):
        for x in range(W):
            b = banks[bank * W + x]
            for k in range(8):
                if b >> k & 1:
                    px[x, bank * 8 + k] = 1
    return img


# ------------------------------------------------------------------ Kodierung
def encode_updates(old, new):
    """Liste der Feature-Reports, um das Display von `old` (None = unbekannt) auf `new` zu bringen."""
    reports = []
    for bank in range(BANKS):
        base = bank * W
        nb = new[base:base + W]
        if old is None:
            changed = [True] * W
        else:
            ob = old[base:base + W]
            changed = [nb[x] != ob[x] for x in range(W)]
        cursor = None            # Spalte, an der das Gerät als Nächstes schreiben würde
        x = 0
        while x < W:
            try:
                n = changed.index(True, x)
            except ValueError:
                break
            if cursor is not None and cursor <= n < cursor + CHUNK and cursor <= LAST_START:
                start = cursor   # nahtlos weiterschreiben ist billiger als neu positionieren
            else:
                start = min(n, LAST_START)
            if start != cursor:
                reports.append(bytes([REP_POS, bank, start, 0]))
            reports.append(bytes([REP_DATA]) + bytes(nb[start:start + CHUNK]))
            cursor = start + CHUNK
            x = cursor
    return reports


class LcdModel:
    """Simuliert das Display (für Tests): wendet Reports an wie das Gerät."""

    def __init__(self):
        self.mem = bytearray(BANKS * W)
        self.bank = 0
        self.col = 0

    def apply(self, rep):
        if rep[0] == REP_POS:
            self.bank, self.col = rep[1], rep[2]
        elif rep[0] == REP_DATA:
            for b in rep[1:1 + CHUNK]:
                if self.col < W:
                    self.mem[self.bank * W + self.col] = b
                self.col += 1


# ------------------------------------------------------------------ Schriften
_FONT_CACHE = {}


def _font_candidates(bold):
    win = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    if bold:
        names = [os.path.join(win, "tahomabd.ttf"), os.path.join(win, "arialbd.ttf"),
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
    else:
        names = [os.path.join(win, "tahoma.ttf"), os.path.join(win, "arial.ttf"),
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    return names


def font(size, bold=False):
    key = (size, bold)
    if key not in _FONT_CACHE:
        f = None
        for path in _font_candidates(bold):
            if os.path.exists(path):
                try:
                    f = ImageFont.truetype(path, size)
                    break
                except OSError:
                    pass
        if f is None:
            f = ImageFont.load_default()
        _FONT_CACHE[key] = f
    return _FONT_CACHE[key]


def _fit(draw, text, fnt, maxw):
    """Text auf maximale Breite kürzen (mit …)."""
    if draw.textlength(text, font=fnt) <= maxw:
        return text
    while text and draw.textlength(text + "…", font=fnt) > maxw:
        text = text[:-1]
    return text + "…" if text else ""


def _canvas():
    img = Image.new("1", (W, H), 0)
    d = ImageDraw.Draw(img)
    d.fontmode = "1"
    return img, d


# ------------------------------------------------------------------ Bildschirme
def render_status(title, line1="", line2=""):
    img, d = _canvas()
    d.rectangle([0, 0, W - 1, H - 1], outline=1)
    ft, fs = font(15, True), font(11)
    d.text((W // 2, 14), _fit(d, title, ft, W - 8), font=ft, fill=1, anchor="mm")
    d.line([10, 26, W - 11, 26], fill=1)
    d.text((W // 2, 38), _fit(d, line1, fs, W - 8), font=fs, fill=1, anchor="mm")
    d.text((W // 2, 52), _fit(d, line2, fs, W - 8), font=fs, fill=1, anchor="mm")
    return img


def render_labels(app_title, labels, layout="2x3"):
    """Kopfzeile mit Programmname (invertiert) + Beschriftung der Tasten 1-6.

    layout "2x3":   links 1-3, rechts 4-6 (je drei Zeilen)
    layout "3x2":   oben 1-3, unten 4-6 (je drei Spalten)
    layout "pairs": drei Spalten wie die Tasten unter dem Display: 1/2 links, 3/4 Mitte, 5/6 rechts
    """
    labels = (list(labels) + [""] * 6)[:6]
    img, d = _canvas()
    head_h = 13
    d.rectangle([0, 0, W - 1, head_h - 1], fill=1)
    fh, fl, fn = font(11, True), font(11), font(11, True)
    d.text((W // 2, head_h // 2), _fit(d, app_title, fh, W - 6), font=fh, fill=0, anchor="mm")
    if layout == "3x2":
        cols, rows = 3, 2
        order = [(i % 3, i // 3) for i in range(6)]
    elif layout == "pairs":
        cols, rows = 3, 2
        order = [(i // 2, i % 2) for i in range(6)]
    else:
        cols, rows = 2, 3
        order = [(i // 3, i % 3) for i in range(6)]
    cw = W // cols
    rh = (H - head_h) // rows
    for i, (c, r) in enumerate(order):
        x0, y0 = c * cw, head_h + r * rh
        cy = y0 + rh // 2 + 1
        num = str(i + 1)
        d.text((x0 + 3, cy), num, font=fn, fill=1, anchor="lm")
        nx = x0 + 3 + int(d.textlength(num, font=fn)) + 4
        d.text((nx, cy), _fit(d, labels[i] or "–", fl, cw - (nx - x0) - 3), font=fl, fill=1, anchor="lm")
    for c in range(1, cols):
        d.line([c * cw, head_h + 2, c * cw, H - 2], fill=1)
    return img


if __name__ == "__main__":  # Vorschau als PNG
    out = sys.argv[1] if len(sys.argv) > 1 else "lcd_preview.png"
    a = render_labels("FreeCAD", ["Skizze", "Pad", "Pocket", "Fillet", "Messen", "Ansicht"])
    a.resize((W * 3, H * 3), Image.NEAREST).save(out)
    print(out)
