"""PWA（ホーム画面に追加・オフライン）の E2E テスト。

公開先と同じ条件にするため、共有の ``base_url`` ではなく専用の配信（``site``）を使う:

- 配信するのは一時ディレクトリに写した絵本だけ。書き換えても実ファイルは変わらない
- サブパス（``/baby-ehon/``）で配信する。GitHub Pages で絶対パスが壊れるのを検知する
- ``shared/baby.js`` は置かない。gitignore 対象なので公開先には存在しない

オフラインは ``context.set_offline`` でなく配信の停止で再現する（Service Worker 自身の
fetch まで確実に失敗させるため）。
"""

from __future__ import annotations

import http.server
import json
import shutil
import socketserver
import struct
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import pytest

from pages import BOOK_SLUGS, advance_by_arrow, book_cards, current_scene, open_book, open_shelf

REPO_ROOT = Path(__file__).resolve().parent.parent
SUBPATH = "baby-ehon"

#: 絵本ではないもの（配信しない）。
_NOT_SITE = shutil.ignore_patterns(".*", "e2e", "docs", "automation", "*.md", "baby.js")

#: 全ページ（本棚＋各ブック）の相対パス。
ALL_PAGES: tuple[str, ...] = ("", *(f"{slug}/" for slug in BOOK_SLUGS))


def wait_until(page: Any, ready: str, arg: Any = None, seconds: float = 15) -> None:
    """Promise を返す条件が真になるまで待つ。page.wait_for_function は Promise そのものを真と見て、待たずに通る。"""
    until = time.monotonic() + seconds
    while not page.evaluate(ready, arg):
        assert time.monotonic() < until, ready
        page.wait_for_timeout(100)


class _Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class Site:
    """公開先を模した配信。停止・応答停止・ファイルの差し替えができる。"""

    def __init__(self, www: Path) -> None:
        self.root = www / SUBPATH
        self._released = threading.Event()
        self._released.set()
        released = self._released

        class _Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                super().__init__(*args, directory=str(www), **kwargs)

            def do_GET(self) -> None:  # noqa: N802  (BaseHTTPRequestHandler 規約)
                released.wait(timeout=30)
                try:
                    super().do_GET()
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def end_headers(self) -> None:
                self.send_header("Cache-Control", "no-store")
                super().end_headers()

            def log_message(self, *args: Any) -> None:
                """アクセスログを抑制する。"""

        self._httpd = _Server(("127.0.0.1", 0), _Handler)
        self._stopped = False
        self.url = f"http://127.0.0.1:{self._httpd.server_address[1]}/{SUBPATH}"
        threading.Thread(target=self._httpd.serve_forever, daemon=True).start()

    def hang(self) -> None:
        """つながるのに返事が来ない回線（電波の弱い場所）を再現する。"""
        self._released.clear()

    def stop(self) -> None:
        """オフラインを再現する。以後の接続は拒否される。"""
        self._released.set()
        if not self._stopped:
            self._stopped = True
            self._httpd.shutdown()
            self._httpd.server_close()


@pytest.fixture
def site(tmp_path: Path) -> Any:
    shutil.copytree(REPO_ROOT, tmp_path / SUBPATH, ignore=_NOT_SITE)
    server = Site(tmp_path)
    try:
        yield server
    finally:
        server.stop()


def _wait_until_offline_ready(page: Any) -> None:
    """Service Worker が有効になり、このページを受け持つまで待つ。"""
    page.wait_for_function(
        "() => navigator.serviceWorker && navigator.serviceWorker.controller"
        " && navigator.serviceWorker.controller.state === 'activated'",
        timeout=10_000,
    )


def _png_header(data: bytes) -> tuple[int, int, bool]:
    """PNG の (幅, 高さ, 透過の有無) を返す。"""
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "PNG ではない"
    width, height, _depth, color_type = struct.unpack(">IIBB", data[16:26])
    return width, height, color_type in (4, 6)


# Contract: どのページから「ホーム画面に追加」しても、本棚から始まる独立したアプリになる
@pytest.mark.parametrize("path", ALL_PAGES)
def test_every_page_links_installable_manifest(page, site, path):
    page.goto(f"{site.url}/{path}")
    href = page.locator('link[rel="manifest"]').get_attribute("href", timeout=2_000)
    manifest_url = urljoin(page.url, href)
    response = page.request.get(manifest_url)
    assert response.ok
    manifest = json.loads(response.text())

    assert manifest["name"] and manifest["short_name"]
    assert manifest["display"] == "standalone"
    assert urljoin(manifest_url, manifest["start_url"]) == f"{site.url}/"
    assert urljoin(manifest_url, manifest["scope"]) == f"{site.url}/"

    sizes = set()
    for icon in manifest["icons"]:
        icon_response = page.request.get(urljoin(manifest_url, icon["src"]))
        assert icon_response.ok
        width, height, _ = _png_header(icon_response.body())
        assert icon["sizes"] == f"{width}x{height}"
        sizes.add(width)
    assert {192, 512} <= sizes


