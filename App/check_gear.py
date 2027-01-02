"""Gear guide, status stability and MIDI isolation checks in a browser."""
import editor
from check_settings import isolated_page
from playwright.sync_api import sync_playwright
from test_native_qr import NATIVE
from pathlib import Path
import json
import argparse


def check(browser, width, screenshots=None):
    p=isolated_page(browser, viewport={"width":width,"height":830})
    p.set_default_timeout(4500)
    errors=[]
    p.on("pageerror",lambda e:errors.append(str(e)))
    p.add_init_script("""
        window.messages=[];
        window.WebSocket=class{
          static OPEN=1;
          readyState=1;
          constructor(){window.panelEvent=data=>this.onmessage({data:JSON.stringify({drumPanel:data})});setTimeout(()=>this.onmessage({data:JSON.stringify({
            supportsDrums:true,drumEdits:true,channel:5,qr:QR_VALUE,amp:'Dual Rect',cab:'V412',master:25,sourceLevel:null})}),10)}
          send(s){
            const m=JSON.parse(s);messages.push(m);
            if(m.drums){
              if(m.drums==='stop' && window.dropStop){setTimeout(()=>this.onclose(),50);return}
              setTimeout(()=>{if(m.drums==='stop')window.stopAck=true;this.onmessage({data:s})},120);return
            }
            setTimeout(()=>this.onmessage({data:JSON.stringify({master:m.master,sourceLevel:90})}),m.master===100?1600:380)
          }
          close(){window.closedAfterStop=!!window.stopAck}
        }
    """.replace("QR_VALUE",json.dumps(NATIVE)))
    p.goto(f"{editor.ORIGIN}/?ref=master-of-puppets")
    p.wait_for_selector("#gearOpen:enabled")
    p.wait_for_selector("#verified.ready")
    assert p.is_visible("#drumToggle") and p.is_disabled("#drumToggle")
    assert p.is_visible("header #library + #import")
    assert p.locator("#channelPicker button:disabled").count()==7
    assert p.is_disabled("#readAmp") and p.is_disabled("#restoreAmp")
    assert p.is_disabled("#arm") and p.is_disabled("#drumTempo")
    if width == 1280:
        height = p.locator("#live").bounding_box()["height"]
        for size in (820, 960, 1024, 1101, 1440, 1920, width):
            p.set_viewport_size({"width": size, "height": 830})
            assert p.locator("#live").bounding_box()["height"] == height, size
            assert p.evaluate("""() => {
                const box = id => document.getElementById(id).getBoundingClientRect();
                const mid = id => box(id).top + box(id).height / 2;
                return ['drumStyle','drumTempo','drumLevel','drumToggle'].every(
                    id => Math.abs(mid(id) - mid('drumTitle')) < 1
                ) && box('drumToggle').right <= box('drumPanel').right;
            }"""), size
    p.click("#connect")
    p.wait_for_selector("#live.online #liveBody")
    assert p.evaluate("""() => {
        const box = id => document.getElementById(id).getBoundingClientRect();
        return box('masterDial').right < box('connection').left &&
               box('masterDial').right < box('drumPanel').left;
    }""")
    gap=p.evaluate("""() => document.querySelector('#drumPanel').getBoundingClientRect().top -
        document.querySelector('#patch').parentElement.getBoundingClientRect().bottom""")
    assert gap==12,gap
    assert p.is_visible("#drumToggle")
    p.wait_for_timeout(250)
    assert not p.evaluate("messages")
    p.evaluate("""()=>{
      const level=document.querySelector('#drumLevel');
      level.value=75;level.dispatchEvent(new Event('input'));
      panelEvent({playing:true,level:26})
    }""")
    assert p.input_value("#drumLevel")=="26" and p.inner_text("#drumToggle")=="Stop"
    p.evaluate("panelEvent({playing:false,level:0})")
    assert p.input_value("#drumLevel")=="0" and p.inner_text("#drumToggle")=="Start"
    p.evaluate("""()=>{
      for(const id of ['drumStyle','drumTempo']){
        const input=document.getElementById(id);
        input.value=id==='drumStyle'?'Rock':'110';
        input.dispatchEvent(new Event('input'))
      }
      panelEvent({style:2,bpm:134});
      panelEvent({style:11,bpm:240})
    }""")
    assert p.input_value("#drumStyle")=="Metal" and p.input_value("#drumTempo")=="134"
    p.evaluate("panelEvent({level:10,style:0,bpm:100})")
    p.wait_for_timeout(300)
    assert not p.evaluate("messages")
    for selector,delta,value in [("#drumTempo",-120,"101"),("#drumLevel",120,"9")]:
        p.hover(selector)
        top=p.evaluate("scrollY")
        p.mouse.wheel(0,delta)
        p.wait_for_timeout(250)
        assert p.input_value(selector)==value
        assert not p.locator(selector).evaluate("el=>el===document.activeElement")
        assert p.evaluate("scrollY")==top
    assert p.evaluate("messages.splice(0).map(m=>m.drums)")==[
        dict(action="edit",bpm=101),dict(action="edit",level=9)]
    p.fill("#drumTempo","")
    p.locator("#drumTempo").press_sequentially("120",delay=30)
    p.wait_for_timeout(400)
    assert p.evaluate("messages.length")==1
    p.fill("#drumLevel","101")
    p.wait_for_timeout(260)
    p.fill("#drumLevel","0")
    p.wait_for_timeout(400)
    assert p.evaluate("messages.length")==2
    p.select_option("#drumStyle","Rock")
    p.wait_for_timeout(400)
    assert p.evaluate("messages.length")==3
    toggle=p.locator("#drumToggle")
    assert toggle.inner_text()=="Start"
    assert "Stop before disconnecting" not in p.inner_text("#drumPanel")
    start_style=toggle.evaluate("el=>[el.offsetWidth,getComputedStyle(el).backgroundColor]")
    toggle.click()
    p.wait_for_selector("#drumToggle.playing:enabled")
    p.wait_for_timeout(200)
    assert toggle.inner_text()=="Stop"
    stop_style=toggle.evaluate("el=>[el.offsetWidth,getComputedStyle(el).backgroundColor]")
    assert start_style[0]==stop_style[0] and start_style[1]!=stop_style[1], (start_style,stop_style)
    p.select_option("#drumStyle","Blues")
    p.wait_for_timeout(200)
    assert p.input_value("#drumTempo")=="120"
    assert toggle.inner_text()=="Stop"
    p.fill("#drumTempo","")
    toggle.click()
    p.wait_for_selector("#drumToggle:not(.playing):enabled")
    assert toggle.inner_text()=="Start" and p.is_hidden("#drumStatus")
    assert p.evaluate("messages.splice(0).map(m=>m.drums)")==[
        dict(action="edit",bpm=120),dict(action="edit",level=0),dict(action="edit",style=5,bpm=120),
        dict(action="start",bpm=120,level=0,style=5),dict(action="edit",style=3,bpm=120),"stop"]
    assert p.is_visible("#drumTempo")
    assert p.is_enabled("#arm")
    p.click("#arm")
    p.hover("#master")
    p.wait_for_timeout(200)  # Let the Live Control activation transition finish.

    def button_styles():
        return p.evaluate("""() => ['sendAmp','restoreAmp','readAmp','arm','saveAmp'].map(id=>{
            const button=document.getElementById(id), style=getComputedStyle(button);
            const {x,y,width,height}=button.getBoundingClientRect();
            return [x+scrollX,y+scrollY,width,height,style.opacity,style.color,style.backgroundColor,style.borderColor];
        })""")

    def y():
        return p.evaluate("""() => ['#drumPanel','.titlebar','#chain','#gearOpen'].map(s=>
            document.querySelector(s).getBoundingClientRect().top+scrollY)""")
    master_hint = "Drag up or down, or scroll. Hold Shift for fine control."
    for selector in ("#master", "#masterValue", 'label[for="master"]'):
        assert p.get_attribute(selector, "title") == master_hint
    for button in ("sendAmp","restoreAmp","save"):
        assert p.get_attribute("#"+button,"title")
    p.evaluate("""() => {
        window.shown=[];
        const node=document.getElementById('sending');
        new MutationObserver(()=>{if(!node.hidden)shown.push(performance.now()-started)})
            .observe(node,{attributes:true,attributeFilter:['hidden']});
    }""")
    for value in (22,8,100,0):
        p.evaluate("window.started=performance.now()")
        initial=y()
        styles=button_styles()
        p.locator("#master").fill(str(value))
        p.wait_for_selector(".deliveryLine[aria-busy=true]",state="attached")
        current=button_styles()
        assert current==styles,[(i,a,b) for i,(a,b) in enumerate(zip(styles,current)) if a!=b]
        assert p.locator("#sendAmp:disabled,#restoreAmp:disabled,#readAmp:disabled").count()==3
        if value==100:
            p.wait_for_selector("#sending")
        during=y()
        p.wait_for_selector(".deliveryLine[aria-busy=false]",state="attached")
        current=button_styles()
        assert current==styles,[(i,a,b) for i,(a,b) in enumerate(zip(styles,current)) if a!=b]
        assert p.is_hidden("#sending")
        shown=p.evaluate("shown")
        assert len(shown)==int(value in (100,0)) and all(t>=999 for t in shown),shown
        assert initial==during==y(),(width,initial,during,y())
    assert not errors,errors
    before=p.evaluate("[encode(draft),messages.length]")
    if width<600:
        p.click("#gearRef")
    else:
        p.locator('[data-slot="AMP"]').hover()
        p.wait_for_selector('#gearPeek button')
        assert "Mesa/Boogie" in p.inner_text("#gearPeek")
        p.click("#gearPeek button")
    assert p.locator("#gearList button").count()==61
    p.wait_for_timeout(180)
    if screenshots is not None:
        p.locator("#gearBook").screenshot(path=str(screenshots / f"book{width}.png"))
    assert p.evaluate("document.documentElement.scrollWidth===Math.max(930,document.documentElement.clientWidth)")
    assert p.evaluate("document.getElementById('gearEntry').scrollWidth<=document.getElementById('gearEntry').clientWidth")
    p.fill("#gearSearch","Marshall JCM800")
    assert "Brit 800" in p.inner_text("#gearEntry")
    p.fill("#gearSearch","")
    p.select_option("#gearFilter","EFX")
    assert p.locator("#gearList button").count()==14
    p.locator("#gearList button").filter(has_text="T Screamer").click()
    assert "Tube Screamer" in p.inner_text("#gearEntry")
    p.locator(".gearPair button").first.click()
    assert "Dual Rect" in p.inner_text(".gearTitle h3")
    p.keyboard.press("Escape")
    p.click("#gearRef")
    p.click("#closeBook")
    assert p.evaluate("[encode(draft),messages.length]")==before
    assert p.get_attribute("#arm","aria-pressed")=="true"
    assert p.is_visible("#drumTempo")
    p.fill("#drumTempo","120")
    p.evaluate("""()=>{
        messages.length=0;window.stopAck=false;
        document.querySelector('#drumToggle').click();
        document.querySelector('#connect').click();
    }""")
    p.wait_for_selector("#connect.primary")
    assert p.evaluate("closedAfterStop && messages.length===2 && messages[0].drums.action==='start' && messages[1].drums==='stop'")
    assert p.is_visible("#drumToggle") and p.is_disabled("#drumToggle")
    assert p.is_visible("header #library + #import")
    assert p.locator("#channelPicker button:disabled").count()==7
    assert p.is_disabled("#readAmp") and p.is_disabled("#restoreAmp")
    assert p.is_disabled("#arm") and p.is_disabled("#drumTempo")
    p.click("#connect")
    p.wait_for_selector("#live.online #liveBody")
    assert p.evaluate("""() => {
        const box = id => document.getElementById(id).getBoundingClientRect();
        return box('masterDial').right < box('connection').left &&
               box('masterDial').right < box('drumPanel').left;
    }""")
    p.evaluate("""()=>{
        messages.length=0;window.dropStop=true;
        document.querySelector('#drumToggle').click();
        document.querySelector('#connect').click();
    }""")
    p.wait_for_selector("#connect.primary")
    assert p.evaluate("messages.length===2 && messages[1].drums==='stop'")
    assert "Drum stop unconfirmed" in p.inner_text("#connection")
    assert not errors,errors
    p.close()
    print(width,"OK")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("screenshots", nargs="?", type=Path)
    args = parser.parse_args()
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel="chrome",headless=True)
        for w in (1280,390,820):
            check(b, w, args.screenshots)
        b.close()
