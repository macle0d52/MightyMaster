"""Loopback QR editor with optional BLE amp audition."""
import asyncio
import logging
import ports
import anyio
import ble_probe
import gear
from preset_transfer import CONFIRM_SECONDS, Transfer, SaveRejected, panel_values
import base64
import hashlib
import secrets
from datetime import datetime, timezone
from functools import lru_cache
import io
import json
from pathlib import Path
from threading import RLock
from uuid import uuid4

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from air import DATA, PREFIX, EFX, AMPS, CABS, MOD, DELAY, REVERB, unpack, decode, catalog
from build import render
from compare_qr import read_payload
from cross_device import conversion_plan
from tone import resolve

ROOT = Path(__file__).resolve().parent
SAVED = DATA / "Presets"
ORIGIN = ports.origin(ports.configured())
INSTANCE = uuid4().hex
app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
BLOCKS = [
    ("GATE", "Noise gate", 2, None, ["Noise Gate"], 3),
    ("EFX", "Pedal", 5, 6, EFX, 7),
    ("AMP", "Amplifier", None, 11, AMPS, 12),
    ("IR", "Cabinet", None, 19, CABS, 20),
    ("MOD", "Modulation", 21, 22, MOD, 23),
    ("DLY", "Delay", 26, 27, DELAY, 28),
    ("RVB", "Reverb", 31, 32, REVERB, 33),
]


def pack(data):
    return PREFIX + base64.b64encode(bytes(data)).decode("ascii")


def layout():
    """Ask the existing decoder for the name and position of each control."""
    slots = []
    for index, (slot, label, switch, model, names, start) in enumerate(BLOCKS):
        models = []
        for number, name in enumerate(names):
            probe = bytearray(42)
            probe[:2] = bytes((11, 2))
            if model is not None:
                probe[model] = number
            for offset in range(start, (5,10,18,21,26,31,36)[index]):
                probe[offset] = offset
            params = decode(pack(probe))[index]["params"]
            controls = []
            for key, value in params.items():
                offset = 20 if slot == "IR" else value
                controls.append(dict(name=key, offset=offset, raw=key in ("Mode","Type","Bright","Boost","Time")))
            models.append(dict(name=name, controls=controls))
        slots.append(dict(slot=slot, label=label, switch=switch, model=model, models=models))
    return slots


SLOTS = layout()


def validate(qr):
    if not isinstance(qr, str) or len(qr) != len(PREFIX)+56:
        raise ValueError("Choose a Mighty Plug/Air QR code.")
    data = unpack(qr)
    for slot in SLOTS:
        model = slot["models"][data[slot["model"]] if slot["model"] else 0]
        for param in model["controls"]:
            value = data[param["offset"]]
            if value > 100 and not (value == 127 and param["name"] in ("Bright","Contour","Boost","Mode","Type")):
                raise ValueError(f"Unsupported value for {slot['slot']} {param['name']}.")
    return data


@lru_cache(maxsize=128)
def preview(qr):
    validate(qr)
    return render(qr)


def item(card):
    return {k:card[k] for k in ("slug","title","artist","author","qr","variant","source")}


# Listening labels for the local snapshots, not official NUX preset names.
CHANNEL_NAMES = ("Clean", "Overdrive", "Distortion", "High Gain", "Ambient Clean", "Acoustic", "Bass Clean")


def collection_folder(card):
    flags = [key for key in ("converted", "adapted") if card.get(key) is True]
    if len(flags) > 1:
        raise ValueError("Choose a single preset collection.")
    return SAVED / flags[0].title() if flags else SAVED


def saved(*, mighty_air=False, converted=False, adapted=False):
    folder = SAVED / "MightyAir" if mighty_air else collection_folder(dict(converted=converted, adapted=adapted))
    author = "Mighty Air" if mighty_air else folder.name if folder != SAVED else "My presets"
    for f in sorted(folder.glob("*.json"), reverse=True):
        try:
            c = json.loads(f.read_text("utf8"))
            validate(c["qr"])
            title = c["title"]
            extra = {}
            if converted or adapted:
                extra = {author.lower(): True, "aliases": c.get("aliases", [])}
            if mighty_air:
                for number, name in enumerate(CHANNEL_NAMES, 1):
                    if title == f"Mighty Air · Channel {number}":
                        title += f" · {name}"
                        extra = dict(channel=number, toneName=name)
                        break
            yield dict(slug=f.stem, title=title, qr=c["qr"], artist=c.get("artist",""), **extra,
                       author=author, saved=not mighty_air, created=c.get("created"),
                       mightyAir=mighty_air, section=c["section"], output=c["output"])
        except (OSError, KeyError, TypeError, ValueError):
            continue


