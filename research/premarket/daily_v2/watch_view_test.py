from pathlib import Path
from playwright.sync_api import sync_playwright
from watch_daily import select
assert not select([]) and not select([dict(bucket='EXCLUDED')])
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome')
    page=browser.new_page(viewport={'width':360,'height':800},is_mobile=True,has_touch=True,offline=True)
    page.goto(Path('watch/V3_WATCH_20261218.html').resolve().as_uri())
    assert page.locator('article').count()==13
    assert page.locator('article').filter(has_text='지지 회복과 압축').count()==6
    page.locator('summary').first.tap()
    assert page.locator('details[open]').count()==1
    assert page.evaluate('document.documentElement.scrollWidth<=360')
    page.screenshot(path='watch/phone.png')
    page.evaluate("Date.now=()=>Date.parse('2026-12-21T15:30:00+09:00');update()")
    assert page.locator('[data-done]').count()==13
    print('WATCH_TOUCH_AND_WINDOW_OK')
    browser.close()
