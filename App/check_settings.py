"""Chrome preference tests with a private settings file per browser profile."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from playwright.sync_api import sync_playwright
import editor


def isolated_page(browser, path=None, **options):
    page = browser.new_page(**options)
    if path is None:
        tmp = TemporaryDirectory()
        path = Path(tmp.name) / "settings.json"
        page.on("close", lambda _: tmp.cleanup())

    def route(r):
        with patch.object(editor, "SETTINGS", path):
            result = editor.process("settings", r.request.post_data_buffer)
        r.fulfill(json=result)

    page.route("**/api/settings", route)
    return page


def check(browser, path):
    page = isolated_page(browser, path)
    page.add_init_script("""localStorage.setItem('guitarTone.favorites.v1','["master-of-puppets","missing"]');
        localStorage.setItem('guitarTone.master.v1','71');
        localStorage.setItem('guitarTone.knobKeys','on');
        localStorage.setItem('mightyMaster.syncKnobs','off');
        localStorage.setItem('guitarTone.showTiming','on');
        localStorage.setItem('guitarTone.liveQR','off');""")
    url = editor.ORIGIN + "/?ref=master-of-puppets"
    sockets = []
    page.on("websocket", sockets.append)
    page.goto(url)
    page.wait_for_selector("#star[aria-pressed]")
    page.wait_for_function("()=>!saving")
    assert json.loads(path.read_text()) == dict(autoConnect=False, keepPresetOnConnect=False, startupAmpChannel=1, startupMode="default", startupPreset="",
        lastPreset="master-of-puppets", serverPort=8769, master=71, limitMaster=True, knobKeys=True,
        syncKnobs=False, liveQR=False, showTiming=True, favorites=[])
    assert page.input_value("#master") == "25"
    assert page.get_attribute("#star", "aria-pressed") == "false"
    page.click("#openSettings")
    assert page.input_value("#startupMode")=="default"
    assert page.is_enabled("#startupMode")
    assert page.is_disabled("#startupAmpChannel")
    assert page.input_value("#serverPort") == "8769"
    page.fill("#serverPort", "18771")
    page.click("#savePort")
    page.wait_for_selector('#portHelp:has-text("Saved 18771")')
    page.uncheck("#limitMaster")
    assert page.input_value("#master") == "25"
    page.click("#settings .close")
    with page.expect_response("**/api/settings"):
        page.click("#star")
    assert not sockets
    page.close()
    page = isolated_page(browser, path)
    page.goto(url)
    page.wait_for_selector("#star[aria-pressed]")
    assert page.input_value("#master") == "71"
    assert page.input_value("#serverPort") == "18771"
    assert not page.is_checked("#limitMaster")
    assert page.is_checked("#knobKeys") and page.is_checked("#showTiming")
    assert not page.is_checked("#syncKnobs")
    assert page.get_attribute("#qrLive","aria-checked") == "false"
    assert page.get_attribute("#star", "aria-pressed") == "true"
    assert json.loads(path.read_text())["favorites"] == ["master-of-puppets"]
    page.close()


def check_startup(browser, path):
    page = isolated_page(browser, path)
    def launch(expected, query=""):
        page.goto(editor.ORIGIN + "/" + query)
        page.wait_for_function("slug=>card?.slug===slug&&!saving", arg=expected, timeout=5000)
    def select(mode, slug=None):
        page.click("#openSettings")
        page.select_option("#startupMode", mode)
        if slug:
            page.select_option("#startupPreset", slug)
        page.wait_for_function("()=>!saving")
        page.click("#settings .close")
    channel = next((c["slug"] for c in editor.library_state()["cards"] if c.get("channel")==1),
                   "default-preset-1")
    launch(channel)
    select("specific", "jk-crunchy-rock")
    launch("jk-crunchy-rock")
    launch("master-of-puppets", "?ref=master-of-puppets")
    launch("jk-crunchy-rock")
    select("default")
    launch(channel)
    select("last")
    launch("jk-crunchy-rock", "?ref=jk-crunchy-rock")
    launch("jk-crunchy-rock")
    path.write_text(json.dumps(dict(startupMode="specific", startupPreset="gone")))
    launch(channel)
    page.close()


def check_auto_connect(browser, path):
    from test_native_qr import NATIVE
    path.write_text(json.dumps(dict(startupMode="specific", startupPreset="jk-crunchy-rock",
                                    master=71, limitMaster=True)))
    page = isolated_page(browser, path)
    page.set_default_timeout(5000)
    page.add_init_script("""
      window.attempts=[];
      window.WebSocket=class{
        static OPEN=1;
        readyState=1;
        constructor(url){
          attempts.push(url);
          window.reply=msg=>this.onmessage({data:JSON.stringify(msg)})
        }
        close(){}
        send(){throw Error('Unexpected write')}
      }
    """)
    def launch(route="/"):
        page.goto(editor.ORIGIN+route)
        page.wait_for_function("()=>card && !saving")
    launch()
    assert page.is_visible("#appVersion")
    version = page.inner_text("#appVersion")
    assert version.startswith("v") and "Mighty Master " + version[1:] + " " in (
        Path(__file__).with_name("editor.html").read_text("utf8"))
    assert not page.evaluate("attempts")
    page.click("#openSettings")
    assert not page.is_checked("#autoConnect")
    assert not page.is_checked("#keepPresetOnConnect")
    assert page.input_value("#startupAmpChannel") == "1"
    for enabled in (False, True, False, True):
        page.set_checked("#autoConnect", enabled)
        assert page.is_disabled("#startupMode") == enabled
        assert page.is_disabled("#startupPreset") == enabled
        assert page.is_enabled("#startupAmpChannel") == enabled
        assert page.input_value("#startupMode") == "specific"
        assert page.input_value("#startupPreset") == "jk-crunchy-rock"
        assert "preset from Startup amp channel" in page.inner_text("#startupHelp")
        assert page.evaluate("()=>{const d=document.querySelector('#settings');return d.scrollWidth<=d.clientWidth}")
    page.wait_for_function("()=>!saving")
    assert not page.evaluate("attempts")
    launch()
    assert page.evaluate("attempts.length===1 && attempts[0].includes('master=25')")
    assert page.evaluate("attempts[0].includes('startupAmpChannel=1')")
    page.evaluate("reply({error:'Mighty Air not found.'})")
    assert page.evaluate("card.slug==='jk-crunchy-rock' && attempts.length===1")
    assert page.inner_text("#connect")=="Connect"
    page.click("#connect")
    assert page.evaluate("attempts.length===2 && !attempts[1].includes('startupAmpChannel')")
    page.evaluate("reply({error:'Mighty Air not found.'})")
    for channel in ("7", "0"):
        page.click("#openSettings")
        assert page.is_disabled("#startupMode") and page.is_disabled("#startupPreset")
        assert page.is_enabled("#startupAmpChannel")
        page.select_option("#startupAmpChannel", channel)
        page.uncheck("#autoConnect")
        assert page.is_disabled("#startupAmpChannel")
        assert page.input_value("#startupAmpChannel") == channel
        page.check("#autoConnect")
        assert page.is_enabled("#startupAmpChannel")
        assert page.input_value("#startupAmpChannel") == channel
        page.wait_for_function("()=>!saving")
        page.click("#settings .close")
        launch()
        assert page.input_value("#startupAmpChannel") == channel
        assert page.evaluate("new URL(attempts[0]).searchParams.get('startupAmpChannel')") == (
            channel if channel != "0" else None)
        page.evaluate("reply({error:'Mighty Air not found.'})")
    launch("/?ref=master-of-puppets")
    assert page.evaluate("card.slug==='master-of-puppets' && !attempts.length")
    launch("/chat?ref=master-of-puppets")
    assert not page.evaluate("attempts")
    launch()
    page.evaluate("data=>reply(data)",dict(qr=NATIVE, channel=5, amp="Dual Rect",
                  cab="V412", master=25, sourceLevel=None, syncKnobs=True))
    page.wait_for_function("()=>card.liveCopy && card.snapshot.channel===5")
    assert page.evaluate("attempts.length===1")
    assert page.inner_text("#connection") == "Connected"
    page.evaluate("data=>reply(data)",dict(qr=NATIVE, channel=5, amp="Dual Rect", firmwareVersion="2.3",
                  cab="V412", master=25, sourceLevel=None, syncKnobs=True))
    assert page.inner_text("#connection") == "Connected"
    assert page.inner_text("#ampFirmware") == "FW 2.3"
    for percent in (19, 0, 20, 21, 40, 41, 20, None, 100):
        page.evaluate("value => reply({batteryPercent:value})", percent)
        assert page.inner_text("#ampBattery") == ("" if percent is None else f"{percent}%")
        if percent is not None:
            expected = ("rgb(255, 119, 119)" if percent <= 20 else
                        "rgb(255, 209, 102)" if percent <= 40 else "rgb(126, 223, 193)")
            assert page.eval_on_selector("#ampBattery", """el => [
                getComputedStyle(el).color, getComputedStyle(el, '::before').color
            ]""") == [expected, expected]
    assert page.is_hidden("#ampUsb")
    for present in (True, False, True):
        page.evaluate("value => reply({ampUsb:value})", present)
        assert page.is_visible("#ampUsb") == present
        assert page.get_attribute("#ampUsb", "title") == "PC USB Connected"
        assert page.get_attribute("#ampUsb", "aria-label") == "PC USB Connected"
        assert page.inner_text("#ampBattery") == "100%"
        page.hover("#ampBattery")
        assert page.get_attribute("#ampBattery", "title") == (
            "The battery level may read higher than it actually is while charging.")
    for width in (930, 1024, 1031, 1151, 1201, 1280, 1920):
        page.set_viewport_size(dict(width=width, height=900))
        assert page.evaluate("""() => {
            const bar=document.querySelector('.top'), info=document.querySelector('#ampInfo');
            return bar.scrollWidth<=bar.clientWidth && info.getBoundingClientRect().left >=
                document.querySelector('.device').getBoundingClientRect().right
        }"""), width
    page.evaluate("reply({error:'Bluetooth disconnected.'})")
    assert page.inner_text("#connection") == "Bluetooth disconnected."
    assert page.is_visible("#appVersion")
    assert page.is_hidden("#ampUsb")
    assert not page.inner_text("#ampInfo").strip()
    assert json.loads(path.read_text())["startupPreset"]=="jk-crunchy-rock"
    page.click("#openSettings")
    page.check("#keepPresetOnConnect")
    assert page.is_enabled("#startupMode") and page.is_enabled("#startupPreset")
    assert page.is_enabled("#startupAmpChannel")
    page.wait_for_function("()=>!saving")
    page.click("#settings .close")
    snapshot = dict(qr=NATIVE, channel=5, amp="Dual Rect", cab="V412", master=25,
                    sourceLevel=None, syncKnobs=True, knobRevision=0)
    launch()
    assert page.is_checked("#keepPresetOnConnect")
    assert page.evaluate("attempts.length===1")
    page.evaluate("data=>reply(data)", snapshot)
    assert page.evaluate("card.slug==='jk-crunchy-rock'")
    assert page.is_disabled("#arm") and page.is_enabled("#sendAmp")
    page.evaluate("window.WebSocket.prototype.send=text=>window.sent=JSON.parse(text)")
    page.click("#readAmp")
    assert page.evaluate("sent.read===true")
    page.evaluate("data=>reply(data)", snapshot)
    page.wait_for_function("()=>card.liveCopy && card.snapshot.channel===5")
    launch("/?ref=master-of-puppets")
    before = page.evaluate("encode(draft)")
    gain = page.locator("#param12")
    gain.fill("23" if gain.input_value()!="23" else "24")
    gain.press("Tab")
    edited = page.evaluate("encode(draft)")
    assert edited != before
    page.click("#connect")
    page.evaluate("data=>reply(data)", snapshot)
    page.evaluate("reply({channel:5,knobs:{12:71},knobRevision:1})")
    assert page.evaluate("card.slug==='master-of-puppets' && encode(draft)") == edited
    assert not page.locator("dialog[open]").count()
    assert page.is_disabled("#arm") and page.is_enabled("#readAmp")
    page.click("#undo")
    assert page.evaluate("encode(draft)") == before
    page.close()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        check(browser, Path(tmp) / "settings.json")
        check_startup(browser, Path(tmp) / "settings.json")
        check_auto_connect(browser, Path(tmp) / "auto.json")
        browser.close()
        print("Portable preferences OK")
