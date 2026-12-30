import editor
from check_settings import isolated_page
from playwright.sync_api import sync_playwright


def check(page):
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{editor.ORIGIN}/")
    page.wait_for_selector("#verified.ready")
    page.click('[data-slot="DLY"]')
    tap = page.locator(".tapTempo")
    time = page.locator("#param28")
    page.evaluate("() => { base[28]=draft[28]=50; redraw() }")
    page.clock.install()
    page.clock.pause_at(page.evaluate("Date.now()+1000"))
    for model in ("0", "1", "2", "3"):
        page.select_option("#model", model)
        time.fill("120")
        time.press("Enter")
        assert time.input_value() == "119.25"
        assert "503 ms" in time.get_attribute("title")
        tap.click()
        assert time.input_value() == "119.25"
        for interval, bpm in [(250,"246.61"),(500,"119.25"),(740,"81.10"),(1300,"50.11"),(60,"752.56")]:
            page.clock.fast_forward(interval)
            tap.click()
            assert time.input_value() == bpm, (model, interval, time.input_value())
            changes = page.text_content("#changeList")
            if bpm == "119.25":
                assert "DLY Time" not in changes
            else:
                assert f"DLY Time 119.25 BPM → {bpm} BPM" in changes, changes
        page.clock.fast_forward(2000)
        tap.click()
        assert time.input_value() == "752.56"
        page.click("#undo")
        assert time.input_value() == "50.11"
    page.clock.resume()
    page.wait_for_selector("#verified.ready")
    for width in (930, 1280, 1920):
        page.set_viewport_size(dict(width=width, height=850))
        box = tap.bounding_box()
        host = page.locator(".control:has(#param28)").bounding_box()
        assert box["x"] + box["width"] <= host["x"] + host["width"]
    assert not errors, errors


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        check(isolated_page(browser))
        browser.close()
        print("Tap tempo OK")
