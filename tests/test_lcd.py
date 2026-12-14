import random

from spacepilot_tray import lcd


def _apply(model, reports):
    for r in reports:
        model.apply(r)


def test_full_redraw_matches():
    img = lcd.render_labels("FreeCAD", ["Skizze", "Pad", "Pocket", "Fillet", "Messen", "Ansicht"])
    banks = lcd.image_to_banks(img)
    reps = lcd.encode_updates(None, banks)
    m = lcd.LcdModel()
    _apply(m, reps)
    assert bytes(m.mem) == banks
    assert len(reps) == 8 * 37           # 1+34+1+1 Reports je Bank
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
