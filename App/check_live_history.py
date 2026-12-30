"""Browser regression against the running editor. Replace WebSocket before scripts run."""
import json
import editor
from check_settings import isolated_page
from playwright.sync_api import sync_playwright
from test_native_qr import NATIVE


def check(browser):
    page = isolated_page(browser)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(5000)
    snapshot = dict(channel=5, amp="Dual Rect", cab="V412", qr=NATIVE, master=25, sourceLevel=None,
                    controls=["Gain", "Level", "Bass", "Middle", "Treble", "Presence"])
    page.add_init_script("""
        window.commands = [];
        window.WebSocket = class {
          static OPEN = 1;
          readyState = 1;
          constructor(){
            setTimeout(()=>this.onmessage({data:JSON.stringify(SNAPSHOT)}),10)
          }
          send(text){
            const m=JSON.parse(text);
            window.commands.push(m.live);
            setTimeout(()=>this.onmessage({data:JSON.stringify({live:m.live,master:25,
                blocks:window.noMidi?[]:['AMP'],checkMs:50,writeMs:10})}),80)
          }
          close(){this.readyState=3}
        };
    """.replace("SNAPSHOT", json.dumps(snapshot)))
    page.goto(f"{editor.ORIGIN}/")
    page.wait_for_selector("#verified.ready")
    page.click("#connect")
    page.wait_for_selector("#arm:enabled")
    def panel_geometry():
        return page.evaluate("""() => Array.from(
            document.querySelectorAll('.work, #knobs, #knobs .dial, #knobs .extra, #preview'),
            el => {
                const rect = el.getBoundingClientRect();
                return [rect.top + scrollY, rect.height];
            })""")

    before_live = panel_geometry()
    page.click("#arm")
    assert page.is_visible("#knobs.onAir .extra")
    assert panel_geometry() == before_live

    def expect(**values):
        page.wait_for_selector(".deliveryLine[aria-busy=true]", state="detached")
        actual = page.evaluate("window.commands.splice(0).map(bytes)")
        if values:
            assert actual[-1]==page.evaluate("data()")
            for key,v in values.items():
                assert actual[-1][int(key[1:])]==v,(key,v,actual)
        else:
            assert not actual
        assert page.get_attribute("#arm", "aria-pressed") == "true"

    def edit(offset, value):
        field = page.locator(f"#param{offset}")
        field.fill(str(value))
        field.press("Enter")

    gain = int(page.input_value("#param12"))
    level = int(page.input_value("#param13"))
    expect()
    edit(12, 34)
    expect(k12=34)
    assert page.is_hidden("#timing") and page.evaluate("document.querySelector('#timing').offsetHeight")==0
    page.click("#openSettings")
    assert not page.is_checked("#showTiming")
    assert page.locator("#showTiming").evaluate("""box=>{
        const text=document.createRange();
        text.selectNodeContents(box.nextSibling);
        const gap=text.getBoundingClientRect().left-box.getBoundingClientRect().right;
        return gap>=8 && gap<=10;
    }""")
    page.check("#showTiming")
    page.click("#settings .close")
    assert page.locator(".deliveryLine > :visible").count()==0
    page.evaluate("window.noMidi=true")
    edit(13, 28)
    expect(k13=28)
    assert page.is_visible("#timing") and page.inner_text("#writeMs")=="10 ms"
    assert page.locator(".deliveryLine > :visible").count()==0
    page.evaluate("window.noMidi=false")
    assert page.inner_text("#diff")=="2 changes · Hover to view"
    page.hover("#diff")
    assert page.is_visible("#changeList")
    assert "AMP Gain" in page.inner_text("#changeList") and "AMP Level" in page.inner_text("#changeList")
    page.mouse.move(0,0)
    page.focus("#diff")
    assert page.is_visible("#changeList")
    page.keyboard.press("Escape")
    assert page.is_hidden("#changeList")
    def repeat_tab(selector):
        before = page.evaluate("[seq, commands.length]")
        page.click(selector)
        assert page.evaluate("[seq, commands.length]") == before

    repeat_tab("#edited")
    page.click("#original")
    expect(k12=gain,k13=level)
    repeat_tab("#original")
    assert page.is_disabled("#param12")
    page.click("#edited")
    expect(k12=34,k13=28)
    page.click("#reset")
    expect(k12=gain,k13=level)
    page.click("#undo")
    expect(k12=34,k13=28)
    page.click("#redo")
    expect(k12=gain,k13=level)
    page.click("#undo")
    expect(k12=34,k13=28)
    page.click("#original")
    expect(k12=gain,k13=level)
    page.click("#undo")
    expect(k12=34)
    page.click("#redo")
    expect(k13=28)
    page.click('[data-slot="EFX"]')
    page.click("#power")
    expect(k5=0)
    page.click("#undo")
    expect(k5=127)
    page.select_option("#model","6")
    expect(k6=6)
    page.locator("#param7").get_by_role("button",name="Off",exact=True).click()
    expect(k7=0)
    page.click('[data-slot="AMP"]')
    page.select_option("#model","3")
    expect(k11=3)
    page.click('[data-slot="IR"]')
    page.select_option("#model","8")
    expect(k19=8)
    page.click('#original')
    expect(k6=5,k11=7,k19=4)
    page.click('#edited')
    expect(k6=6,k11=3,k19=8)
    page.click('[data-slot="MOD"]')
    page.select_option("#model","3")
    page.wait_for_timeout(30)
    page.evaluate("""() => {
      $('model').value='4'; $('model').onchange();
      $('param23').value=43; $('param23').onchange();
      $('power').click()
    }""")
    expect(k21=127,k22=4,k23=43)
    page.click('#reset')
    expect(k22=1,k21=0,k6=5,k11=7,k19=4)
    page.click('#undo')
    expect(k22=4,k23=43)
    page.click("#arm")
    page.click("#reset")
    page.wait_for_timeout(150)
    assert not page.evaluate("window.commands")
    check_modes(page)
    assert not errors, errors
    page.close()