def save(form):
    qr = form["qr"]
    if validate(qr)[1] != 2:
        raise ValueError("Early QR formats are read-only.")
    preview(qr)
    title = form["title"].strip()
    section, output = form["section"], form["output"]
    if not title or len(title)>80 or any(ord(x)<32 for x in title):
        raise ValueError("Enter a preset name up to 80 characters.")
    if section not in ("Rhythm","Lead","Clean","Other") or output not in ("Speakers","HD 650","Any"):
        raise ValueError("Choose a section and listening setup.")
    now = datetime.now(timezone.utc)
    slug = now.strftime("user-%Y%m%dT%H%M%S%f-") + uuid4().hex[:8]
    rec = dict(slug=slug, title=title, section=section, output=output, qr=qr,
               created=now.isoformat(), artist=str(form.get("artist",""))[:100],
               saved=True, author="My presets")
    folder = collection_folder(form)
    if folder != SAVED:
        if folder.resolve().parent != SAVED.resolve():
            raise ValueError("Unexpected preset folder.")
        rec.update({folder.name.lower(): True, "author": folder.name})
    folder.mkdir(exist_ok=True,parents=True)
    tmp = folder / (slug+".tmp")
    with tmp.open("x",encoding="utf8") as f:
        json.dump(rec,f,ensure_ascii=False,indent=2)
    tmp.rename(tmp.with_suffix(".json"))
    return rec


# Sandboxed tabs inherit an opaque origin. Only the local editor document
# receives this per-process capability, never the card, URL or model.
_CHAT_KEY = secrets.token_urlsafe(32)


@app.get("/chat")
def chat():
    page = (ROOT / "editor.html").read_text(encoding="utf8")
    return HTMLResponse(page.replace("</head>", f'<meta name="tone-session" content="{_CHAT_KEY}"></head>'))


@app.middleware("http")
async def local(request, call_next):
    if request.headers.get("host") != ORIGIN.split("//")[1]:
        return JSONResponse({"error":"Use the loopback address."},403)
    opaque = request.headers.get("origin") == "null" and request.url.path.startswith("/api/")
    if opaque:
        if request.method == "OPTIONS":
            return Response(status_code=204, headers={
                "Access-Control-Allow-Origin": "null",
                "Access-Control-Allow-Methods": "GET, POST",
                "Access-Control-Allow-Headers": "X-Tone-Session, Content-Type",
                "Cache-Control": "no-store"})
        if not secrets.compare_digest(request.headers.get("x-tone-session", "").encode(), _CHAT_KEY.encode()):
            return JSONResponse({"error": "Reopen the editor from the card."}, 403)
    elif request.method == "POST" and (request.headers.get("origin") != ORIGIN or
                                      request.headers.get("X-Tone-Editor") != "1"):
        return JSONResponse({"error":"Open the local editor first."},403)
    response = await call_next(request)
    if opaque:
        response.headers["Access-Control-Allow-Origin"] = "null"
    response.headers.update({"Cache-Control":"no-store","X-Content-Type-Options":"nosniff",
        "Content-Security-Policy":f"default-src {ORIGIN}; connect-src {ORIGIN} ws://{ORIGIN.split('//')[1]}; img-src {ORIGIN} data:; style-src {ORIGIN} 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"})
    return response


@app.get("/health")
def health():
    return {"status":"ok","service":"mighty-master","instance":INSTANCE}


@app.get("/")
def home():
    page = (ROOT / "editor.html").read_text("utf8")
    return HTMLResponse(page.replace("</head>", f'<meta name="editor-origin" content="{ORIGIN}"></head>'))


@app.get("/editor.js")
def script():
    return FileResponse(ROOT/"editor.js",media_type="application/javascript")


_amp = asyncio.Lock()


def channel_card(channel, patch):
    qr = pack(bytes([11, 2]) + patch[:40])
    validate(qr)
    return dict(channel=channel + 1, qr=qr, amp=AMPS[patch[9]], cab=CABS[patch[17]],
                controls=[p["name"] for p in SLOTS[2]["models"][patch[9]]["controls"]])


