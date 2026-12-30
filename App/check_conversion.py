"""Desktop smoke test using local QR fixtures and a simulated MIDI connection."""
from pathlib import Path

from check_settings import isolated_page
from playwright.sync_api import sync_playwright, expect

import editor
from compare_qr import read_payload
from test_live import FakeMidi

CACHE = Path(__file__).resolve().parents[1] / "Data/BrowserFixtures"


def check(page):
    errors, posts, connections = [], [], []
    device = FakeMidi()
    page.on("pageerror", lambda error: errors.append(str(error)))
    def record(request):
        if request.method == "POST":
            endpoint = request.url.split("/")[-1]
            posts.append((endpoint, request.post_data_json if endpoint == "settings" else None))

    page.on("request", record)
    def intercept(socket):
        connections.append(socket.url)
        socket.on_message(device.writes.append)
    page.route_web_socket("**/live*", intercept)
    page.set_default_timeout(6000)
    page.goto(editor.ORIGIN + "/?ref=master-of-puppets")
    page.wait_for_selector("#verified.ready")

    def load(slug, event=None):
        path = CACHE / (slug + ".img")
        if event:
            page.evaluate("""([event,bytes])=>{
                const dt=new DataTransfer();
                dt.items.add(new File([new Uint8Array(bytes)],'example.png',{type:'image/png'}));
                window.dispatchEvent(event==='drop'?new DragEvent(event,{dataTransfer:dt}):
                    new ClipboardEvent(event,{clipboardData:dt}));
            }""", [event,list(path.read_bytes())])
        else:
            page.set_input_files("#file",path)
        return read_payload(path)

    def draft():
        return page.evaluate("encode(draft)")

    start = draft()
    page.fill("#param13","37")
    page.press("#param13","Tab")
    changed = draft()
    assert changed != start
    load("basic-crunch")
    page.click("#conversion .actions .close")
    assert draft() == changed
    source = load("basic-crunch","drop")
    page.click("#useConversion")
    page.click("#confirm .close")
    assert draft() == changed
    load("basic-crunch","paste")
    page.click("#useConversion")
    page.click("#discard")
    expected = editor.conversion_plan(source)["qr"]
    assert draft() == expected
    assert page.inner_text("#title").startswith("[Converted]")
    if any(c["qr"] == expected for c in editor.saved(converted=True)):
        assert "?ref=user-" in page.url
    trial = load("80s-hair-metal")
    page.wait_for_selector("#conversion[open]")
    assert page.is_disabled("#useConversion")
    page.get_by_role("button", name="Try Fireman HBE").click()
    assert page.is_disabled("#useConversion")
    page.get_by_role("button", name="Try V412").click()
    expect(page.locator("#conversionLevel")).to_have_text("Level 20")
    expect(page.locator("#targetChain")).to_contain_text("Fireman HBE")
    page.click("#conversion .actions .close")
    assert draft() == expected
    load("80s-hair-metal")
    page.get_by_role("button", name="Try Fireman HBE").click()
    page.get_by_role("button", name="Try V412").click()
    page.click("#useConversion")
    assert draft() == editor.conversion_plan(trial,dict(amp=6,cab=7))["qr"]
    assert page.inner_text("#title").startswith("[Adapted]")
    if any(c["qr"] == draft() for c in editor.saved(adapted=True)):
        assert "?ref=user-" in page.url
    source = load("4thoseabout")
    page.wait_for_selector("#conversion[open]")
    for width in (1100,1280,1920):
        page.set_viewport_size(dict(width=width,height=768))
        assert page.locator("#conversion").evaluate("el=>el.scrollWidth<=el.clientWidth")
    assert page.is_disabled("#useConversion")
    assert page.locator("#replacements .tryModel").count() == 1
    page.locator("#replacements .tryModel").click()
    assert page.is_disabled("#useConversion")
    page.select_option("select[name=amp]","0")
    assert page.is_disabled("#useConversion")
    page.select_option("select[name=cab]","2")
    expect(page.locator("#conversionLevel")).to_have_text("Level 20")
    page.click("#useConversion")
    assert draft() == editor.conversion_plan(source,dict(amp=0,cab=2))["qr"]
    native = load("1-my-clean-clapton")
    page.wait_for_function("qr=>encode(draft)===qr",arg=native)
    assert not page.is_visible("#conversion")
    assert posts[0][0] == "settings" and "init" in posts[0][1]
    assert posts[1] == ("settings", {"update": {"lastPreset": "master-of-puppets"}})
    assert {name for name, _ in posts[2:]} == {"preview", "import", "convert"}
    assert not errors and not connections and not device.writes, (errors,connections)


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome",headless=True)
        check(isolated_page(browser))
        browser.close()
        print("QR conversion checks passed")
