"""Build a standalone offline catalog and verify each QR against its payload."""
import base64
import io
import json
from pathlib import Path
import cv2
import numpy as np
import qrcode
from air import DATA, catalog, unpack, PREFIX, search


def render(text):
    reader = cv2.QRCodeDetector()
    for mask in (None, *range(8)):
        img = qrcode.make(text, box_size=8, border=5, mask_pattern=mask)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        png = buf.getvalue()
        pixels = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)
        if all(reader.detectAndDecode(cv2.resize(pixels,(n,n)))[0] == text
               for n in (pixels.shape[0], 232)):
            return "data:image/png;base64," + base64.b64encode(png).decode()
    raise ValueError("QR read-back failed")


def build():
    cards = catalog()
    assert len({c['qr'] for c in cards if not c['variant']}) == 65
    assert len({c['slug'] for c in cards}) == len(cards) == 68
    assert search("Хочу играть Master of Puppets")[0]["slug"] == "master-of-puppets"
    assert search("green day")[0]["artist"] == "Green Day"
    assert search("zzzzzz") == []
    assert cards[0]["blocks"][1]["params"] == dict(Level=85, Tone=84, Drive=10)
    assert cards[0]["blocks"][2]["params"]["Middle"] == 9
    assert [b["on"] for b in cards[0]["blocks"]] == [False, True, True, True, False, False, False]
    assert cards[1]["blocks"][2]["params"]["Gain"] == 55
    assert cards[1]["qr"] != cards[0]["qr"]
    for bad in ("", PREFIX + "AA==", PREFIX + base64.b64encode(bytes(42)).decode()):
        try:
            unpack(bad)
        except ValueError:
            continue
        raise AssertionError("Bad payload accepted")
    for c in cards:
        c['png'] = render(c.pop('qr'))
        c.pop('image')
    template = Path(__file__).with_name('catalog.html').read_text(encoding='utf8')
    data = json.dumps(cards, ensure_ascii=False).replace("<", r"\u003c")
    out = DATA / 'Mighty-Air.html'
    out.write_text(template.replace('/*CARDS*/[]', data), encoding='utf8')
    print(out, len(cards), 'verified QR codes')


if __name__ == '__main__':
    build()
