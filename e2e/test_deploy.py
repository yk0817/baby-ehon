"""公開スクリプト（``scripts/deploy.sh``）が送るファイルのテスト。

本物の ``cf`` は呼ばない。代わりに、渡されたフォルダの中身を書き出すだけの偽物を使う。
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from pages import BOOK_SLUGS

REPO_ROOT = Path(__file__).resolve().parent.parent

_FAKE_CF = """#!/usr/bin/env bash
printf '%s\\n' "$*" > "$OUT/args"
basename "$PWD" > "$OUT/worker"
(cd "$2" && find . -type f | sed 's|^\\./||') > "$OUT/files"
"""


@pytest.fixture
def deployed(tmp_path: Path) -> Path:
    fake = tmp_path / "bin" / "cf"
    fake.parent.mkdir()
    fake.write_text(_FAKE_CF, encoding="utf-8")
    fake.chmod(0o755)
    env = {**os.environ, "PATH": f"{fake.parent}:{os.environ['PATH']}", "OUT": str(tmp_path)}
    subprocess.run(
        [str(REPO_ROOT / "scripts" / "deploy.sh"), "--dry-run"], env=env, check=True, timeout=30
    )
    return tmp_path


# Contract: 個人名の入る baby.js は、手元にあっても公開しない
def test_personal_settings_are_never_deployed(deployed, seed_baby_js):
    assert seed_baby_js.exists(), "前提: 手元に baby.js がある"
    files = (deployed / "files").read_text(encoding="utf-8").split()
    assert "shared/baby.js" not in files


# Contract: 公開するのは絵本だけ。全ブックが揃い、テストや設計書は出さない
def test_only_the_books_are_deployed(deployed):
    files = (deployed / "files").read_text(encoding="utf-8").split()
    assert {"index.html", "sw.js", "manifest.webmanifest", "shared/pwa.js"} <= set(files)
    assert {f"{slug}/index.html" for slug in BOOK_SLUGS} <= set(files)
    top = {name.split("/")[0] for name in files}
    site_files = {"index.html", "shelf.css", "manifest.webmanifest", "sw.js", "icons", "shared"}
    assert top == site_files | set(BOOK_SLUGS)


# Contract: 引数は cf にそのまま渡る（--dry-run のつもりで本番に出さない）。Worker 名は固定
def test_arguments_reach_cf(deployed):
    assert (deployed / "args").read_text(encoding="utf-8").strip() == "deploy . --dry-run"
    assert (deployed / "worker").read_text(encoding="utf-8").strip() == "baby-ehon"
