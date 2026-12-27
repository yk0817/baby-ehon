#!/usr/bin/env bash
# 本棚を Cloudflare（静的ファイルだけの Worker「baby-ehon」）に公開する。
#
#   scripts/deploy.sh --dry-run   # 送らずに確認だけ
#   scripts/deploy.sh             # 本番に公開
#
# 送るのはコミット済みの絵本だけ。作業中の変更や gitignore 対象の shared/baby.js（個人名）は、
# 手元にあっても混ざらない。
set -euo pipefail

cd "$(dirname "$0")/.."

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
# Worker の名前はこのフォルダ名から決まる
site="$tmp/baby-ehon"
mkdir "$site"

# index.html を持つフォルダをブックとみなす（ブックを足してもここは直さなくてよい）
paths=(index.html shelf.css manifest.webmanifest sw.js icons shared)
while IFS= read -r page; do
  paths+=("$(dirname "$page")")
done < <(git ls-files --with-tree=HEAD -- ':(glob)*/index.html')

git archive HEAD -- "${paths[@]}" | tar -x -C "$site"

# リポジトリの外で実行し、cf の自動設定がこのリポジトリを書き換えないようにする
cd "$site"
cf deploy . "$@"
