"""Local tone lookup and reversible single-control presets."""
import hashlib
import html
from datetime import datetime, timezone

# BEGIN LOCAL IMPORTS
from air import DATA, EFX, AMPS, CABS, MOD, DELAY, REVERB, catalog, unpack, decode, PREFIX
from build import render
import re
import json
import base64
# END LOCAL IMPORTS

GUITAR = "Epiphone Prophecy Les Paul Custom Plus GX · stock Gibson"
ALIASES = {"greenday": "green day", "mop": "master of puppets", "мастер оф паппетс": "master of puppets",
           "металлика": "metallica", "грин дей": "green day", "нирвана": "nirvana",
           "локальный": "localai", "sweet child o mine": "sweet childo mine"}
STYLES = {"thrash": "master-of-puppets", "metal": "diezel-vh4-for-metalcore",
          "rock": "jk-crunchy-rock", "clean": "clean-soda", "lead": "sonido-lead",
          "blues": "cold-blues", "rhythm": "jk-crunchy-rock"}
# Starting points only. No claim about the artist's signal chain.
RHYTHM_HINTS = {"enter sandman": "master-of-puppets", "battery": "master-of-puppets",
                "basket case": "jk-crunchy-rock"}
OUTPUTS = ("speakers", "hd650")
KNOBS = {"gain": (2, "Gain", 12), "level": (2, "Level", 13), "bass": (2, "Bass", 14),
         "middle": (2, "Middle", 15), "treble": (2, "Treble", 16), "presence": (2, "Presence", 17),
         "threshold": (0, "Threshold", 3), "delay": (5, "Mix", 30)}
KNOBS["drive"] = (1, "Drive", None)
KNOBS["tone"] = (1, "Tone", None)
KNOBS["reverb"] = (6, "Mix", 34)


def norm(text):
    text = " ".join(re.findall(r"[^\W_]+", text.casefold()))
    for alias, name in ALIASES.items():
        text = re.sub(r"\b" + alias + r"\b", name, text)
    return text


NUMB_SOLOS = ("tj-comfortably-numb-2nd-solo", "4-pink-floyd-comfortably-numb-solo")


def find(query, style=""):
    cards = catalog()
    q = norm(query)
    if not q or len(q) > 180:
        return "missing", []
    if q in {"comfortably numb", "pink floyd comfortably numb", "comfortably numb pink floyd",
             "numb pink floyd", "pink floyd numb"}:
        return "exact", [c for c in cards if c["slug"] in NUMB_SOLOS]
    direct = [c for c in cards if query.strip().casefold() == c["slug"] or
              q in {norm(c["title"]), norm(c["artist"] + " " + c["title"])}]
    if direct:
        versions = [c for c in cards if c not in direct and
                    any(norm(c["title"]).startswith(norm(d["title"]) + " v ") for d in direct)]
        return "exact", direct + versions
    hits = []
    for c in cards:
        name, artist = norm(c["title"]), norm(c["artist"])
        forms = {name, (artist + " " + name).strip(), norm(c["slug"])}
        if c["variant"]:
            forms.add("localai")
        if artist:
            forms.add(artist)
        if any(f == q or (" " + q + " ") in (" " + f + " ") for f in forms):
            hits.append(c)
    if hits:
        return "related", hits[:5]
    fallback = STYLES.get(style)
    if style in ("", "rhythm", "metal", "thrash", "rock") and q in RHYTHM_HINTS:
        fallback = RHYTHM_HINTS[q]
    if fallback:
        return "style_only", [next(c for c in cards if c["slug"] == fallback)]
    return "missing", []


def resolve(ref):
    if not isinstance(ref, str) or len(ref) > 200:
        raise ValueError("Invalid preset reference")
    slug, *edits = ref.split("~")
    card = next((c for c in catalog() if c["slug"] == slug), None)
    if not card:
        raise ValueError("Unknown reference. Use tone_lookup first.")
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


def summary(c):
    song = {"song": "Comfortably Numb", "section": "solo", "artist": "Pink Floyd"} if c["slug"] in NUMB_SOLOS else {"artist": c["artist"]}
    return dict(ref=c.get("ref", c["slug"]), title=c["title"], **song,
                origin="experimental" if c["variant"] or c.get("changes") else "community",
                author=c["author"], amp=c["blocks"][2]["model"])