def channel_index(number):
    if type(number) is not int or not 1 <= number <= 7:
        raise ble_probe.AirError("Invalid channel.")
    return number - 1


def backup_channel(snapshot, previous_name=None):
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    label = " ".join(previous_name.split()) if isinstance(previous_name, str) else ""
    title = f"NUX CH {snapshot['channel']} · {(label or snapshot['amp'])[:44]} · {stamp}"
    return save(dict(qr=snapshot["qr"], title=title, section="Other", output="Any"))


async def amp_usb_present():
    # Windows retains disconnected entries. Query only present devices.
    try:
        from winrt.windows.devices.enumeration import DeviceInformation, DeviceInformationKind
        query = ('System.ItemNameDisplay:="MIGHTY AIR USB" AND '
                 'System.Devices.Present:=System.StructuredQueryType.Boolean#True')
        async with asyncio.timeout(2):
            devices = await DeviceInformation.find_all_async(query, [], DeviceInformationKind.DEVICE)
            return any(d.name.upper() == "MIGHTY AIR USB" for d in devices)
    except Exception:
        # Optional Windows telemetry must never interrupt amp control.
        return False


@app.websocket("/live")
async def live(ws: WebSocket):
    if ws.headers.get("origin") != ORIGIN or ws.headers.get("host") != ORIGIN.split("//")[1]:
        await ws.close()
        return
    await ws.accept()
    incoming = notice = usb_check = None
    stage = "Bluetooth connection"
    try:
        if _amp.locked():
            raise ble_probe.AirError("Another tab is using Mighty Air.")
        async with _amp, ble_probe.connect() as air:
            current = None
            snapshot = None
            requested_channel = None
            recalled = None
            # Only cache double reads from this connection. Browser previews
            # and local library cards are never trusted as playback inputs.
            cache = {}
            clock = asyncio.get_running_loop().time

            def remember(index, raw):
                card = channel_card(index, raw)
                cache[index] = (clock(), raw)
                return card

            async def recall(index, transfer):
                entry = cache.get(index)
                if entry is None or clock() - entry[0] >= 10:
                    remember(index, await air.read_channel(index))
                await transfer.guard()
                await air.select_channel(index, playback=cache[index][1])
                return air.snapshot

            initial = ws.query_params.get("master")
            startup = ws.query_params.get("startupAmpChannel")
            if startup is not None:
                if initial is None or startup not in tuple("1234567"):
                    raise ble_probe.AirError("Invalid startup amp channel.")
                startup = channel_index(int(startup))
            if initial is not None:
                if not initial.isascii() or not initial.isdecimal() or len(initial) > 3:
                    raise ble_probe.AirError("Invalid initial Master.")
                air.master = ble_probe.check_master(int(initial))
            air.sync_knobs = ws.query_params.get("knobs") == "1"
            battery_enabled = ws.query_params.get("battery") == "1"
            last_battery = None
            usb_enabled = ws.query_params.get("usb") == "1"
            usb_present = False
            usb_due = 0
            revision = 0
            external = False
            while True:
                stage = "firmware and preset verification"
                saved_channel = remember(*(recalled or await air.read()))
                switched = recalled is not None
                recalled = None
                if requested_channel is not None and saved_channel["channel"] != requested_channel:
                    raise ble_probe.AirError("Channel changed during selection. Read again.")
                # Wait for the verified destination before raising Level. A plain
                # probe without a browser Master remains read-only on connect.
                stage = "Master setup"
                if air.source_level is None and (initial is not None or requested_channel is not None):
                    await air.set_master(air.master)
                requested_channel = None
                # Resolve the automatic target once, before exposing the first snapshot.
                stage = "startup channel recall"
                if startup is not None:
                    if startup != saved_channel["channel"] - 1:
                        saved_channel = remember(*await recall(startup, Transfer(air, SLOTS)))
                    startup = None
                # An indexed read returns storage, not the temporary sound.
                if saved_channel != snapshot:
                    current = saved_channel.copy()
                snapshot = saved_channel
                transfer = Transfer(air, SLOTS)
                air.knobs.clear()
                await ws.send_json({**snapshot, "firmwareVersion": air.firmware_version,
                                    "knobRevision": revision, "syncKnobs": air.sync_knobs,
                                    "master": air.master, "sourceLevel": air.source_level,
                                    "working": current["qr"], "supportsDrums": True, "drumEdits": True,
                                    "channelSelection": True, "channelPreview": True,
                                    "channelMaster": True, "physicalRecall": True,
                                    "switched": switched, "externalChannel": external})
                external = False
                stage = "live control"
                while air.client.is_connected:
                    air.activity.clear()
                    if air.channel_notice.is_set():
                        air.channel_notice.clear()
                        actual = await air.selected()
                        if actual != transfer.baseline[0]:
                            await air.silence_level()
                            requested_channel = actual + 1
                            external = True
                            break
                        # A delayed echo must keep the latest temporary Level,
                        # including zero, instead of restoring a stale preset.
                        if air.source_level is not None:
                            await air.set_master(air.master)
                    if air.drum_panel:
                        panel, air.drum_panel = air.drum_panel, {}
                        await ws.send_json({"drumPanel": panel})
                    if air.knobs and not air.channel_notice.is_set():
                        data = bytearray(unpack(current["qr"]))
                        values = panel_values(data, SLOTS, air.knobs)
                        air.knobs.clear()
                        if values:
                            # Adopt the amp's working state without writing it back.
                            for offset, value in values.items():
                                data[offset] = value
                            if 13 in values:
                                air.source_level = data[13]
                            current["qr"] = pack(data)
                            transfer.ticket = None
                            if transfer.target is not None:
                                transfer.target = bytes(data)
                            revision += 1
                            await ws.send_json({"knobs": values, "channel": snapshot["channel"],
                                                "knobRevision": revision})
                    if usb_enabled:
                        if usb_check is not None and usb_check.done():
                            present = usb_check.result()
                            usb_check = None
                            if present != usb_present:
                                air.pc_usb_changed(present)
                                usb_present = present
                                await ws.send_json({"ampUsb": present})
                        if usb_check is None and clock() >= usb_due:
                            usb_due = clock() + 1
                            usb_check = asyncio.create_task(amp_usb_present())
                    if battery_enabled:
                        await air.poll_battery()
                        if last_battery != air.battery:
                            last_battery = air.battery
                            await ws.send_json({"batteryPercent": last_battery})
                    # Wake on physical activity without cancelling a WebSocket read.
                    if incoming is None:
                        incoming = asyncio.create_task(ws.receive_json())
                    if notice is None:
                        notice = asyncio.create_task(air.activity.wait())
                    pending = {incoming, notice}
                    if usb_check is not None:
                        pending.add(usb_check)
                    done, _ = await asyncio.wait(pending, timeout=1,
                                                 return_when=asyncio.FIRST_COMPLETED)
                    if notice in done:
                        notice = None
                    if incoming not in done or air.channel_notice.is_set() or air.knobs or air.drum_panel:
                        continue
                    message = incoming.result()
                    incoming = None
                    if isinstance(message, dict) and set(message) == {"syncKnobs"}:
                        if type(message["syncKnobs"]) is not bool:
                            raise ble_probe.AirError("Invalid knob sync setting.")
                        air.tempo_parts.clear()
                        air.sync_knobs = message["syncKnobs"]
                        continue
                    # A read-only hover must not invalidate a pending save confirmation.
                    if isinstance(message, dict) and set(message) == {"previewChannel"}:
                        index = channel_index(message["previewChannel"])
                        try:
                            async with asyncio.timeout(1.5):
                                preview_card = remember(index, await air.read_channel(index))
                        except (TimeoutError, ValueError, IndexError, ble_probe.AirError, OSError):
                            cache.pop(index, None)
                            preview_card = None
                        await ws.send_json({"previewChannel": index + 1, "preview": preview_card})
                        continue
                    confirming = isinstance(message, dict) and set(message) in (
                        {"confirmOriginal"}, {"confirmOriginal", "previousName"})
                    if not confirming:
                        transfer.ticket = None
                    if isinstance(message, dict) and set(message) == {"confirm"}:
                        # Legacy pages don't show the full-Level warning. Never accept their confirmation.
                        await ws.send_json({"error": "Outdated editor. Nothing saved. Save a copy of your draft to your library, then press F5 and reconnect.",
                                            "saveRejected": True})
                        continue
                    if isinstance(message, dict) and set(message) == {"drums"}:
                        await air.drums(message["drums"])
                        await ws.send_json({"drums": message["drums"]})
                        continue
                    if isinstance(message, dict) and set(message) == {"selectChannel"}:
                        raise ble_probe.AirError("Direct channel recall disabled. Reload the editor.")
                    if isinstance(message, dict) and set(message) == {"recallChannel"}:
                        index = channel_index(message["recallChannel"])
                        if index == transfer.baseline[0]:
                            await ws.send_json({"unchangedChannel": index + 1})
                            continue
                        recalled = await recall(index, transfer)
                        break
                    if message == {"read": True}:
                        break
                    if isinstance(message, dict) and set(message) in ({"master"}, {"master","zeroNow"}):
                        await air.set_master(message["master"], zero_now=message.get("zeroNow") is True)
                        await ws.send_json({"master": air.master, "sourceLevel": air.source_level})
                        continue
                    if isinstance(message, dict) and set(message) in ({"send"}, {"restore"}):
                        restore = message == {"restore": True}
                        qr = snapshot["qr"] if restore else message.get("send")
                        data = validate(qr)
                        await transfer.apply(data)
                        current = channel_card(snapshot["channel"]-1, data[2:])
                        if restore:
                            transfer.target = None
                        await ws.send_json({"applied": current, "restored": restore,
                                            "master": air.master, "sourceLevel": air.source_level})
                        continue
                    if isinstance(message, dict) and set(message) in ({"prepare"}, {"prepare", "destination"}):
                        index = channel_index(message.get("destination", snapshot["channel"]))
                        await transfer.check_saved()
                        destination = transfer.baseline
                        if index != destination[0]:
                            destination = (index, await air.read_channel(index))
                            await transfer.guard()
                        previous = channel_card(*destination)
                        expires = datetime.now(timezone.utc).timestamp() + CONFIRM_SECONDS
                        token = transfer.prepare(validate(message["prepare"]), destination)
                        await ws.send_json({"ticket": token, "channel": index + 1, "expiresAtMs": int(expires * 1000),
                                            "previousAmp": previous["amp"], "previousCab": previous["cab"], "previousQR": previous["qr"],
                                            "master": air.master, "storedLevel": transfer.storage_target()[13], "originalLevelSave": True,
                                            "amp": current["amp"], "cab": current["cab"]})
                        continue
                    if message == {"cancel": True}:
                        continue
                    if isinstance(message, dict) and set(message) in ({"live"}, {"live", "knobRevision"}):
                        # A full draft sent just before an amp event must not undo that event.
                        if message.get("knobRevision", 0) != revision:
                            await ws.send_json({"staleLive": True, "knobRevision": revision})
                            continue
                        data = validate(message["live"])
                        result = await transfer.edit(unpack(current["qr"]), data)
                        current = channel_card(snapshot["channel"]-1, data[2:])
                        await ws.send_json({"live": message["live"], "master": air.master,
                                            "sourceLevel": air.source_level, **result})
                        continue
                    if confirming:
                        try:
                            copy = await transfer.commit(message["confirmOriginal"],
                                lambda: backup_channel(channel_card(*transfer.baseline), message.get("previousName")))
                        except SaveRejected as exc:
                            await ws.send_json({"error": str(exc), "saveRejected": True})
                            continue
                        snapshot = remember(*air.snapshot)
                        current = snapshot.copy()
                        transfer = Transfer(air, SLOTS)
                        await ws.send_json({"saved": snapshot, "backup": copy, "master": air.master,
                                            "sourceLevel": air.source_level})
                        continue
                    if (not isinstance(message, dict) or set(message) != {"control", "value"}
                            or message["control"] not in current["controls"]):
                        raise ble_probe.AirError("Control unavailable on this amp model.")
                    timing = await air.adjust(message["control"], message["value"])
                    data = bytearray(transfer.target or unpack(current["qr"]))
                    controls = SLOTS[2]["models"][data[11]]["controls"]
                    param = next(p for p in controls if p["name"] == message["control"])
                    data[param["offset"]] = message["value"]
                    current["qr"] = pack(data)
                    if transfer.target:
                        transfer.target = bytes(data)
                    await ws.send_json({"sent": message["value"], "control": message["control"],
                                        "master": air.master, "sourceLevel": air.source_level, **timing})
                else:
                    raise ble_probe.AirError("Bluetooth disconnected.")
    except WebSocketDisconnect:
        return
    except Exception as exc:
        if not isinstance(exc, ble_probe.AirError):
            logging.getLogger("mighty_master").warning("Live failure during %s (%s)", stage, type(exc).__name__)
        error = str(exc) if isinstance(exc, ble_probe.AirError) else "Could not verify the amp or preset. Reconnect and try again."
        try:
            await ws.send_json({"error": error})
            await ws.close()
        except (RuntimeError, WebSocketDisconnect):
            pass
    finally:
        tasks = [task for task in (incoming, notice, usb_check) if task is not None]
        for task in tasks:
            task.cancel()
        if tasks:
            with anyio.CancelScope(shield=True):
                await asyncio.gather(*tasks, return_exceptions=True)