def check_modes(page):
    rows = page.evaluate("""() => {
      const result=[];
      for(const [i,s] of slots.entries()){
        block=i;
        for(const [j,m] of s.models.entries()){
          if(s.model!==null)draft[s.model]=j;
          redraw(false);
          for(const p of m.controls){
            const el=document.getElementById('param'+p.offset);
            if(el.classList.contains('modeChoices')){
              result.push([s.slot,m.name,p.name,el.children.length]);
            }else if(el.type!=='number')throw Error(m.name+' '+p.name)
          }
        }
      }
      return result
    }""")
    assert rows==[
        ["EFX","Touch Wah","Type",4],["EFX","U-Vibe","Mode",2],["EFX","Katana","Boost",2],
        ["AMP","Jazz Clean","Bright",2],["AMP","Twin Rvb","Bright",2],["AMP","Starlift","Contour",3],
        ["MOD","U-Vibe","Mode",2]],rows
    for raw in (100,79):
        page.evaluate("""raw=>{
          const patch=bytes(card.qr);patch[11]=2;patch[17]=raw;
          choose({...card,qr:encode(patch)})
        }""",raw)
        assert page.evaluate("draft[17]") == raw
        group=page.locator("#param17")
        assert group.locator('[aria-pressed=true]').inner_text()=="≈ On"
        group.locator("button").first.click()
        assert page.evaluate("draft[17]")==0
        group.locator("button").last.click()
        assert page.evaluate("draft[17]")==127
        page.click("#original")
        assert group.locator("button").first.is_disabled()
        page.click("#edited")
        page.click("#reset")
        assert page.evaluate("draft[17]")==raw

    page.reload()
    page.wait_for_selector("#verified.ready")
    page.click("#openSettings")
    assert page.is_checked("#showTiming")
    page.uncheck("#showTiming")
    page.keyboard.press("Escape")
    page.reload()
    page.wait_for_selector("#verified.ready")
    assert not page.is_checked("#showTiming")


if __name__ == "__main__":
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(channel="chrome", headless=True)
        check(chrome)
        chrome.close()
        print("Live chain history OK")
