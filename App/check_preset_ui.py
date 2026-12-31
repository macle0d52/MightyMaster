"""Browser checks for the local library, change labels and manual QR mode."""
import editor
from check_settings import isolated_page
from playwright.sync_api import sync_playwright


def check_sort(page):
    def sample(route):
        response = route.fetch()
        data = response.json()
        base = next(c for c in data["cards"] if c["slug"] == "master-of-puppets")
        data["cards"][:0] = [dict(base, saved=True, title=name, slug=f"sort-{i}",
                                 created=f"2026-12-{day}T12:00:00Z")
                             for i, (name, day) in enumerate([("Bravo", 11), ("Zulu", 13), ("alpha", 12)])]
        route.fulfill(response=response, json=data)

    page.route("**/api/library", sample)
    sort = page.locator("#librarySort")
    rows = page.locator("#results .item button:first-child")
    for expected in (["Zulu", "alpha", "Bravo"], ["alpha", "Bravo", "Zulu"]):
        page.goto(editor.ORIGIN + "/")
        page.wait_for_selector("#verified.ready")
        page.click("#library")
        for tab in ("all", "converted", "adapted", "air", "stars", "trash", "saved"):
            page.click(f'[data-tab="{tab}"]')
            assert sort.is_visible()
            assert sort.input_value() == ("az" if expected[0] == "alpha" else "newest")
            assert sort.evaluate("""el=>{
                const box=el.getBoundingClientRect(), label=el.parentElement.getBoundingClientRect();
                return box.left-label.left<75 && Math.abs(box.right-label.right)<1 &&
                  el.closest('#drawer').getBoundingClientRect().right-box.right<45;
            }""")
        assert rows.evaluate_all("els=>els.map(e=>e.firstChild.textContent)") == expected
        sort.select_option("az")
        assert rows.first.inner_text().startswith("alpha")
    sort.select_option("newest")
    assert rows.first.inner_text().startswith("Zulu")


def check_sections(page):
    for ref, section in [("master-of-puppets", "Rhythm"),
                         ("master-of-puppets~bass38", "Rhythm"),
                         ("jk-crunchy-rock~bass38", "Other")]:
        page.goto(f"{editor.ORIGIN}/chat?ref={ref}&action=save&output=hd650")
        page.wait_for_selector("#savebox", timeout=5000)
        assert page.input_value("#section") == section, ref
        assert page.input_value("#output") == "HD 650"
        if "~" in ref:
            assert ("Rhythm" in page.inner_text("#credit")) == (section == "Rhythm")
        page.select_option("#section", "Lead")
        assert page.input_value("#section") == "Lead"
        page.click("#savebox .close")
    assert page.evaluate("presetSection({slug:'master-of-puppets',section:'Clean'})") == "Clean"