@app.get("/editor.css")
def styles():
    return FileResponse(ROOT/"editor.css",media_type="text/css")


@app.get("/gear.js")
def gear_script():
    return FileResponse(ROOT/"gear.js",media_type="application/javascript")


@app.get("/gear.css")
def gear_styles():
    return FileResponse(ROOT/"gear.css",media_type="text/css")


@app.get("/api/gear")
def gear_guide():
    return gear.guide(SLOTS)


def library_cards():
    channels = sorted(saved(mighty_air=True), key=lambda c: c["title"])
    return [*saved(), *saved(converted=True), *saved(adapted=True), *channels, *map(item,catalog())]


def trash_marker(card):
    # A replacement with the same slug and different settings must remain visible.
    identity = (card["slug"] + "\0" + card["qr"]).encode()
    return SAVED / "Trash" / (hashlib.sha256(identity).hexdigest() + ".removed")


_library_lock = RLock()


@app.get("/api/library")
def library():
    with _library_lock:
        return library_state()


def library_state():
    cards, trash = [], []
    markers = []
    hidden_channels = {}
    for card in library_cards():
        marker = trash_marker(card)
        if marker.with_suffix(".hidden").is_file():
            if card.get("channel"):
                hidden_channels[f"default-preset-{card['channel']}"] = decode(card["qr"])
            continue
        if marker.is_file():
            trash.append(card)
            markers.append(marker.name)
        elif card["slug"] not in hidden_channels or decode(card["qr"]) != hidden_channels[card["slug"]]:
            cards.append(card)
    revision = hashlib.sha256("".join(sorted(markers)).encode()).hexdigest()
    return dict(slots=SLOTS, cards=cards, trash=trash, trashRevision=revision)