def card_result(ref, output=""):
    from fastapi.responses import HTMLResponse
    if output and output not in OUTPUTS:
        raise ValueError("Use speakers or hd650")
    c = resolve(ref)
    active = {b["slot"]: dict(model=b["model"], **b["params"]) for b in c["blocks"] if b["on"]}
    info = dict(**summary(c), source=c["source"], active=active, changes=c["changes"],
                early_header=c["header"][1] == 1, qr="embedded", output=output or "unspecified")
    if output:
        info["listening_setup"] = "Same QR and settings for both outputs. This label only selects listening notes. No speaker or headphone tuning was applied."
        info["observations"] = notes(ref, output)
    from urllib.parse import urlencode
    esc = html.escape
    url = "http://127.0.0.1:8769/chat?" + urlencode({"ref": ref})
    actions = [("Open in Editor", url)]
    if not info["early_header"]:
        actions.append(("Compare", url + "&action=compare"))
        setup = f"&output={output}" if output else ""
        actions.append(("Save to Library", url + "&action=save" + setup))
    links = "".join(f'<a href="{esc(href)}" target="_blank" rel="noopener noreferrer">{name}</a>'
                    for name, href in actions)
    origin = "Experimental preset" if info["origin"] == "experimental" else "Community preset"
    label = {"speakers": "Built-in speakers", "hd650": "HD 650", "": "Mighty Air"}[output]
    rows = []
    for slot, params in active.items():
        values = " · ".join(f"{k} <b>{v}</b>" for k,v in params.items() if k != "model")
        rows.append(f'<div class="block"><small>{slot}</small><div><strong>{esc(params["model"])}</strong><div>{values}</div></div></div>')
    change = esc(" · ".join(c["changes"][-3:]))
    if info["early_header"]:
        change += " Early QR format. Check the controls in Mightier Amp."
    png = render(c["qr"])
    doc = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#13181d;color:#f7f6f2;font:14px/1.48 system-ui;border-radius:16px;padding:18px}}
