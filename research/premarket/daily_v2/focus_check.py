from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome')
    page=browser.new_page(viewport={'width':360,'height':800},is_mobile=True,has_touch=True,offline=True)
    page.add_init_script("Date.now=()=>Date.parse('2026-12-20T10:00:00+09:00')")
    page.goto(Path('layers/ULTIMATE_V3_focus.html').resolve().as_uri(),timeout=90000)
    for mode,n in [('구조 확인 · WATCH',7),('구조와 기술 조건 충족',1),('구조 확인 · 기술 조건 미달',6)]:
        page.select_option('#mode',value=mode)
        assert page.locator('article').count()==n
    page.fill('#q','092300')
    assert '10억원 미만' in page.inner_text('article') and '관찰 전용' in page.inner_text('article')
    assert page.evaluate('document.documentElement.scrollWidth<=360')
    page.screenshot(path='layers/phone.png',full_page=True)
    page.evaluate("Date.now=()=>Date.parse('2026-12-21T15:30:00+09:00');update()")
    assert '기간 종료' in page.inner_text('#status') and '기간 종료' in page.inner_text('article')
    print('FOCUS_GATES_AND_EXPIRY_OK')
    browser.close()