def change_library(action, form):
    with _library_lock:
        state = library_state()
        if action == "clean":
            if form.get("trashRevision") != state["trashRevision"] or form.get("confirm") is not True:
                raise ValueError("Trash changed. Refresh the page and confirm again.")
            # Only paths from the server's current Trash are eligible for deletion.
            for card in state["trash"]:
                marker = trash_marker(card)
                if card.get("saved"):
                    folder = collection_folder(card)
                    path = folder / (card["slug"] + ".json")
                    if path.is_symlink() or path.resolve().parent != SAVED.resolve() / folder.relative_to(SAVED):
                        raise ValueError("Unexpected preset path.")
                    path.unlink()
                    marker.unlink(missing_ok=True)
                else:
                    # Catalog and snapshot sources are shared with other tools.
                    marker.replace(marker.with_suffix(".hidden"))
        else:
            card = next((c for c in state["cards"] + state["trash"]
                         if c["slug"] == form["slug"] and c["qr"] == form["qr"]), None)
            if card is None:
                raise ValueError("Preset changed or unavailable. Reload the library.")
            marker = trash_marker(card)
            if action == "trash":
                marker.parent.mkdir(exist_ok=True, parents=True)
                marker.touch(exist_ok=True)
            else:
                marker.unlink(missing_ok=True)
        return library_state()


