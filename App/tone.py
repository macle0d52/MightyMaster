"""Resolve catalog references and verify individual QR control edits."""
import base64
import re

from air import PREFIX, catalog, decode, unpack

KNOBS = {"gain": (2, "Gain", 12), "level": (2, "Level", 13), "bass": (2, "Bass", 14),
         "middle": (2, "Middle", 15), "treble": (2, "Treble", 16), "presence": (2, "Presence", 17),
         "threshold": (0, "Threshold", 3), "delay": (5, "Mix", 30)}
KNOBS["drive"] = (1, "Drive", None)
KNOBS["tone"] = (1, "Tone", None)
KNOBS["reverb"] = (6, "Mix", 34)


def resolve(ref):
    if not isinstance(ref, str) or len(ref) > 200:
        raise ValueError("Invalid preset reference")
    slug, *edits = ref.split("~")
    card = next((c for c in catalog() if c["slug"] == slug), None)
    if not card:
        raise ValueError("Unknown preset reference.")
    if len(edits) > 10 or (edits and card["header"][1] != 2):
        raise ValueError("Only v2 references with up to ten edits are supported")
    changes = []
    for edit in edits:
        match = re.fullmatch(r"([a-z]+)(100|[1-9]?[0-9])", edit)
        if not match or match[1] not in KNOBS:
            raise ValueError("Unsupported control or value. Use 0–100.")
        key, value = match[1], int(match[2])
        index, name, offset = KNOBS[key]
        block = card["blocks"][index]
        if not block["on"] or name not in block["params"]:
            raise ValueError("Control is absent or bypassed. Do not change other slots.")
        if offset is None:
            offset = 7 + list(block["params"]).index(name)
        data = bytearray(unpack(card["qr"]))
        old = block["params"][name]
        if data[offset] != old:
            raise ValueError("Unexpected control mapping")
        if old == value:
            raise ValueError("No change. Use the existing preset.")
        data[offset] = value
        qr = PREFIX + base64.b64encode(data).decode("ascii")
        blocks = decode(qr)
        if blocks[index]["params"].get(name) != value:
            raise ValueError("Control verification failed")
        card.update(qr=qr, blocks=blocks)
        changes.append(f"{block['slot']} {name} {old} → {value}")
    card.update(ref=ref, changes=changes)
    return card
