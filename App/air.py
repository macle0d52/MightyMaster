"""Local read-only Mighty Air lookup. The QR payload is the authoritative source."""
import base64
import json
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "Data"
PREFIX = "nux://MightyAmp:"
EFX = "Touch Wah|U-Vibe|Tremolo|PH 100|ST Singer|T Screamer|Katana|3 Band EQ|Muff Fuzz|Crunch Box|Red Dirt|Morning Drive|Dist One|Rose Comp".split("|")
CONTROLS = ("Type Wow Sense|Rate Depth Mode|Rate Depth|Intensity Rate|Volume Gain Filter|"
            "Level Tone Drive|Boost Volume|Bass Middle Treble|Level Tone Sustain|Level Tone Gain|"
            "Drive Tone Level|Level Tone Drive|Level Tone Drive|Level Sustain").split("|")
AMPS = "Jazz Clean|Deluxe Rvb|Twin Rvb|Class A30|Brit 800|1987 X 50|Fireman HBE|Dual Rect|DIE VH4|AGL|Starlift|MLD|Stageman".split("|")
CABS = "1960A|A212|BS410|DR112|GB412|JZ120|TR212|V412|AGL_DB810|AMP_SV810|MKB_410|TRC_410|G HBird|G J15|M D45|G J200|G J45|T 314|M HD28".split("|")
MOD = ["PH 100","CE-1","ST Chorus","SCF","U-Vibe","Tremolo"]
MOD_KNOBS = ["Intensity Rate","Intensity Depth Rate","Rate Depth Mix","Speed Width Intensity","Rate Depth Mode","Rate Depth"]
DELAY = ["Analog","Digital","Mod Delay","Ping Pong"]
REVERB = ["Room","Hall","Plate","Spring"]
ARTISTS = {
    "master-of-puppets":"Metallica", "boulevard-of-broken-dreams":"Green Day",
    "boulevard-of-broken-dreams-v-2":"Green Day", "highway-to-hell":"AC/DC",
    "smells-like-teen-spirit-clean":"Nirvana", "sweet-childo-mine-intro":"Guns N’ Roses",
    "november-rain-dist":"Guns N’ Roses", "gr-knockin-on-heavens-door-first-solo":"Guns N’ Roses",
    "tj-comfortably-numb-2nd-solo":"Pink Floyd", "still-got-the-blues":"Gary Moore",
    "money-for-nothing":"Dire Straits", "i-could-have-lied":"Red Hot Chili Peppers",
}


def unpack(qr):
    if not qr.startswith(PREFIX):
        raise ValueError("Unsupported URI")
    b = base64.b64decode(qr[len(PREFIX):], validate=True)
    if len(b) != 42 or b[:2] not in (b"\x06\x02", b"\x0b\x02", b"\x06\x01"):
        raise ValueError("Unsupported QR family or version")
    for i, models in [(6, EFX), (11, AMPS), (19, CABS), (22, MOD), (27, DELAY), (32, REVERB)]:
        if b[i] >= len(models):
            raise ValueError(f"Unknown model at offset {i}")
    if any(b[i] not in (0, 1, 127) for i in (2, 5, 10, 18, 21, 26, 31)):
        raise ValueError("Unexpected switch value")
    return b


def decode(qr):
    b = unpack(qr)
    amp = b[11]
    knobs = ["Gain", "Level", "Bass", "Middle", "Treble", "Presence"]
    if amp in (0, 2):
        knobs[-1] = "Bright"
    if amp in (1, 12):
        knobs.pop()
    if amp == 3:
        knobs[3], knobs[5] = "-", "Cut"
    if amp in (9, 10, 11):
        knobs[-1] = "MidFreq"
    if amp == 10:
        knobs[0] = "Contour"

    def block(slot, model, switch, start, names):
        params = {name: b[start+i] for i, name in enumerate(names.split()) if name != "-"}
        return dict(slot=slot, model=model, on=switch is None or bool(b[switch]), params=params)

    blocks = [
        block("GATE", "Noise Gate", 2, 3, "Threshold Sustain"),
        block("EFX", EFX[b[6]], 5, 7, CONTROLS[b[6]]),
        block("AMP", AMPS[amp], None, 12, " ".join(knobs)),
        block("IR", CABS[b[19]], None, 20, "Level"),
        block("MOD", MOD[b[22]], 21, 23, MOD_KNOBS[b[22]]),
        block("DLY", DELAY[b[27]], 26, 28, "Time Repeat Mix"),
        block("RVB", REVERB[b[32]], 31, 33, ["Decay Mix Tone","Decay Mix Damp","Decay Mix","Decay Mix"][b[32]])
    ]
    blocks[3]["params"] = {"Level (dB)": round((b[20]-50)*0.12, 1)}
    return blocks


def rhythm(qr):
    """One experimental alternative. Preserve the source family, reserved and bypassed fields."""
    b = bytearray(unpack(qr))
    if (b[:2], b[6], b[11], b[19]) != (b"\x06\x02", 5, 7, 4):
        raise ValueError("Unexpected reference patch")
    b[2:5] = bytes([1, 32, 55])
    b[7:10] = bytes([75, 56, 7])
    b[12:18] = bytes([55, 35, 44, 32, 62, 46])
    b[20] = 50
    return PREFIX + base64.b64encode(b).decode("ascii")


def catalog():
    cards = json.loads((DATA / "air-20261227.json").read_text(encoding="utf8"))["cards"]
    unique = {}
    for card in cards:
        slug = card["source"].split("/")[-2]
        card.update(slug=slug, artist=ARTISTS.get(slug,""), variant=False)
        card["duplicate"] = unique.get(card["qr"])
        unique.setdefault(card["qr"], card["title"])
    ref = next(c for c in cards if c["slug"] == "master-of-puppets")
    alt = dict(ref, slug="local-rhythm", variant=True, author="LocalAI", qr=rhythm(ref["qr"]))
    cards = [ref, alt] + [c for c in cards if c != ref]
    base = next(c for c in cards if c["slug"] == "jk-crunchy-rock")
    patch = bytearray(unpack(base["qr"]))
    if (AMPS[patch[11]], CABS[patch[19]]) != ("Dual Rect", "V412"):
        raise ValueError("Unexpected JK Crunchy Rock amp or cabinet")
    patch[12:18] = bytes([46, 73, 42, 72, 58, 55])
    patch[5] = patch[26] = patch[31] = 0  # Bypass boost, delay and reverb.
    cards.append(dict(base, slug="american-idiot", title="American Idiot", artist="Green Day",
                      author="LocalAI", variant=True, duplicate=None,
                      qr=PREFIX + base64.b64encode(patch).decode("ascii")))
    for c in cards:
        c["blocks"] = decode(c["qr"])
        c["header"] = list(unpack(c["qr"])[:2])
    return cards


def search(query, limit=5):
    tokens = set(re.findall(r"\w+", query.casefold()))
    scores = []
    for c in catalog():
        terms = " ".join([c["artist"], c["title"], c["author"], c["slug"],
                          *(b["model"] for b in c["blocks"] if b["on"])]).casefold()
        score = sum(len(t) for t in tokens.intersection(re.findall(r"\w+", terms)) if len(t) > 1)
        if score:
            scores.append((score, c))
    return [c for _, c in sorted(scores, key=lambda x: -x[0])[:limit]]


if __name__ == "__main__":
    print(json.dumps(search(" ".join(sys.argv[1:])), ensure_ascii=False, indent=2))
