import random

from spacepilot_tray import lcd


def _apply(model, reports):
    for r in reports:
        model.apply(r)


def test_full_redraw_matches():
    img = lcd.render_labels("FreeCAD", ["Skizze", "Pad", "Pocket", "Fillet", "Messen", "Ansicht"])
    banks = lcd.image_to_banks(img)
    raw = lcd.encode_updates(None, banks, packed=False)
    assert len(raw) == 8 * 37            # ungepackt: 1+34+1+1 Reports je Bank
    reps = lcd.encode_updates(None, banks)
    m = lcd.LcdModel()
    _apply(m, reps)
    assert bytes(m.mem) == banks
    assert len(reps) < len(raw) * 0.6    # gepackt deutlich weniger
    assert all(len(r) <= 8 for r in reps)


def test_single_pixel_change_is_cheap():
    a = lcd.image_to_banks(lcd.render_status("A", "b", "c"))
    b = bytearray(a)
    b[3 * lcd.W + 100] ^= 0x10
    reps = lcd.encode_updates(a, bytes(b))
    assert len(reps) == 2


def test_random_diffs_reach_target():
    rnd = random.Random(1)
    m = lcd.LcdModel()
    cur = bytes(lcd.BANKS * lcd.W)
    _apply(m, lcd.encode_updates(None, cur))
    for _ in range(200):
        nxt = bytearray(cur)
        for _ in range(rnd.randint(1, 40)):
            nxt[rnd.randrange(len(nxt))] = rnd.randrange(256)
        _apply(m, lcd.encode_updates(cur, bytes(nxt)))
        assert bytes(m.mem) == bytes(nxt)
        cur = bytes(nxt)


def test_label_change_cheaper_than_full():
    a = lcd.image_to_banks(lcd.render_labels("FreeCAD", ["Skizze", "Pad", "", "", "", ""]))
    b = lcd.image_to_banks(lcd.render_labels("FreeCAD", ["Skizze", "Pocket", "", "", "", ""]))
    assert len(lcd.encode_updates(a, b)) < 296 // 4


def test_image_roundtrip():
    img = lcd.render_status("Test", "Zeile 1", "Zeile 2")
    assert lcd.banks_to_image(lcd.image_to_banks(img)).tobytes() == img.convert("1").tobytes()


def test_long_text_is_truncated():
    img = lcd.render_labels("X" * 200, ["sehr langer Befehlsname " * 3] * 6, "3x2")
    assert img.size == (240, 64)


def test_pairs_layout():
    img = lcd.render_labels("FreeCAD", ["New", "Open", "Save", "Prefs", "Roll", "Undo"], "pairs")
    assert img.size == (240, 64)


def _check_reports(reps):
    for r in reps:
        assert len(r) <= 8
        if r[0] == lcd.REP_PACKED:
            assert len(r) == 7 and all(r[i] >= 1 for i in (1, 3, 5)), r   # nie ein Paar mit n = 0
        if r[0] == lcd.REP_POS:
            assert 0 <= r[1] < 8 and 0 <= r[2] < lcd.W


def test_packed_random_frames_and_diffs():
    import random
    rnd = random.Random(7)
    m = lcd.LcdModel()
    cur = None
    for i in range(150):
        if i % 3 == 0:          # Bilder mit Läufen (wie Text/Leerflächen)
            nxt = bytearray()
            while len(nxt) < lcd.BANKS * lcd.W:
                nxt += bytes([rnd.choice((0, 0, 0, 255, rnd.randrange(256)))]) * rnd.randint(1, 30)
            nxt = bytes(nxt[:lcd.BANKS * lcd.W])
        else:                   # kleine Änderungen, auch am Zeilenende
            nxt = bytearray(cur)
            for _ in range(rnd.randint(1, 20)):
                nxt[rnd.randrange(len(nxt))] = rnd.randrange(256)
            nxt[lcd.W - 1] ^= rnd.randrange(2)
            nxt = bytes(nxt)
        reps = lcd.encode_updates(cur, nxt)
        _check_reports(reps)
        _apply(m, reps)
        assert bytes(m.mem) == nxt
        cur = nxt


def test_packed_never_worse_than_raw():
    screens = [lcd.render_status("A", "b", "c"),
               lcd.render_labels("FreeCAD - Sketcher", ["Dimension", "Radialmenü", "", "Leave", "Roll", "Undo"]),
               lcd.render_labels("FreeCAD", ["New", "Open...", "Save As...", "Preferences", "Roll", "Undo"])]
    banks = [lcd.image_to_banks(i) for i in screens]
    for a in [None] + banks:
        for b in banks:
            assert len(lcd.encode_updates(a, b)) <= len(lcd.encode_updates(a, b, packed=False))


def test_status_flash_is_much_faster():
    lab = lcd.image_to_banks(lcd.render_labels("FreeCAD", ["New", "Open...", "Save As...", "Prefs", "Roll", "Undo"]))
    st = lcd.image_to_banks(lcd.render_status("Empfindlichkeit 125 %", "Stufe 5 von 8", ""))
    assert len(lcd.encode_updates(lab, st)) < 0.5 * len(lcd.encode_updates(lab, st, packed=False))
