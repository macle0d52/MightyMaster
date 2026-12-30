"""Exercise library deletion in Chrome with isolated local storage and API."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

import editor
from test_native_qr import NATIVE


def check(page, client):
    errors = []
    page.on("pageerror",lambda exc:errors.append(str(exc)))
    page.set_default_timeout(6000)
    def route(request_route):
        request = request_route.request
        response = client.request(request.method,request.url,content=request.post_data_buffer)
        request_route.fulfill(status=response.status_code,body=response.content,content_type="application/json")
    page.route("**/api/**",route)
    copy = editor.save(dict(title="Trash test",qr=NATIVE,section="Other",output="Any"))
    page.goto(editor.ORIGIN+"/?ref="+copy["slug"])
    page.wait_for_selector("#verified.ready")
    page.click("#star")
    page.fill("#param12","37")
    page.press("#param12","Enter")
    count = int(page.inner_text("#count"))
    page.click("#library")
    page.click('[data-tab="saved"]')
    page.click(".remove")
    page.click("#trashConfirm .close")
    assert page.locator("#results .item").count()==1
    page.click(".remove")
    page.click("#moveTrash")
    page.wait_for_selector("#results .item",state="detached")
    assert int(page.inner_text("#count"))==count-1
    assert page.input_value("#param12")=="37" and page.is_hidden("#star")
    page.click('[data-tab="stars"]')
    assert not page.locator("#results .item").count()
    page.reload()
    page.wait_for_selector("#verified.ready")
    page.click("#library")
    page.click('[data-tab="trash"]')
    page.fill("#query","Trash test")
    page.click("#results .restore")
    page.wait_for_selector("#results .item",state="detached")
    page.click('[data-tab="stars"]')
    page.click("#results .item button:first-child")
    assert page.inner_text("#title")=="Trash test"
    assert page.evaluate("encode(draft)")==NATIVE
    assert int(page.inner_text("#count"))==count
    page.click("#library")
    assert page.is_hidden("#clean")
    page.click(".remove")
    page.click("#moveTrash")
    page.wait_for_selector("#results .item",state="detached")
    page.click('[data-tab="trash"]')
    page.fill("#query","no visible matches")
    page.click("#clean")
    assert "1 preset " in page.inner_text("#cleanSummary")
    page.click("#cleanConfirm .close")
    assert len(editor.library()["trash"])==1
    page.click("#clean")
    page.click("#cleanAll")
    page.wait_for_selector("#results p:text-is('Trash is empty.')")
    assert page.is_disabled("#clean")
    assert not list(editor.saved())
    assert page.evaluate("encode(draft)")==NATIVE
    assert not errors,errors


if __name__=="__main__":
    with (TemporaryDirectory() as tmp, patch.object(editor,"SAVED",Path(tmp)),
          patch.object(editor,"SETTINGS",Path(tmp)/"settings.json"),
          TestClient(editor.app,base_url=editor.ORIGIN,headers={"origin":editor.ORIGIN,"X-Tone-Editor":"1"}) as client,
          sync_playwright() as pw):
        browser=pw.chromium.launch(channel="chrome",headless=True)
        check(browser.new_page(),client)
        browser.close()
        print("Library trash OK")
