"""Test the actual generated HTML offline on an Android-sized viewport."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import json
root=Path('v3')
d=json.loads((root/'brief.json').read_text())
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',args=['--disable-background-networking'])
    page=browser.new_page(viewport={'width':360,'height':800},is_mobile=True,has_touch=True,offline=True)
    page.goto((root/'ULTIMATE_V3.html').resolve().as_uri(),timeout=90000)
    assert page.locator('#n').inner_text()=='13건'
    for pick,cnt in [('전체',351),('구간 내부 · WATCH',2),('WATCH',271),('TOP A',0),('지지 회복 · WATCH',13)]:
        page.select_option('#mode',pick)
        assert page.inner_text('#n')==str(cnt)+'건'
    page.fill('#q','092300')
    assert page.locator('article').count()==1 and '현우산업' in page.inner_text('h2')
    page.locator('article button').tap()
    page.wait_for_function('document.querySelector("article img")?.naturalWidth>0')
    assert page.evaluate('document.documentElement.scrollWidth')<=360
    page.screenshot(path='v3/phone.png',full_page=True)
    print('PHONE_LAYOUT_AND_SEARCH_OK')
    browser.close()
