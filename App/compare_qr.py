"""Inspect one local export. Read the clipboard only when explicitly requested."""
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageGrab

from air import catalog, decode, unpack

# Optional local reader for dense Pro/Space QR images. Keep OpenCV as fallback.
try:
    import zxingcpp
except ImportError:
    zxingcpp = None


def read_payload(path):
    source = Image.open(path) if path else ImageGrab.grabclipboard()
    if not isinstance(source, Image.Image):
        raise ValueError("Copy a QR image or drag the image file onto Compare-QR.bat.")
    with source as image:
        if image.width * image.height > 24_000_000:
            raise ValueError("This image is too large. Crop it around the QR code.")
        pixels = np.asarray(image.convert("L"))
    if zxingcpp is not None:
        codes = zxingcpp.read_barcodes(pixels, formats=zxingcpp.BarcodeFormat.QRCode)
        if len(codes)>1:
            raise ValueError("Use a single QR code.")
        if codes:
            return codes[0].text
    reader = cv2.QRCodeDetector()
    for scale in (1, 2 if max(pixels.shape) <= 1000 else 0.5):
        view = pixels if scale == 1 else cv2.resize(pixels, None, fx=scale, fy=scale)
        qr = reader.detectAndDecode(view)[0]
        if qr:
            return qr
    raise ValueError("Could not read the QR code. Use a single clear code with a white border.")


def read_qr(path):
    qr = read_payload(path)
    unpack(qr)
    return qr


def settings(blocks):
    result = {}
    for b in blocks:
        result[b["slot"]] = b["model"] + (" ON" if b["on"] else " OFF")
        for key, value in b["params"].items():
            result[b["slot"] + " " + key] = value
    return result


def compare(qr):
    raw, blocks = unpack(qr), decode(qr)
    current = settings(blocks)
    print(f"Mighty Plug/Air · QR {raw[0]}/{raw[1]}")
    for b in blocks:
        params = ", ".join(f"{k} {v}" for k, v in b["params"].items())
        print(f"{b['slot']:4} {b['model']}  " + (params if b["on"] else "OFF"))
    print("\nAMP Level belongs to the preset. Check the overall Volume in Mightier Amp.")
    for card in catalog():
        original = unpack(card["qr"])
        if raw != original and card["slug"] not in ("master-of-puppets", "local-rhythm"):
            continue
        print(f"\n{card['title']} · {card['author']}")
        if raw == original:
            print("All 42 bytes match.")
            continue
        ref = settings(card["blocks"])
        changes = [f"{k} {ref.get(k, '—')} → {current.get(k, '—')}"
                   for k in dict.fromkeys([*ref, *current]) if ref.get(k) != current.get(k)]
        print("Catalog → export: " + (", ".join(changes) or "all controls match"))
        print("Changed bytes (zero-based offsets): " + ", ".join(
            f"{i} ({a}→{b})" for i, (a, b) in enumerate(zip(original, raw)) if a != b))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Provide the path to a QR image.")
    try:
        compare(read_qr(sys.argv[1]))
    except (ValueError, OSError, cv2.error, Image.DecompressionBombError) as exc:
        sys.exit(f"Could not read the QR code — {exc}")