def conversion(qr, choices=None):
    plan = conversion_plan(qr, choices)
    if "qr" in plan:
        validate(plan["qr"])
    return {"conversion":plan}


SETTINGS = DATA / "settings.json"
SETTINGS_LOCK = RLock()
DEFAULTS = dict(autoConnect=False, keepPresetOnConnect=False, startupAmpChannel=1, startupMode="default", startupPreset="", lastPreset="",
                serverPort=ports.DEFAULT_PORT, liveQR=True, knobKeys=False, syncKnobs=True, showTiming=False,
                master=25, limitMaster=True, favorites=[])


def validate_settings(values):
    if not isinstance(values, dict) or values.keys() - DEFAULTS.keys():
        raise ValueError("Unknown settings.")
    for name, value in values.items():
        if type(value) is not type(DEFAULTS[name]):
            raise ValueError("Invalid setting type.")
        if name == "startupAmpChannel" and not 0 <= value <= 7:
            raise ValueError("Invalid startup amp channel.")
        if name == "startupMode" and value not in ("last", "specific", "default"):
            raise ValueError("Invalid startup mode.")
        if name in ("startupPreset", "lastPreset") and len(value) > 512:
            raise ValueError("Invalid preset reference.")
        if name == "serverPort" and not ports.valid(value):
            raise ValueError("Invalid or browser-restricted port.")
        if name == "master" and not 0 <= value <= 100:
            raise ValueError("Invalid Master value.")
        if name == "favorites":
            if any(not isinstance(slug, str) or not 0 < len(slug) <= 512 for slug in value):
                raise ValueError("Invalid favorite.")
            values[name] = list(dict.fromkeys(value))
    return values