def check(page):
    errors, previews = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: previews.append(r) if r.url.endswith("/api/preview") else None)
    page.set_default_timeout(10000)
    # Exercise duplicate filtering without relying on personal amp snapshots.
    def sample_channels(route):
        response = route.fetch()
        library = response.json()
        cards = [c for c in library["cards"] if not c.get("mightyAir")]
        by_slug = {c["slug"]: c for c in cards}
        for channel in range(1, 8):
            source = "master-of-puppets" if channel in (1, 6) else f"default-preset-{channel}"
            cards.append(dict(by_slug[source], slug=f"sample-{channel}", title=f"Channel {channel}",
                              mightyAir=True, channel=channel, saved=False))
        route.fulfill(response=response, json=dict(library, cards=cards))

    page.route("**/api/library", sample_channels)
    page.goto(f"{editor.ORIGIN}/")
    page.wait_for_selector("#verified.ready")
    for width in (390, 820, 929, 930, 931, 1100, 1280, 1440, 1920):
        page.set_viewport_size(dict(width=width, height=850))
        assert page.evaluate("document.documentElement.scrollWidth===Math.max(930,document.documentElement.clientWidth)")
        assert page.evaluate("""()=>{
          const box = s => document.querySelector(s).getBoundingClientRect();
          const qr = box('.work aside'), rack = box('.work section');
          return qr.left > rack.right && qr.top === rack.top
            && Math.abs(qr.right - box('.presetTools').right) < 1;
        }"""), width
        assert page.evaluate("""()=>{
            const root = document.scrollingElement;
            const nested = [...document.querySelectorAll('header *,main *')].some(el =>
                el.scrollWidth > el.clientWidth && ['auto','scroll'].includes(getComputedStyle(el).overflowX));
            root.scrollLeft = root.scrollWidth;
            const right = document.querySelector('.work aside').getBoundingClientRect().right;
            const ok = root.scrollLeft === Math.max(0,930-root.clientWidth) && right <= root.clientWidth;
            root.scrollLeft = 0;
            return ok && !nested;
        }"""), width
        assert page.is_hidden("#sendAmp") and page.is_hidden("#saveAmp")
        assert page.evaluate("""()=>{
          const rect=id=>document.getElementById(id).getBoundingClientRect();
          return rect('credit').bottom<rect('save').top && rect('save').right<rect('original').left
            && Math.abs(rect('save').top-rect('reset').top)<1
        }"""),width
        assert page.evaluate("new Set(Array.from(document.querySelectorAll('.qrActions > *'),e=>e.offsetTop)).size===1"), width
    page.click("#library")
    assert page.evaluate("""() => {
      const all = cards.filter(c=>!c.mightyAir&&!c.saved);
      const compare = new Intl.Collator('en',{numeric:true,sensitivity:'base'});
      return all.every((c,i)=>!i||compare.compare(all[i-1].title,c.title)<=0)
        && cards.slice(-7).every((c,i)=>c.channel===i+1)
    }""")
    page.fill("#query","default preset")
    assert page.locator("#results .item").count()==2
    assert page.evaluate("cards.filter(c=>c.slug.startsWith('default-preset-')).map(c=>c.slug)")==[
        "default-preset-1","default-preset-6"]
    page.click("#drawer .close")
    page.click("#qrLive")
    page.reload()
    page.wait_for_selector("#verified:text-is('Manual')")
    for width in (1100, 1280, 1440, 1920):
        page.set_viewport_size(dict(width=width,height=900))
        heights=[]
        for slot in ("GATE","EFX","AMP","IR","MOD","DLY","RVB"):
            page.click(f'.tile[data-slot="{slot}"]')
            if width == 1100:
                knobs = page.locator("#knobs .dial").evaluate_all(
                    "els => els.map(el => [el.title, el.tabIndex])")
                assert knobs and all(hint == "Drag up or down, or scroll. Hold Shift for fine control. Double-click to reset."
                                     and index == -1 for hint, index in knobs), (slot, knobs)
            heights.append(page.locator(".work").bounding_box()["height"])
            if slot=="IR":
                for level, expected in ((0,"-6.0 dB"),(50,"0.0 dB"),(100,"6.0 dB")):
                    page.fill("#param20",str(level))
                    page.press("#param20","Enter")
                    assert page.inner_text(".irDb")==expected
                    field=page.locator("#param20").bounding_box()
                    db=page.locator(".irDb").bounding_box()
                    assert db["x"]>field["x"]+field["width"]
                    assert abs(db["y"]+db["height"]/2-field["y"]-field["height"]/2)<1
                    heights.append(page.locator(".work").bounding_box()["height"])
            if slot=="DLY":
                assert "Raw code" not in page.inner_text("#knobs")
                assert "ms" in page.get_attribute("#param28","title")
        assert max(heights)-min(heights)<1,(width,heights)
    page.evaluate("""()=>{
      const patch=bytes(card.qr);
      patch[6]=0;patch[7]=31;patch[11]=0;patch[17]=0;
      choose({...card,qr:encode(patch)});
      change(()=>{draft[7]=64;draft[17]=127})
    }""")
    changes=page.text_content("#changeList")
    assert "EFX Type ≈ VX → Full" in changes and "AMP Bright OFF → ON" in changes, changes
    assert page.evaluate("base[7]===31 && changeLabel('Type',0)==='Cry'")
    page.wait_for_timeout(250)
    assert len(previews)==1 and page.is_enabled("#save")
    page.click("#generate")
    page.wait_for_selector("#verified.ready")
    with page.expect_download() as download:
        page.click("#download")
    assert download.value.path().read_bytes().startswith(b"\x89PNG")
    page.click("#undo")
    assert page.is_hidden("#qr") and not page.get_attribute("#download","href")
    page.click("#qrLive")
    page.wait_for_selector("#verified.ready")
    assert len(previews)==3 and not errors, errors

    page.evaluate("""()=>{
      for(const slot of slots){
        if(slot.switch!==null)draft[slot.switch]=on(slot)?0:1;
        for(const control of model(slot).controls)
          draft[control.offset]=draft[control.offset]===0?1:0;
      }
      status();
    }""")
    for width,height in [(930,570),(1280,720),(1920,1080)]:
        page.set_viewport_size(dict(width=width,height=height))
        page.hover("#diff")
        assert page.locator("#changeList").evaluate("""list=>{
          const r=list.getBoundingClientRect();
          return list.childElementCount>20 && r.height>0 &&
            r.left>=0 && r.right<=innerWidth && r.top>=0 && r.bottom<=innerHeight &&
            list.scrollHeight<=list.clientHeight && list.scrollWidth<=list.clientWidth;
        }"""), width
    assert not errors, errors


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome",headless=True)
        check_sort(isolated_page(browser))
        check(isolated_page(browser))
        check_sections(isolated_page(browser))
        browser.close()
        print("Preset UI OK")
