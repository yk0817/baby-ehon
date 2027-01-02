"""本棚の画面ロックの契約。鍵は全アプリで同じファイルを使う（正は yk0817/asobo）。"""

from __future__ import annotations

from playwright.sync_api import expect

HOLD_MS = 1500
# 外に出るもの。家のボタンは、共通のホームの下に置いたときだけ出るので、ここでは出してから確かめる
_WAYS_OUT = """() => {
  const ways = [...document.querySelectorAll('a[href="../"], a.app, #about-open, #save-start, #keep-start')];
  ways.forEach((way) => { way.hidden = false; });
  return ways.map((way) => [way.id || way.className, way.matches('[inert]')]);
}"""
_REACHABLE = """() => {
  const found = new Set();
  for (let x = 2; x < innerWidth; x += 12) for (let y = 2; y < innerHeight; y += 12) {
    const way = document.elementFromPoint(x, y)?.closest('[data-lock]');
    if (way) found.add(way.id || way.className);
  }
  return [...found];
}"""


def _hold(page, ms: int) -> None:
    page.locator(".lock-key").hover()
    page.mouse.down()
    page.wait_for_timeout(ms)
    page.mouse.up()


# Contract: 鍵を押すと、家のボタンや「おうちの人へ」など、外に出るものだけが押せなくなる。遊びの操作はアプリに伝わる
def test_locked_screen_only_closes_the_ways_out(page, base_url):
    page.goto(f"{base_url}/index.html")
    before = page.evaluate(_WAYS_OUT)
    assert before and not any(closed for _, closed in before)
    assert page.evaluate(_REACHABLE)
    page.locator(".lock-key").click()
    assert all(closed for _, closed in page.evaluate(_WAYS_OUT))
    assert page.evaluate(_REACHABLE) == []
    page.evaluate("() => { window.heard = 0; document.body.addEventListener('pointerdown', (e) => { window.heard += 1; e.stopPropagation(); }, true); }")
    size = page.viewport_size
    page.mouse.move(size["width"] / 2, size["height"] / 2)
    page.mouse.down()
    assert page.evaluate("window.heard") == 1


# Contract: 短く押しただけでは外れない。長く押すと外れ、指を離しても、また閉まることはない
def test_only_a_long_press_unlocks(page, base_url):
    page.goto(f"{base_url}/index.html")
    key = page.locator(".lock-key")
    shut, opened = "画面ロックを外す（長押し）", "画面ロック"
    expect(key).to_have_attribute("aria-label", opened)
    key.click()
    expect(key).to_have_attribute("aria-label", shut)
    _hold(page, HOLD_MS // 3)
    page.wait_for_timeout(HOLD_MS)
    expect(key).to_have_attribute("aria-label", shut)
    _hold(page, HOLD_MS + 300)
    expect(key).to_have_attribute("aria-label", opened)
    assert not any(closed for _, closed in page.evaluate(_WAYS_OUT))


# Contract: 開き直しても、閉めた鍵は閉まったまま（絵本を1冊読んで本棚に戻ったときなど）
def test_the_lock_is_remembered(page, base_url):
    page.goto(f"{base_url}/index.html")
    page.locator(".lock-key").click()
    page.reload()
    expect(page.locator(".lock-key")).to_have_attribute("aria-label", "画面ロックを外す（長押し）")
    assert all(closed for _, closed in page.evaluate(_WAYS_OUT))
