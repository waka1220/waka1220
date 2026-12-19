"""腕時計型の基板（kicad/watch/watch.kicad_pcb）の DRC を KiCad 7 の pcbnew で走らせ、種類ごとの件数を出す。

    cd kicad && python ../tools/drc.py
レポートは kicad/out/watch_drc.rpt。分かっていて残している種類（KNOWN）以外が出たら中身を表示して、終了コード 1 を返す。
"""
import collections
import re
import sys
from pathlib import Path

import pcbnew

KICAD = Path(__file__).resolve().parent.parent / "kicad"
PCB = KICAD / "watch" / "watch.kicad_pcb"
RPT = KICAD / "out" / "watch_drc.rpt"

# 分かっていて置いているもの（kicad/README.md の「DRC で残るのは次だけ」）
KNOWN = {
    "courtyards_overlap": 1,      # H2 のねじ頭と XIAO のコートヤード（実際のパッドとは 0.5 mm 以上あく）
    "lib_footprint_issues": None,  # 自作ライブラリがグローバルの表にない、という注意だけ
    "silk_edge_clearance": None, "silk_over_copper": None, "silk_overlap": None,
    "text_height": None, "text_thickness": None,
}

b = pcbnew.LoadBoard(str(PCB))
RPT.parent.mkdir(exist_ok=True)
pcbnew.WriteDRCReport(b, str(RPT), pcbnew.EDA_UNITS_MILLIMETRES, False)
cnt = collections.Counter()
bad = []
for it in re.split(r"\n(?=\[)", RPT.read_text()):
    m = re.match(r"\[(\w+)\]", it)
    if not m:
        continue
    k = m.group(1)
    cnt[k] += 1
    if k not in KNOWN:
        bad.append(" ".join(l.strip() for l in it.splitlines()[:4]))
for k, n in sorted(cnt.items()):
    lim = KNOWN.get(k, 0)
    flag = "" if (k in KNOWN and (lim is None or n <= lim)) else "  <-- 要確認"
    print(f"{n:4d}  {k}{flag}")
for line in bad:
    print(line)
ok = not bad and all(KNOWN[k] is None or cnt[k] <= KNOWN[k] for k in cnt if k in KNOWN)
print("DRC: OK（分かっているものだけ）" if ok else "DRC: 要確認")
sys.exit(0 if ok else 1)
