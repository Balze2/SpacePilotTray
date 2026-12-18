"""SpacePilot-LCD (240 x 64, monochrom): Bildaufbau, Textlayout und Übertragungskodierung.

Protokoll (Feature-Reports, je 8 Byte inkl. Report-ID):
  0x0C [bank, spalte, 0]       Schreibposition setzen (bank 0..7 = 8-Pixel-Streifen)
  0x0D [7 Spaltenbytes]        7 Spalten schreiben, Bit 0 = oberstes Pixel; Position zählt mit
  0x0E [n1,p1,n2,p2,n3,p3]     gepackt: Muster p1 n1-mal, dann p2 n2-mal, dann p3 n3-mal (n >= 1)
Jeder Report kostet ~8 ms (Low-Speed-USB). Übertragen werden nur geänderte Spalten; je Bank sucht
encode_updates die Folge mit den wenigsten Reports (Positionieren, gepackt, ungepackt).
Dieses Modul ist plattformunabhängig und wird ohne Gerät getestet.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

W, H = 240, 64
BANKS = H // 8
REP_POS, REP_DATA, REP_PACKED = 0x0C, 0x0D, 0x0E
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
def encode_updates(old, new, packed=True):
    """Liste der Feature-Reports, um das Display von `old` (None = unbekannt) auf `new` zu bringen."""
    reports = []
    for bank in range(BANKS):
        base = bank * W
        nb = bytes(new[base:base + W])
        if old is None:
            changed = [True] * W
        else:
            ob = old[base:base + W]
            changed = [nb[x] != ob[x] for x in range(W)]
        if not any(changed):
            continue
        if packed:
            reports.extend(_encode_bank_optimal(bank, nb, changed))
        else:
            reports.extend(_encode_bank_simple(bank, nb, changed))
    return reports


def _encode_bank_simple(bank, nb, changed):
    """Nur ungepackte Reports (Verhalten bis 0.6.0)."""
    reports, cursor, x = [], None, 0
    while x < W:
        try:
            n = changed.index(True, x)
        except ValueError:
            break
        if cursor is not None and cursor <= n < cursor + CHUNK and cursor <= LAST_START:
            start = cursor
        else:
            start = min(n, LAST_START)
        if start != cursor:
            reports.append(bytes([REP_POS, bank, start, 0]))
        reports.append(bytes([REP_DATA]) + nb[start:start + CHUNK])
        cursor = start + CHUNK
        x = cursor
    return reports


def _runs_from(nb, x, max_runs=3):
    """Längen der ersten max_runs Läufe gleicher Spaltenbytes ab x."""
    runs, i = [], x
    while i < W and len(runs) < max_runs:
        j = i + 1
        while j < W and nb[j] == nb[i]:
            j += 1
        runs.append(j - i)
        i = j
    return runs


def _packed_report(nb, x, k):
    """Gepackter Report für die Spalten x..x+k-1 (k >= 3) mit genau drei Paaren (alle n >= 1)."""
    pairs, i = [], x
    while i < x + k:
        j = i + 1
        while j < x + k and nb[j] == nb[i]:
            j += 1
        pairs.append([j - i, nb[i]])
        i = j
    assert len(pairs) <= 3
    while len(pairs) < 3:                       # Läufe teilen, damit nie ein Paar mit n = 0 entsteht
        idx = max(range(len(pairs)), key=lambda t: pairs[t][0])
        n, p = pairs[idx]
        pairs[idx:idx + 1] = [[n - 1, p], [1, p]]
    out = [REP_PACKED]
    for n, p in pairs:
        out += [n, p]
    return bytes(out)


def _encode_bank_optimal(bank, nb, changed):
    """Kürzeste Reportfolge für eine Bank (dynamische Programmierung über die Cursorposition).

    Schritte ab Cursor x: ungepackt (7 Spalten), gepackt (3 bis Ende des 3. Laufs, an Laufgrenzen),
    oder neu positionieren auf eine Spalte <= nächste geänderte Spalte.
    """
    nxt = [W] * (W + 1)                          # nächste geänderte Spalte >= x
    for x in range(W - 1, -1, -1):
        nxt[x] = x if changed[x] else nxt[x + 1]

    INF = 10 ** 9
    cost = [INF] * (W + 1)                       # Reports, um ab Cursor x alles Geänderte zu schreiben
    step = [None] * (W + 1)
    cost[W] = 0 if nxt[W] == W else INF

    def jump_targets(n):
        return sorted({min(n, LAST_START), min(n, W - 3), n} - {W})

    for x in range(W - 1, -1, -1):
        if nxt[x] == W:
            cost[x], step[x] = 0, ("done",)
            continue
        best, choice = INF, None
        if x <= LAST_START and cost[x + CHUNK] + 1 < best:
            best, choice = cost[x + CHUNK] + 1, ("raw", CHUNK)
        runs = _runs_from(nb, x)
        acc = 0
        for r in runs:
            acc += r
            for k in {acc, max(3, acc)}:
                if 3 <= k <= W - x and cost[x + k] + 1 < best:
                    best, choice = cost[x + k] + 1, ("packed", k)
        n = nxt[x]
        if n > x:                                # Lücke überspringen
            for y in jump_targets(n):
                if y > x and cost[y] + 1 < best:
                    best, choice = cost[y] + 1, ("pos", y)
        cost[x], step[x] = best, choice

    # Start: Cursor unbekannt -> immer zuerst positionieren
    n0 = nxt[0]
    start = min(jump_targets(n0), key=lambda y: cost[y])
    reports, x = [bytes([REP_POS, bank, start, 0])], start
    while step[x] and step[x][0] != "done":
        kind, arg = step[x]
        if kind == "raw":
            reports.append(bytes([REP_DATA]) + nb[x:x + CHUNK])
            x += CHUNK
        elif kind == "packed":
            reports.append(_packed_report(nb, x, arg))
            x += arg
        else:
            reports.append(bytes([REP_POS, bank, arg, 0]))
            x = arg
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
                self._put(b)
        elif rep[0] == REP_PACKED:
            for i in range(1, len(rep) - 1, 2):
                for _ in range(rep[i]):
                    self._put(rep[i + 1])

    def _put(self, b):
        if self.col >= W:
            raise AssertionError("Schreiben über das Zeilenende (Bank %d)" % self.bank)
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