def settings(form):
    # Only the first standalone startup may seed preferences from the browser.
    with SETTINGS_LOCK:
        try:
            current = validate_settings(json.loads(SETTINGS.read_text("utf8")))
        except FileNotFoundError:
            current = None
        if not isinstance(form, dict):
            raise ValueError("Invalid settings request.")
        if "init" in form:
            if form["init"] is None:
                return DEFAULTS | (current or {})
            changes = form["init"] if current is None else {}
        else:
            changes = form["update"]
        validated = validate_settings(changes)
        if "init" in form:
            validated.pop("favorites", None)
        result = DEFAULTS | (current or {}) | validated
        if result != current:
            tmp = SETTINGS.with_suffix(".json.tmp")
            try:
                tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", "utf8")
                tmp.replace(SETTINGS)
            finally:
                tmp.unlink(missing_ok=True)
        return result


def process(action, raw):
    if action=="import":
        try:
            qr = read_payload(io.BytesIO(raw))
        except Exception as exc:
            raise ValueError("Use one clear NUX QR image with a white border.") from exc
        if qr.startswith(PREFIX) and len(qr)==len(PREFIX)+156:
            return conversion(qr)
        data = validate(qr)
        # Only the verified Plug/Air 06 01 layout shares the V2 parameter bytes.
        if data[:2] == bytes((6, 1)):
            upgraded = pack(bytes((6, 2)) + data[2:])
            validate(upgraded)
            return {"qr": upgraded, "earlySource": qr, "level": data[13]}
        return {"qr":qr}
    form = json.loads(raw)
    if action == "settings":
        return settings(form)
    if action=="convert":
        if not isinstance(form["choices"], dict):
            raise ValueError("Invalid replacement selection.")
        result = conversion(form["source"],form["choices"])
        if "qr" not in result["conversion"]:
            raise ValueError("Choose a replacement for each missing block.")
        return result
    if action in ("trash", "restore", "clean"):
        return change_library(action,form)
    if action=="save":
        return save(form)
    if action=="preview":
        return {"png":preview(form["qr"])}
    if action=="ref":
        card = item(resolve(form["ref"]))
        card.update(slug=form["ref"],variant="~" in form["ref"] or card["variant"])
        return card
    raise ValueError("Unknown action")


@app.post("/api/{action}")
async def handle(request: Request, action: str):
    limit = {"import": 8*1024*1024, "settings": 1024*1024}.get(action, 4096)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>limit:
            return JSONResponse({"error":"Settings too large." if action=="settings" else "File is too large. Use a QR image under 8 MB."},413)
        raw.extend(chunk)
    if action == "settings" and request.headers.get("origin") == "null":
        if bytes(raw) != b'{"init":null}':
            return JSONResponse({"error":"Use the standalone editor for settings."},403)
    try:
        return await run_in_threadpool(process,action,bytes(raw))
    except (ValueError,KeyError,TypeError,AttributeError) as exc:
        if action == "settings":
            return JSONResponse({"error":"Check Data/settings.json."},400)
        reason=str(exc) if isinstance(exc,ValueError) else "Invalid preset request."
        return JSONResponse({"error":reason},400)
    except OSError:
        return JSONResponse({"error":"Could not access the preset folder."},500)
