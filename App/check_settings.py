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
    assert json.loads(path.read_text()) == dict(serverPort=8769, master=71, limitMaster=True, knobKeys=True,
        syncKnobs=False, liveQR=False, showTiming=True, favorites=["master-of-puppets", "missing"])
    assert page.input_value("#master") == "25"
    assert page.get_attribute("#star", "aria-pressed") == "true"
    page.click("#openSettings")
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
    assert page.get_attribute("#star", "aria-pressed") == "false"
    assert json.loads(path.read_text())["favorites"] == ["missing"]
    page.close()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        check(browser, Path(tmp) / "settings.json")
        browser.close()
        print("Portable preferences OK")
