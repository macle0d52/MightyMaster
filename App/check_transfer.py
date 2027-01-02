"""Exercise the running UI with a fake MIDI device and isolated channel backup."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient
from check_settings import isolated_page
from playwright.sync_api import sync_playwright

import editor
from test_live import FakeMidi
from preset_transfer import SAVE


def enable_knob_keys(page):
    page.click("#openSettings")
    assert not page.is_checked("#knobKeys")
    page.check("#knobKeys")
    page.click("#settings .close")


def check_knob_sync(page, ws, device, tone=None):
    """Feed real-format BLE packets through the server and into Chrome."""
    from playwright.sync_api import expect
    errors, sockets = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(4500)

    def route(socket):
        sockets.append(socket)
        snapshot = ws.receive_json()
        snapshot["channelPreview"] = False
        socket.send(json.dumps(snapshot))

        def relay(text):
            command = json.loads(text)
            ws.send_json(command)
            if "syncKnobs" not in command:
                socket.send(json.dumps(ws.receive_json()))
        socket.on_message(relay)

    def turn(cc, value):
        ws.portal.call(device.air.receive, None, bytes([128,128,176,cc,value]))
        # A preview acts as a barrier so a dropped event fails instead of hanging.
        ws.send_json({"previewChannel":2})
        event = ws.receive_json()
        assert "knobs" in event, event
        assert ws.receive_json()["previewChannel"] == 2
        sockets[0].send(json.dumps(event))

    page.route_web_socket("**/live*", route)
    page.goto(editor.ORIGIN + "/?ref=master-of-puppets")
    page.wait_for_selector("#verified.ready")
    assert page.is_checked("#syncKnobs")
    page.click("#connect")
    page.wait_for_selector("#arm:enabled")
    device.writes.clear()
    if tone:
        cc, offset = tone
        original = page.evaluate("encode(base)")
        page.click('[data-slot="AMP"]')
        page.click("#arm")
        control = page.locator(f"#param{offset}")
        for raw, expected in [(64, 127), (63, 0), (127, 127), (0, 0)]:
            turn(cc, raw)
            if cc == 80:
                expect(control.locator('[aria-pressed="true"]')).to_have_text("On" if expected else "Off")
            else:
                expected = round(raw * 100 / 127)
                expect(control).to_have_value(str(expected))
            assert page.evaluate(f"draft[{offset}]") == expected
        page.wait_for_selector("#verified.ready")
        assert page.evaluate("encode(base)") == original
        assert not device.writes, device.writes
        assert not errors, errors
        page.close()
        return
    gain = page.locator("#param12")
    initial = gain.input_value()
    original = page.evaluate("encode(base)")
    turn(79, 25)
    turn(79, 72)
    expect(gain).to_have_value("57")
    page.wait_for_selector("#verified.ready")
    assert page.evaluate("encode(base)") == original
    assert page.evaluate("dirty() && undo.length === 1")
    page.click("#undo")
    expect(gain).to_have_value(initial)
    page.click("#redo")
    expect(gain).to_have_value("57")
    page.click("#arm")
    turn(80, 106)
    expect(page.locator("#param17")).to_have_value("83")
    turn(81, 34)
    expect(page.locator("#param13")).to_have_value("27")
    assert page.input_value("#master") == "25"
    # The next Master move scales the physical Level, not the saved channel.
    page.locator("#master").fill("20")
    page.wait_for_selector(".deliveryLine[aria-busy=true]",state="detached")
    assert [list(packet[3:]) for packet in device.writes] == [[81,6]], device.writes
    assert page.input_value("#param13") == "27" and gain.input_value() == "57"
    device.writes.clear()
    turn(87, 85)
    page.click('[data-slot="RVB"]')
    expect(page.locator("#param34")).to_have_value("67")
    assert page.evaluate("draft[31]===base[31]")
    page.wait_for_selector("#verified.ready")
    assert device.writes == [], device.writes
    page.click('[data-slot="AMP"]')
    page.fill("#param14","39")
    page.press("#param14","Enter")
    page.wait_for_selector(".deliveryLine[aria-busy=true]",state="detached")
    assert [p[3] for p in device.writes] == [13], device.writes
    page.click("#arm")
    page.click("#openSettings")
    page.uncheck("#syncKnobs")
    page.keyboard.press("Escape")
    # Wait for the transport setting instead of relying on a fixed delay.
    for _ in range(50):
        if not device.air.sync_knobs:
            break
        page.wait_for_timeout(20)
    assert not device.air.sync_knobs
    ws.portal.call(device.air.receive, None, bytes.fromhex("80 80 b0 4f 11"))
    expect(gain).to_have_value("57")
    page.click("#reset")
    page.reload()
    page.wait_for_selector("#verified.ready")
    assert not page.is_checked("#syncKnobs")
    assert not errors, errors
    page.close()


def check_physical(page, ws, device):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    def route(socket):
        assert socket.url.endswith("/live?master=5&knobs=1&battery=1&usb=1")
        socket.send(json.dumps(ws.receive_json()))
        def relay(text):
            ws.send_json(json.loads(text))
            socket.send(json.dumps(ws.receive_json()))
        socket.on_message(relay)
    page.route_web_socket("**/live*",route)
    page.set_default_timeout(5000)
    page.goto(editor.ORIGIN+"/?ref=master-of-puppets")
    page.wait_for_selector("#verified.ready")
    assert not page.locator("#virtualMode, #channelHelp, #masterPreview").count()
    bass = page.get_by_role("slider", name="Bass knob")
    original = bass.get_attribute("aria-valuenow")
    bass.click()
    assert not bass.evaluate("el=>el===document.activeElement")
    bass.press("ArrowUp")
    assert bass.get_attribute("aria-valuenow")==original
    # Changing sensitivity mid-drag must only affect the remaining travel.
    bass.hover()
    bounds = bass.bounding_box()
    x, y = round(bounds["x"] + bounds["width"]/2), round(bounds["y"] + bounds["height"]/2)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y-14)
    coarse = int(bass.get_attribute("aria-valuenow"))
    assert coarse == int(original) + 10, (original, coarse)
    page.keyboard.down("Shift")
    page.mouse.move(x, y-21)
    fine = int(bass.get_attribute("aria-valuenow"))
    page.keyboard.up("Shift")
    page.mouse.move(x, y-24)
    page.mouse.up()
    assert fine == coarse + 1, (coarse, fine)
    assert int(bass.get_attribute("aria-valuenow")) == fine + 2
    bass.click()
    assert int(bass.get_attribute("aria-valuenow")) == fine + 2
    bass.dblclick()
    assert bass.get_attribute("aria-valuenow") == original
    page.click("#undo")
    assert int(bass.get_attribute("aria-valuenow")) == fine + 2
    page.click("#undo")
    assert bass.get_attribute("aria-valuenow") == original
    enable_knob_keys(page)
    bass.press("ArrowUp")
    assert int(bass.get_attribute("aria-valuenow")) == int(original) + 1
    bass.dblclick()
    assert bass.get_attribute("aria-valuenow") == original
    page.dblclick("#master")
    assert page.input_value("#master") == "25"
    page.locator("#master").fill("5")
    assert page.inner_text("#connect") == "Connect"
    page.click("#connect")
    page.wait_for_selector('#channelPicker button:nth-child(7)[data-tip*="Amp ·"]')
    assert page.inner_text("#channelBar span") == "Amp channels"
    assert [tuple(p[3:]) for p in device.writes] == [(81,5)]
    device.writes.clear()
    page.click("#channelPicker button:nth-child(5)")
    page.get_by_role("slider",name="Bass knob").press("ArrowUp")
    draft = page.evaluate("encode(draft)")
    page.click("#channelPicker button:nth-child(7)")
    page.click("#confirm .close")
    assert page.evaluate("encode(draft)") == draft and not device.writes
    page.click("#channelPicker button:nth-child(7)")
    page.click("#discard")
    page.wait_for_selector("#channelPicker[data-channel='7']")
    assert not page.is_visible("#confirm")
    assert page.inner_text("#patch").startswith("Amp channel 7 · ")
    assert page.get_attribute("#channelPicker button:nth-child(7)","aria-pressed")=="true"
    assert page.is_enabled("#arm") and page.is_disabled("#saveAmp")
    assert device.channel==6 and page.input_value("#param13")=="90"
    assert [tuple(p[3:]) for p in device.writes]==[(49,6),(81,5),(81,5)]
    page.locator("#master").fill("4")
    page.wait_for_selector(".deliveryLine[aria-busy=true]",state="detached")
    assert device.writes[-1][3:]==bytes([81,4])
    page.click("#arm")
    page.click("#channelPicker button:nth-child(5)")
    page.wait_for_selector("#channelPicker[data-channel='5']")
    assert page.get_attribute("#arm","aria-pressed")=="false"
    assert device.channel==4 and SAVE not in device.writes
    assert page.is_visible("#drumToggle")
    page.click("#drumToggle")
    page.wait_for_selector("#drumToggle.playing:enabled")
    assert device.writes[-1][3:] == bytes([122,127])
    page.click("#connect")
    page.wait_for_selector("#connect.primary")
    assert page.inner_text("#connect") == "Connect"
    assert device.writes[-1][3:] == bytes([122,0])
    assert page.evaluate("sessionStorage.getItem('guitarTone.drumPlaying')") == "false"
    assert not errors, errors
    page.close()


def check(page, ws, device):
    # Reproduce channel 7 readback after Master scales the catalog level from 12 to 1.
    tone = bytearray(editor.unpack(editor.resolve("death-trash-tone")["qr"]))
    tone[0], tone[13] = 11, 1
    device.channels[6] = bytes(tone[2:]) + bytes(8)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    previews=[]
    def route(socket):
        assert socket.url.endswith("/live?master=10&knobs=1&battery=1&usb=1")
        socket.send(json.dumps(ws.receive_json()))
        def relay(text):
            message = json.loads(text)
            if "previewChannel" in message:
                previews.append(message["previewChannel"])
            ws.send_json(message)
            if "cancel" not in message:
                socket.send(json.dumps(ws.receive_json()))
        socket.on_message(relay)
    page.route_web_socket("**/live*",route)
    page.set_default_timeout(5000)
    page.goto(editor.ORIGIN+"/?ref=master-of-puppets")
    page.wait_for_selector("#verified.ready")
    assert page.input_value("#master")=="25"
    dial=page.locator("#master").bounding_box()
    assert dial["width"] == dial["height"] and dial["width"] >= 150
    assert not page.locator(".masterRow button").count()
    label = page.locator('label[for="master"]').bounding_box()
    assert label["y"] + label["height"] <= dial["y"]
    assert abs(label["x"]+label["width"]/2 - dial["x"]-dial["width"]/2)<1
    x,y=dial["x"]+dial["width"]/2,dial["y"]+dial["height"]/2
    page.mouse.click(x+35,y)
    assert not page.locator("#master").evaluate("el=>el===document.activeElement")
    page.locator("#master").press("ArrowUp")
    assert page.input_value("#master")=="25"
    page.mouse.move(x,y)
    page.mouse.down()
    page.mouse.move(x,y-20,steps=5)
    page.keyboard.down("Shift")
    page.mouse.move(x,y-27)
    assert page.input_value("#master")=="36"
    page.mouse.move(x,y-20)
    page.keyboard.up("Shift")
    page.mouse.up()
    assert page.input_value("#master")=="35"
    enable_knob_keys(page)
    page.click("#master")
    page.keyboard.press("ArrowDown")
    assert page.inner_text("#masterValue")=="34%"
    for width in (960, 1280):
        page.set_viewport_size(dict(width=width, height=800))
        assert page.evaluate("""() => {
            const dial = document.querySelector('#masterDial');
            const style = getComputedStyle(dial);
            const edge = dial.getBoundingClientRect().bottom +
                parseFloat(style.outlineOffset) + parseFloat(style.outlineWidth);
            return dial.matches(':focus-within') && style.outlineStyle === 'solid' &&
                document.querySelector('#masterValue').getBoundingClientRect().top >= edge + 2;
        }"""), width
    page.locator("#master").fill("15")
    assert page.inner_text("#masterValue") == "15%"
    assert "Draft Level" not in page.inner_text(".masterRow")
    for width in (1280, 820, 390):
        page.set_viewport_size(dict(width=width,height=800))
        assert page.evaluate("""() => {
            const controls = ['master','masterValue'].map(id=>document.getElementById(id));
            const layout = () => JSON.stringify(controls.map(el=>[el.offsetLeft,el.offsetTop,el.offsetWidth,el.offsetHeight]));
            const start = layout(), [slider,percent] = controls;
            for (let value=0;value<=100;value++){
                slider.value=value;
                slider.dispatchEvent(new Event('input'));
                if(layout()!==start || percent.textContent!==value+'%')return false;
            }
            slider.value=25;
            slider.dispatchEvent(new Event('input'));
            return document.documentElement.scrollWidth===Math.max(930,document.documentElement.clientWidth);
        }"""), width
    page.locator("#master").hover()
    page.mouse.wheel(0,120)
    page.wait_for_selector("#masterValue:text-is('24%')")
    assert page.evaluate("scrollY")==0
    page.locator("#masterValue").hover()
    page.mouse.wheel(0,-120)
    page.wait_for_selector("#masterValue:text-is('25%')")
    page.set_viewport_size(dict(width=1280,height=570))
    page.mouse.move(4,300)
    page.mouse.wheel(0,160)
    page.wait_for_timeout(300)
    assert page.evaluate("scrollY")>0 and page.input_value("#master")=="25"
    page.evaluate("window.scrollTo(0,0)")
    page.locator("#master").fill("10")
    assert page.is_hidden("#sendAmp")
    assert page.is_visible("#connect.primary")
    page.click("#connect")
    page.wait_for_selector("#live.online #liveBody")
    assert [p[3:] for p in device.writes]==[bytes([81,11])]
    device.writes.clear()
    assert page.inner_text("#patch").startswith("Amp channel 5 · ")
    assert page.locator("#patch").evaluate("e=>getComputedStyle(e,'::before').backgroundColor")=="rgb(0, 191, 255)"
    assert page.get_attribute("#arm","title")
    def check_arm_position():
        last = page.locator("#channelPicker button").last.bounding_box()
        arm = page.locator("#arm").bounding_box()
        assert arm["x"] == last["x"] + last["width"] + 12
        assert abs(arm["y"] + arm["height"]/2 - last["y"] - last["height"]/2) < 1
    check_arm_position()
    assert not page.locator("#connect.primary").count()
    assert page.is_visible(".titlebar .actions #sendAmp + #saveAmp + #save")
    assert page.get_attribute("#sendAmp","title")=="Play the current preset on the amp without overwriting the saved channel."
    assert page.get_attribute("#saveAmp","title")=="Use Send to Amp first, then choose a channel to overwrite."
    assert page.get_attribute("#save","title")=="Save a copy of the current preset to your library."
    for width in (1100,1280,1440,1920,1280):
        page.set_viewport_size(dict(width=width,height=570))
        check_arm_position()
        assert page.evaluate("""()=>{
            const rect=s=>document.querySelector(s).getBoundingClientRect();
            return rect('#master').right < rect('#channelPicker').left
                && rect('#channelPicker').height === rect('#channelPicker button').height
                && rect('#arm').right <= rect('#live').right
        }"""),width
        assert page.evaluate("""()=>{
            const rect=s=>document.querySelector(s).getBoundingClientRect();
            const tools=rect('.presetTools'),credit=rect('#credit');
            const centers=Array.from(document.querySelectorAll('.presetTools button,#diff'))
              .map(el=>el.getBoundingClientRect()).map(r=>r.top+r.height/2);
            return tools.top>credit.bottom && Math.abs(tools.left-credit.left)<1
              && tools.height===54 && rect('#reset').right<tools.right
              && ['#live','#chain','aside'].every(s=>Math.abs(rect(s).right-tools.right)<1)
              && rect('#save').right<rect('#original').left && Math.max(...centers)-Math.min(...centers)<1
        }"""),width
    assert page.is_visible("header #import") and not page.locator("header .mode").count()
    page.wait_for_selector('#channelPicker button:nth-child(7)[data-tip*="Amp ·"]')
    assert previews==[1,2,3,4,6,7],previews
    assert len(set(page.locator(".titlebar .actions button").evaluate_all("buttons=>buttons.map(b=>b.offsetTop)")))==1
    page.wait_for_selector(".deliveryLine[aria-busy=true]",state="detached")
    actions=page.locator(".channelActions button")
    assert actions.all_text_contents()==["Read current channel",
                                         "Restore channel"]
    assert len(set(actions.evaluate_all("buttons=>buttons.map(b=>b.offsetTop)")))==1
    for selector in ("#readAmp","#saveAmp"):
        assert page.get_attribute(selector,"title")
    assert page.is_enabled("#arm") and page.get_attribute("#arm","aria-pressed")=="false"
    assert page.inner_text("#title")=="Mighty Air · Channel 5"
    bass=page.get_by_role("slider",name="Bass knob")
    bass.hover()
    bounds=bass.bounding_box()
    x,y=bounds["x"]+bounds["width"]/2,bounds["y"]+bounds["height"]/2
    page.mouse.move(x,y)
    page.mouse.down()
    page.mouse.move(x,y-10)
    page.mouse.move(x,y)
    page.wait_for_timeout(250)
    assert page.is_disabled("#arm")
    page.mouse.up()
    page.wait_for_selector("#arm:enabled")
    assert bass.evaluate("""dial=>{
        const arm=document.querySelector('#arm'), hint=document.querySelector('#armHint');
        const start=dial.getAttribute('aria-valuenow');
        const step=key=>dial.dispatchEvent(new KeyboardEvent('keydown',{key}));
        step('ArrowUp');
        const before=hint.textContent;
        step('ArrowDown');
        const stable=arm.disabled && !hint.hidden && hint.textContent===before
          && dial.getAttribute('aria-valuenow')===start;
        step('ArrowDown');
        return stable && arm.disabled;
    }""")
    page.wait_for_timeout(250)
    assert page.is_disabled("#arm")
    bass.press("ArrowUp")
    page.wait_for_selector("#arm:enabled")
    assert page.is_hidden("#armHint") and not device.writes
    page.get_by_role("slider",name="Bass knob").press("ArrowUp")
    edited=page.evaluate("encode(draft)")
    page.click("#readAmp")
    page.click("#confirm .close")
    assert page.evaluate("encode(draft)")==edited
    page.click("#readAmp")
    page.click("#discard")
    page.wait_for_selector("#arm:enabled")
    assert page.evaluate("encode(draft)")!=edited
    assert not device.writes
    assert page.locator("#channelPicker button").count()==7
    assert "Death Trash Tone" in page.get_attribute("#channelPicker button:nth-child(7)","data-tip")
    page.click("#channelPicker button:nth-child(7)")
    page.wait_for_selector("#channelPicker[data-channel='7']")
    assert page.inner_text("#title")=="Death Trash Tone"
    assert page.inner_text("#patch").startswith("Amp channel 7 · ")
    page.wait_for_selector("#arm:enabled")
    assert page.is_disabled("#saveAmp")
    assert page.inner_text("#credit") == "Mighty Air · Channel 7 · Likely library match"
    assert page.evaluate("encode(draft)") == editor.pack(tone)
    assert page.input_value("#param13")=="1"
    page.evaluate("""()=>{
      const source=cards.find(c=>c.slug==='death-trash-tone');
      cards.push({...source,title:'Another possible name'})
    }""")
    page.click("#readAmp")
    page.wait_for_selector("#title:text-is('Mighty Air · Channel 7')")
    page.evaluate("cards.pop()")
    assert page.evaluate("encode(draft)")==editor.pack(tone)
    page.click("#readAmp")
    page.wait_for_selector("#title:text-is('Death Trash Tone')")
    assert page.is_enabled("#arm")
    for number in (6,5):
        page.click(f"#channelPicker button:nth-child({number})")
        page.wait_for_selector(f"#channelPicker[data-channel='{number}']")
        assert page.inner_text("#title")==f"Mighty Air · Channel {number}"
        assert page.is_enabled("#arm")
    assert previews==[1,2,3,4,6,7]
    assert device.channel==4
    assert [tuple(p[3:]) for p in device.writes]==[
        (49,6),(81,0),(81,0),(49,5),(81,11),(81,11),(49,4),(81,11),(81,11)]
    device.writes.clear()
    page.click("#library")
    page.locator("#results .item button:first-child").filter(has_text="Master of Puppets").first.click()
    page.wait_for_selector("#verified.ready")
    page.locator("#master").press("Home")
    page.wait_for_selector(".deliveryLine[aria-busy=true]",state="detached")
    assert device.writes==[bytes([128,128,176,81,0])]
    page.locator("#master").hover()
    page.mouse.wheel(0,120)
    page.wait_for_timeout(100)
    assert page.input_value("#master")=="0" and len(device.writes)==1
    page.mouse.wheel(0,-120)
    page.wait_for_selector("#masterValue:text-is('1%')")
    page.wait_for_selector(".deliveryLine[aria-busy=true]",state="detached")
    assert device.writes[-1][-2:]==bytes([81,1])
    page.locator("#master").fill("10")
    page.wait_for_selector(".deliveryLine[aria-busy=true]",state="detached")
    assert device.writes[-1][-2:]==bytes([81,11])
    device.writes.clear()
    assert page.is_disabled("#saveAmp")
    page.click("#sendAmp")
    page.wait_for_selector("#ampWait",state="hidden")
    assert device.writes and SAVE not in device.writes
    assert page.inner_text("#delivery")=="Temporary preset sent · "+page.inner_text("#title")
    assert page.is_visible(".deliveryLine #delivery") and page.is_hidden("#armHint")
    assert page.locator(".deliveryLine > :visible").count()==1
    assert page.is_hidden("#transferHint")
    top = page.evaluate("document.querySelector('#knobs').offsetTop")
    page.get_by_role("slider",name="Bass knob").press("ArrowUp")
    assert page.evaluate("document.querySelector('#knobs').offsetTop")==top
    hint = "Send your latest changes to the amp before saving."
    assert page.is_disabled("#saveAmp") and page.get_attribute("#saveAmp","title")==hint
    assert hint not in page.inner_text("#transferHint")
    page.click("#undo")
    assert page.is_enabled("#saveAmp")
    assert page.get_attribute("#saveAmp","title")=="Choose an amp channel and confirm to overwrite it with the current preset."
    assert [p[4] for p in device.writes if p[3]==81]==[0,0,11]
    page.locator("#master").press("Home")
    page.wait_for_selector(".deliveryLine[aria-busy=true]",state="detached")
    assert device.writes[-1][-2:]==bytes([81,0])
    page.locator("#master").fill("25")
    page.wait_for_selector(".deliveryLine[aria-busy=true]",state="detached")
    assert device.writes[-1][-2:]==bytes([81,28])
    assert "into the editor" in page.get_attribute("#readAmp","title")
    assert page.get_attribute("#restoreAmp","title") == (
        "Restore the saved sound on the current amp channel. Your edits stay in the editor.")
    before_restore = page.evaluate("encode(draft)")
    page.click("#restoreAmp")
    page.wait_for_selector("#ampWait",state="hidden")
    assert page.evaluate("encode(draft)") == before_restore
    assert "restored on the amp" in page.inner_text("#delivery")
    assert page.is_disabled("#saveAmp")
    original_title = page.evaluate("card.title")
    page.evaluate("card.title='Long preset name '.repeat(5).slice(0,80)")
    page.click("#sendAmp")
    page.wait_for_selector("#ampWait",state="hidden")
    assert page.get_attribute("#delivery","title")=="Temporary preset sent · "+page.evaluate("card.title")
    page.evaluate("title=>card.title=title",original_title)
    page.click("#saveAmp")
    page.wait_for_selector("#ampConfirm")
    assert "channel 5" in page.inner_text("#ampDestination")
    assert page.inner_text("#ampCountdown") == "Confirm within 60 seconds."
    page.get_by_text("Confirm within 59 seconds.", exact=True).wait_for()
    # Advance only the browser clock. The server ticket is still valid.
    page.evaluate("window.realNow=Date.now; Date.now=()=>window.realNow()+61000")
    page.wait_for_selector("#writeAmp:disabled")
    assert "expired" in page.inner_text("#ampCountdown")
    assert SAVE not in device.writes
    page.evaluate("Date.now=window.realNow; delete window.realNow")
    details = page.inner_text("#ampDetails")
    assert details.startswith(original_title + " · ") and " / " in details
    assert "Save Level" not in details and "Playback Master" not in details
    previous=list(device.writes)
    page.click("#savePicker button:nth-child(7)")
    page.wait_for_selector("#savePicker[data-channel='7']")
    assert "Death Trash Tone" in page.inner_text("#previousSound")
    assert page.is_enabled("#writeAmp")
    assert page.inner_text("#ampCountdown") == "Confirm within 60 seconds."
    page.click("#savePicker button:nth-child(2)")
    page.wait_for_selector("#savePicker[data-channel='2']")
    assert "channel 2" in page.inner_text("#ampDestination")
    assert device.writes==previous and device.channel==4
    page.click("#cancelAmp")
    assert SAVE not in device.writes
    page.click("#arm")
    check_arm_position()
    assert "Stop sending edits" in page.get_attribute("#arm","title")
    page.evaluate("""()=>{
        window.liveTop=document.querySelector('#knobs').offsetTop;
        window.busyFrames=[];
        const line=document.querySelector('.deliveryLine');
        new MutationObserver(()=>{
            if(line.getAttribute('aria-busy')==='true'){
                const controls=document.querySelectorAll('#channelPicker button,#readAmp,#restoreAmp,#sendAmp,#saveAmp');
                busyFrames.push(controls.length===11 && [...controls].every(b=>b.disabled && getComputedStyle(b).opacity==='1'));
            }
        }).observe(line,{attributes:true,attributeFilter:['aria-busy']});
    }""")
    page.get_by_role("slider",name="Bass knob").press("ArrowUp")
    page.wait_for_selector(".deliveryLine[aria-busy=true]",state="detached")
    assert page.evaluate("busyFrames.length>0 && busyFrames.every(Boolean)"),page.evaluate("busyFrames")
    assert page.evaluate("document.querySelector('#knobs').offsetTop===liveTop")
    assert page.is_enabled("#saveAmp")
    page.get_by_role("slider",name="Bass knob").evaluate("""dial=>{
        for(let i=0;i<12;i++)
            dial.dispatchEvent(new KeyboardEvent('keydown',{key:i<7?'ArrowUp':'ArrowDown'}));
    }""")
    page.wait_for_selector(".deliveryLine[aria-busy=true]",state="detached")
    assert page.evaluate("busyFrames.every(Boolean) && document.querySelector('#knobs').offsetTop===liveTop")
    for slot,cc in [("GATE",22),("EFX",84),("MOD",56),("DLY",28),("RVB",36)]:
        page.click(f'[data-slot="{slot}"]')
        previous = page.get_attribute("#power","aria-pressed")
        page.click("#power")
        page.wait_for_selector(".deliveryLine[aria-busy=true]",state="detached")
        assert device.writes[-1][-2:]==bytes([cc,0 if previous=="true" else 127])
        page.locator(f'.block:has([data-slot="{slot}"]) .led').click()
        page.wait_for_selector(".deliveryLine[aria-busy=true]",state="detached")
        assert device.writes[-1][-2:]==bytes([cc,127 if previous=="true" else 0])
    for slot,cc in [("AMP",75),("IR",71),("MOD",58),("DLY",88),("RVB",37),("EFX",12)]:
        page.click(f'[data-slot="{slot}"]')
        fixed = slot in ("AMP","IR")
        assert page.is_hidden("#power") == fixed
        assert page.locator(f'.block:has([data-slot="{slot}"]) .led').count() == (0 if fixed else 1)
        val = 1 if page.input_value("#model")=="0" else 0
        before = len(device.writes)
        page.select_option("#model",str(val))
        page.wait_for_selector(".deliveryLine[aria-busy=true]",state="detached")
        midi = [packet[-2:] for packet in device.writes[before:]]
        assert bytes([cc,val]) in midi, (slot,midi)
        if slot in ("AMP","IR"):
            assert midi[0]==bytes([81,0]) and midi[-1]==bytes([81,28])
        assert page.get_attribute("#arm","aria-pressed")=="true"
    assert SAVE not in device.writes
    page.click('[data-slot="DLY"]')
    page.locator("#param30").fill("39")
    page.locator("#param30").press("Enter")
    page.wait_for_selector(".deliveryLine[aria-busy=true]",state="detached")
    assert device.writes[-1][-2:]==bytes([85,49])
    page.wait_for_selector("#verified.ready")
    target = page.evaluate("encode(draft)")
    original = device.write_gatt_char
    async def write(uuid,packet,response):
        if packet == SAVE:
            data = bytearray(editor.unpack(target)[2:]+bytes(8))
            device.patch = bytes(data)
        await original(uuid,packet,response)
    device.write_gatt_char = write
    # Expired confirmation must keep the same socket and draft, with no flash write.
    page.click("#saveAmp")
    page.wait_for_selector("#ampConfirm")
    ws.send_json({"cancel": True})
    page.click("#writeAmp")
    page.wait_for_selector("#delivery:text-matches('expired')")
    assert page.is_visible("#liveBody") and SAVE not in device.writes
    assert page.evaluate("encode(draft)")==target
    recovery=page.evaluate("sessionStorage.getItem(recoveryKey)")
    assert json.loads(recovery)["qr"]==target
    page.click("#saveAmp")
    page.click("#writeAmp")
    page.wait_for_selector("#ampWait",state="hidden")
    assert device.writes.count(SAVE)==1
    assert page.evaluate("sessionStorage.getItem(recoveryKey)") is None
    assert "saved at Level 90" in page.inner_text("#delivery")
    assert page.evaluate("encode(draft)")==target
    i=device.writes.index(SAVE)
    assert device.writes[i-1][-2:]==bytes([81,114])
    assert device.writes[i+1][-2:]==bytes([81,28])
    page.click("#connect")
    page.wait_for_selector("#connect.primary")
    assert page.is_visible("#connect.primary")
    assert page.is_hidden("#sendAmp")
    page.locator("#master").fill("85")
    page.reload()
    page.wait_for_selector("#verified.ready")
    assert page.input_value("#master")=="25"
    assert page.is_checked("#knobKeys")
    page.locator("#master").fill("8")
    page.reload()
    page.wait_for_selector("#verified.ready")
    assert page.input_value("#master")=="8"
    page.evaluate("value=>sessionStorage.setItem(recoveryKey,value)",recovery)
    page.reload()
    page.wait_for_selector("#verified.ready")
    page.click("#library")
    page.click("#recoverDraft")
    assert page.inner_text("#title")==json.loads(recovery)["title"]
    assert page.evaluate("encode(draft)")==target
    assert page.is_disabled("#saveAmp")
    assert len(list(editor.saved()))==1
    for width in (1280,390):
        page.set_viewport_size(dict(width=width,height=900))
        assert page.evaluate("document.documentElement.scrollWidth===Math.max(930,document.documentElement.clientWidth)")
    assert not errors,errors


if __name__ == "__main__":
    device = FakeMidi()
    with (TemporaryDirectory() as tmp, patch.object(editor,"SAVED",Path(tmp)),
          patch.object(editor.ble_probe,"connect",device.connect),
          TestClient(editor.app) as client,
          sync_playwright() as pw):
        browser=pw.chromium.launch(channel="chrome",headless=True)
        with client.websocket_connect(editor.ORIGIN.replace("http:", "ws:")+"/live?master=5&knobs=1",
                                      headers={"origin":editor.ORIGIN}) as ws:
            check_physical(isolated_page(browser),ws,device)
        device.writes.clear()
        device.air = editor.ble_probe.Air(device)
        with client.websocket_connect(editor.ORIGIN.replace("http:", "ws:")+"/live?master=10&knobs=1",
                                      headers={"origin":editor.ORIGIN}) as ws:
            check(isolated_page(browser),ws,device)
        # The transfer scenario overwrites its amp model. Start on Dual Rect here.
        panel = FakeMidi()
        with (patch.object(editor.ble_probe, "connect", panel.connect),
              client.websocket_connect(editor.ORIGIN.replace("http:", "ws:")+"/live?master=25&knobs=1",
                                       headers={"origin":editor.ORIGIN}) as ws):
            check_knob_sync(isolated_page(browser), ws, panel)
        for model, cc, offset in [("Class A30", 15, 16), ("Starlift", 14, 15),
                                  ("Jazz Clean", 80, 17), ("Twin Rvb", 80, 17)]:
            panel = FakeMidi()
            patch_data = bytearray(panel.patch)
            patch_data[9] = editor.AMPS.index(model)
            patch_data[10] = 64 if model == "Starlift" else 50
            patch_data[15] = 0
            panel.patch = bytes(patch_data)
            with (patch.object(editor.ble_probe, "connect", panel.connect),
                  client.websocket_connect(editor.ORIGIN.replace("http:", "ws:")+"/live?master=25&knobs=1",
                                           headers={"origin":editor.ORIGIN}) as ws):
                check_knob_sync(isolated_page(browser), ws, panel, (cc, offset))
        browser.close()
        print("Simulated channel transfer and knob sync OK")
