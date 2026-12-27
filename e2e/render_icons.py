"""``icons/icon.svg`` からホーム画面用の PNG を書き出す（絵を直したときだけ手で回す）。

iOS は SVG のアイコンを使えないため、書き出した PNG をコミットしておく。

    cd e2e && uv run python render_icons.py
"""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import sync_playwright

ICONS = Path(__file__).resolve().parent.parent / "icons"
OUTPUTS = {"apple-touch-icon.png": 180, "icon-192.png": 192, "icon-512.png": 512}


def main() -> None:
    svg = (ICONS / "icon.svg").read_text(encoding="utf-8")
    html = f"<style>*{{margin:0}} svg{{display:block;width:100vw;height:100vh}}</style>{svg}"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, size in OUTPUTS.items():
            page = browser.new_page(viewport={"width": size, "height": size})
            page.set_content(html)
            page.screenshot(path=ICONS / name)
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