# Contract: iPad のホーム画面用アイコンは 180px・不透過（透過だと iOS が黒く塗る）
@pytest.mark.parametrize("path", ALL_PAGES)
def test_every_page_has_ipad_home_icon(page, site, path):
    page.goto(f"{site.url}/{path}")
    href = page.locator('link[rel="apple-touch-icon"]').get_attribute("href", timeout=2_000)
    response = page.request.get(urljoin(page.url, href))
    assert response.ok
    assert _png_header(response.body()) == (180, 180, False)


# Contract: 本棚を一度開けば、開いたことのないブックも含めて全部オフラインで読める。
# 新しいブックを sw.js の PRECACHE に足し忘れると、ここで落ちる
def test_all_books_open_offline_after_one_shelf_visit(page, site):
    open_shelf(page, site.url)
    _wait_until_offline_ready(page)
    site.stop()

    failed: list[str] = []
    page.on("requestfailed", lambda req: failed.append(req.url))
    for slug in BOOK_SLUGS:
        open_book(page, site.url, slug)
        first = current_scene(page)
        advance_by_arrow(page)
        assert current_scene(page) != first, f"{slug}: オフラインでページが送れない"
        assert "あかちゃん" in page.title()
        styled = page.evaluate("() => [...document.styleSheets].every(s => s.cssRules.length > 0)")
        assert styled, f"{slug}: オフラインでスタイルが当たらない"

    page.locator(".home-btn").click()
    page.wait_for_selector("a.book-card")
    assert book_cards(page).count() == len(BOOK_SLUGS)
    # baby.js は公開先に無いので、取れなくて正しい
    assert [url for url in failed if not url.endswith("/shared/baby.js")] == []


# Contract: 手元で baby.js を置いて配信したときは、オフラインでも設定した名前で呼びかける
def test_configured_name_is_kept_offline(page, site):
    (site.root / "shared" / "baby.js").write_text(
        "window.BABY = { name: 'てすと', honorific: 'さん' };", encoding="utf-8"
    )
    open_shelf(page, site.url)
    _wait_until_offline_ready(page)
    site.stop()
    open_book(page, site.url, "densha")
    assert "てすとさん" in page.title()


# Contract: オンラインなら、更新した内容が次に開いたときにすぐ出る（古い版が残らない）
def test_update_is_visible_on_next_open(page, site):
    open_shelf(page, site.url)
    _wait_until_offline_ready(page)

    config = site.root / "densha" / "config.js"
    config.write_text(
        config.read_text(encoding="utf-8").replace("__NAME__の でんしゃ", "あたらしい でんしゃ"),
        encoding="utf-8",
    )
    index = site.root / "densha" / "index.html"
    index.write_text(
        index.read_text(encoding="utf-8").replace("__NAME__の でんしゃ", "あたらしい でんしゃ"),
        encoding="utf-8",
    )
    open_book(page, site.url, "densha")
    assert page.title() == "あたらしい でんしゃ"
    assert page.evaluate("() => window.BOOK_CONFIG.title") == "あたらしい でんしゃ"

    # 取り直した版がオフライン用にも入れ替わっている
    page.wait_for_timeout(300)
    site.stop()
    open_book(page, site.url, "densha")
    assert page.title() == "あたらしい でんしゃ"


# Contract: 電波が弱くて返事が来なくても、待たせ続けずに手元の版を出す
def test_slow_network_falls_back_to_saved_copy(page, site):
    open_shelf(page, site.url)
    _wait_until_offline_ready(page)
    site.hang()
    page.goto(f"{site.url}/densha/", wait_until="commit", timeout=8_000)
    page.wait_for_selector("section.page.is-active", timeout=8_000)


# Contract: 同じドメインに置いた別アプリのキャッシュは消さない（github.io は共有ドメイン）
def test_other_apps_cache_is_untouched(page, site):
    page.goto(f"{site.url}/icons/icon.svg")
    page.evaluate("() => Promise.all([caches.open('other-app-v1'), caches.open('baby-ehon-v0')])")
    open_shelf(page, site.url)
    _wait_until_offline_ready(page)
    keys = page.evaluate("() => caches.keys()")
    assert "other-app-v1" in keys
    assert "baby-ehon-v0" not in keys


# Contract: まとめて公開した版は、電波が弱くて返事が来なくても待たないよう、配信元を見に行かずに控えを出す。
#           次の版は、全部そろえてから入れ替わる
def test_a_release_opens_without_waiting(page, site):
    worker, manifest = site.root / "sw.js", site.root / "manifest.webmanifest"
    unmarked, mark = worker.read_text(encoding="utf-8"), "const RELEASE = '';"
    assert unmarked.count(mark) == 1
    worker.write_text(unmarked.replace(mark, "const RELEASE = '-first';"), encoding="utf-8")
    open_shelf(page, site.url)
    _wait_until_offline_ready(page)
    read = "fetch('manifest.webmanifest').then((response) => response.text())"
    first = page.evaluate(read)
    (site.root / "shared/baby.js").write_text("", encoding="utf-8")  # 公開先に無い個人設定も、見に行って待たない
    assert page.evaluate("fetch('shared/baby.js').then((response) => response.status)") == 404
    manifest.write_text("new", encoding="utf-8")
    page.reload()
    assert page.evaluate(read) == first
    worker.write_text(unmarked.replace(mark, "const RELEASE = '-second';"), encoding="utf-8")
    page.reload()
    wait_until(page, f"async () => (await {read}) === 'new'")
