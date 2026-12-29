"""全アプリ共通のホームへ戻るボタンの E2E テスト。"""

from __future__ import annotations

import shutil

from pages import book_cards
from test_pwa import _NOT_SITE, REPO_ROOT, site  # noqa: F401  (site は fixture)


# Contract: 単独で開いたときは、行き先の無い家のボタンを出さない
def test_no_home_button_alone(page, site):  # noqa: F811
    page.goto(site.url + "/")
    assert book_cards(page).count() > 0
    assert not page.locator(".shelf-home").is_visible()


# Contract: 共通のホームの下（/ehon/）では、本棚のどこまで進んでいても、家のボタンでホームに戻れる
def test_home_button_under_the_shared_home(page, site):  # noqa: F811
    shutil.copytree(REPO_ROOT, site.root.parent / "ehon", ignore=_NOT_SITE)
    root = site.url.removesuffix("baby-ehon")
    page.goto(root + "ehon/")
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    home = page.locator(".shelf-home")
    box = home.bounding_box()
    assert min(box["width"], box["height"]) >= 150
    home.click()
    page.wait_for_url(root)
