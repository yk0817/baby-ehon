"""本棚の画面ロックの契約。鍵は全アプリで同じファイルを使う（正は yk0817/asobo）。"""

from __future__ import annotations

from playwright.sync_api import expect

HOLD_MS = 1500
SIZES = [(1180, 820), (820, 1180), (1133, 744), (744, 1133)]  # iPad Air 11インチと iPad mini

_WHAT_IS_TOUCHED = """() => {
  const found = new Set();
  for (let x = 2; x < innerWidth; x += 24) for (let y = 2; y < innerHeight; y += 24) found.add(document.elementFromPoint(x, y)?.className);
  return [...found].sort();
}"""
_WATCH = """() => {
  window.heard = [];
  for (const type of ['pointerdown', 'touchstart', 'touchend', 'click']) addEventListener(type, () => window.heard.push(type));
}"""


def _hold(page, ms: int) -> None:
    page.locator(".lock-key").hover()
    page.mouse.down()
    page.wait_for_timeout(ms)
    page.mouse.up()


# Contract: 鍵を押すと、画面のどこを触っても鍵の覆いに当たり、アプリには何も伝わらない
def test_locked_screen_ignores_every_touch(page, base_url):
    for width, height in SIZES:
        page.set_viewport_size({"width": width, "height": height})
        page.goto(f"{base_url}/index.html")
        page.locator(".lock-key").click()
        assert set(page.evaluate(_WHAT_IS_TOUCHED)) <= {"lock-cover", "lock-key"}
        page.evaluate(_WATCH)
        page.mouse.click(width / 2, height / 2)
        page.locator(".lock-cover").dispatch_event("touchstart")
        page.locator(".lock-cover").dispatch_event("touchend")
        assert page.evaluate("window.heard") == []


# Contract: 短く押しただけでは外れない。長く押すと外れ、指を離しても、また閉まることはない
def test_only_a_long_press_unlocks(page, base_url):
    page.goto(f"{base_url}/index.html")
    key, cover = page.locator(".lock-key"), page.locator(".lock-cover")
    expect(cover).to_be_hidden()
    key.click()
    expect(cover).to_be_visible()
    _hold(page, HOLD_MS // 3)
    page.wait_for_timeout(HOLD_MS)
    expect(cover).to_be_visible()
    _hold(page, HOLD_MS + 300)
    expect(cover).to_be_hidden()
