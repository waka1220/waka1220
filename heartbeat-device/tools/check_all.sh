#!/usr/bin/env bash
# 設計がこわれていないかをまとめて確かめる（2 分くらい）。どれもファイルを読むだけで、設計は変えない。
#   bash tools/check_all.sh
# 1. ケース（cad/watch.py）: 部品どうし・ケースとの干渉 → 「all clear」
# 2. 基板の 3D（cad/watch_pcb3d.py）: KiCad の配置とケースの干渉 → 「all clear」、ずれ 0.6 mm 未満
# 3. 基板の DRC（tools/drc.py）: 分かっている注意だけなら OK
# 注意: 1・2 は cad/out/ の STL・STEP・GLB を書き直す。形を変えていなければ STEP・GLB は日付などが変わるだけなので、
#       コミットしたくなければ `git checkout cad/out` で戻す。
set -u
cd "$(dirname "$0")/.."
PY=${PY:-python3}          # CadQuery が入っている Python（venv なら .venv/bin/python）
KPY=${KPY:-$PY}            # pcbnew が import できる Python（Windows / macOS は KiCad 付属の Python）
fail=0

echo "== 1. ケース（cad/watch.py）"
out=$(cd cad && $PY watch.py 2>&1); echo "$out" | grep -E "NG|all clear|要修正" | tail -5
echo "$out" | grep -q "all clear" || { echo "  → 失敗"; fail=1; }

echo "== 2. 基板とケース（cad/watch_pcb3d.py）"
out=$(cd cad && $PY watch_pcb3d.py 2>&1); echo "$out" | grep -E "NG|all clear|要修正|← watch.py" | tail -8
echo "$out" | grep -q "all clear" || { echo "  → 失敗"; fail=1; }
echo "$out" | grep -q "← watch.py を直す" && { echo "  → 部品の箱が KiCad の配置とずれている"; fail=1; }

echo "== 3. DRC（tools/drc.py）"
$KPY tools/drc.py | tail -12 || fail=1

if [ $fail = 0 ]; then echo "ぜんぶ OK"; else echo "どこかがおかしい（上を見る）"; fi
exit $fail