main{{display:grid;grid-template-columns:1fr 232px;gap:18px}}section{{min-width:0}}
small,code{{color:#ffb669;font:600 12px/1.5 monospace;overflow-wrap:anywhere}}
h2{{margin:5px 0;font-size:22px;line-height:1.18}}.block{{display:grid;grid-template-columns:48px 1fr;border-top:1px solid #383e44;margin-top:9px;padding-top:9px;color:#b5c0cb;font-size:13px}}
.block small{{color:#84debf}}strong,b{{color:white}}strong{{font-size:15px}}
img{{display:block;width:100%;max-width:232px;margin:auto;border-radius:10px;image-rendering:pixelated}}
aside{{text-align:center}}footer{{color:#c4cdd4;margin-top:12px;font-size:12px}}p{{color:#ffcf98;margin:6px 0}}
nav{{display:flex;flex-wrap:wrap;gap:8px;margin-top:13px}}
a{{color:#84debf;border:1px solid #427367;padding:7px 12px;border-radius:9px;font-size:13px;font-weight:600;text-decoration:none}}
a:first-child,a:hover,a:focus-visible{{background:#84debf;color:#10191a}}
@media(max-width:560px){{main{{grid-template-columns:1fr}}}}
</style><main><section><small>{origin} · {label}</small><h2>{esc(c['title'])}</h2>
{esc(c['author'])}<p>{change}</p>{''.join(rows)}</section><aside>
<img src="{png}" alt="Scan with Mightier Amp"><code>{esc(ref)}</code></aside></main>
<footer>Turn down Volume before importing. Check it again after scanning. AMP Level sets the volume of this preset.</footer>
<nav aria-label="Preset actions">{links}</nav>
<script>
function reportHeight() {{
  const height = Math.ceil(document.body.getBoundingClientRect().height);
  window.parent.postMessage({{type: "iframe:height", height}}, "*");
}}
new ResizeObserver(reportHeight).observe(document.body);
window.addEventListener("load", reportHeight);
</script></html>"""
    return HTMLResponse(doc, headers={"Content-Disposition": "inline"}), info

GUIDE = {
    "gate": ("GATE", "Noise Gate", "The gate cuts noise between notes. Raise Threshold a little at a time. Back it off if soft notes disappear or sustained notes cut out early."),
    "compressor": ("EFX", "Rose Comp", "A compressor evens out loud and soft notes. More Sustain can also bring up background noise. Match the volume with Level, then alternate soft and hard pick strokes."),
    "boost": ("EFX", "T Screamer", "Keep Drive low and raise Level to push the amp into overdrive. This can tighten the low end. Use Tone to adjust brightness. Listen for clearer palm-muted notes."),
    "distortion": ("EFX", "Dist One / Crunch Box", "These pedals add distortion before the amp. If fast notes blur together, try lowering AMP Gain first."),
    "eq": ("EFX", "3 Band EQ", "This EQ shapes the signal before it reaches the amp, so it also changes how the amp distorts. If another pedal occupies EFX, try the amp EQ."),
    "amp": ("AMP", "Gain / Level", "Gain controls how hard you drive the amp. Use Level to match the loudness of different presets. The Volume slider in Mightier Amp controls overall loudness."),
    "ir": ("IR", "Cabinet", "An impulse response shapes the sound of the speaker cabinet. Compare cabinets at the same loudness before making large changes to Treble."),
    "mod": ("MOD", "Modulation", "Modulation changes the sound over time. On Tremolo, Rate sets the speed of the pulse and Depth sets how much the volume changes."),
    "delay": ("DLY", "Delay", "Delay creates echoes. Repeat controls how long they keep going. Mix controls how loud they are. The QR stores Time as a code, so check the app for the actual delay time."),
    "reverb": ("RVB", "Reverb", "Reverb adds a sense of space. Decay controls how long the tail lasts. Mix controls how much reverb you hear. Lower Mix if the pick attack gets lost."),
}


def explain(topic):
    key = norm(topic)
    aliases = {"noise gate":"gate", "гейт":"gate", "rose comp":"compressor", "компрессор":"compressor",
               "t screamer":"boost", "overdrive":"boost", "овердрайв":"boost", "дисторшн":"distortion",
               "dist one":"distortion", "crunch box":"distortion", "3 band eq":"eq", "эквалайзер":"eq",
               "gain":"amp", "level":"amp", "volume":"amp", "кабинет":"ir", "tremolo":"mod",
               "dly":"delay", "дилей":"delay", "rvb":"reverb", "реверберация":"reverb"}
    item = GUIDE.get(aliases.get(key,key))
    if not item:
        return {"topics": list(GUIDE)}
    slot, model, advice = item
    result = dict(slot=slot, example=model, advice=advice)
    if slot == "EFX":
        result["constraint"] = "Only one EFX at once, including Rose Comp, T Screamer, distortion or 3 Band EQ."
    result["choices"] = {"EFX":EFX,"AMP":AMPS,"IR":CABS,"MOD":MOD,"DLY":DELAY,"RVB":REVERB}.get(slot,[model])
    return result


def folder(ref, output):
    if output not in OUTPUTS:
        raise ValueError("Choose speakers or hd650")
    return DATA / "Feedback" / output / hashlib.sha256(ref.encode()).hexdigest()


def history(ref, output):
    path = folder(ref, output)
    entries = []
    for f in path.glob("*.json"):
        try:
            entries.append(json.loads(f.read_text(encoding="utf8")))
        except json.JSONDecodeError:
            continue
    return sorted(entries, key=lambda e: e["utc"], reverse=True)[:5]


def remember(ref, output, note, section, pickup, rating, messages, metadata):
    c = resolve(ref)
    path = folder(ref, output)
    text = next((m.get("content") for m in reversed(messages or []) if m.get("role")=="user"), "")
    if isinstance(text, list):
        text = " ".join(x.get("text","") for x in text if x.get("type")=="text")
    if not isinstance(text,str) or not re.search(r"(?i)^\s*(?:(?:пожалуйста|please)[,\s]+)?(?:запиши|сохрани|запомни|добавь отзыв|save|remember|log)\b",text):
        raise ValueError("Nothing saved. Start your request with Save, Remember or Log.")
    speakers = re.search(r"динамик|колонк|speakers?", text, re.I)
    phones = re.search(r"наушник|hd[ -]?650|headphones?", text, re.I)
    if (speakers and phones) or (speakers and output != "speakers") or (phones and output != "hd650"):
        raise ValueError("Output conflict. Save one listening path at a time.")
    if not isinstance(note,str) or not 1 <= len(note.strip()) <= 400 or note.strip().casefold() not in text.casefold():
        raise ValueError("Quote the user's actual observation in note, up to 400 characters.")
    if section not in ("unknown","rhythm","clean","lead","intro","solo") or pickup not in ("unknown","bridge","neck","both"):
        raise ValueError("Unknown section or pickup")
    if type(rating) is not int or not 0 <= rating <= 5 or (rating and not re.search(rf"(?<!\d){rating}\s*(?:/|из|out of)\s*5\b",text)):
        raise ValueError("Only use an explicit 1/5 through 5/5 score. Otherwise omit rating.")
    entry = dict(**summary(c), guitar=GUITAR, output=output, note=note.strip(), section=section,
                 pickup=pickup, rating=rating or None, changes=c["changes"], qr=c["qr"])
    identity = [metadata.get("message_id") or metadata.get("chat_id") or "", ref, output, text]
    key = hashlib.sha256(json.dumps(identity,ensure_ascii=False).encode()).hexdigest()
    path.mkdir(parents=True,exist_ok=True)
    target = path / (key + ".json")
    entry["utc"] = datetime.now(timezone.utc).isoformat()
    try:
        with target.open("x", encoding="utf8") as f:
            json.dump(entry,f,ensure_ascii=False,indent=2)
    except FileExistsError:
        return {"status":"already_saved", "ref":ref, "output":output}
    return {"status":"saved","ref":ref,"output":output,"rating":entry["rating"]}


def notes(ref, output):
    resolve(ref)
    return [{k:v for k,v in e.items() if k in ("utc","note","section","pickup","rating")}
            for e in history(ref, output)]
