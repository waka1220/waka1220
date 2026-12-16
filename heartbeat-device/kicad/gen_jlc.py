"""
JLCPCB の部品実装（Economic PCBA・上面だけ）に出す BOM と CPL を、腕時計型の基板（watch/watch.kicad_pcb）から作る

    python gen_jlc.py        # jlc/watch_bom_top.csv, jlc/watch_cpl_top.csv

方針: 上面の小さな SMD 部品だけを JLCPCB に載せてもらい、ほかは手ではんだ付けする。
  手付け: XIAO（U1）、電源スイッチ（SW1）、裏の DRV2605L まわり（U2, C7–C9）、センサーのソケット（J1, 裏）、
          電池・LRA の線（J3, J5 はパッドだけ）、テストパッド（TP1）
LCSC の部品番号はこの環境から確かめられないので空欄にしている。JLCPCB の画面で「検索のヒント」の値・大きさで選ぶ
（Basic 部品を優先すると追加料金がかからない）。
"""
import csv
from pathlib import Path
import pcbnew

HERE = Path(__file__).parent
HAND = {"U1", "SW1", "J1", "J3", "J5", "TP1", "U2", "C7", "C8", "C9"}

HINT = {   # (値, フットプリント) → 検索のヒント
    ("4.7k", "R_0603"): "0603 4.7kΩ ±1%（Basic）",
    ("10k", "R_0603"): "0603 10kΩ ±1%（Basic）",
    ("220k", "R_0603"): "0603 220kΩ ±1%（Basic）",
    ("1M", "R_0603"): "0603 1MΩ ±1%（Basic）",
    ("2.2", "R_0603"): "0603 2.2Ω ±1%（Basic にあれば）",
    ("100n", "C_0603"): "0603 100nF 50V X7R（Basic）",
    ("1u", "C_0603"): "0603 1µF 25V X5R（Basic）",
    ("4.7u", "C_0805"): "0805 4.7µF 25V X5R（Basic）",
    ("10u", "C_0805"): "0805 10µF 25V X5R（Basic）",
    ("47u", "L_Changjiang"): "3×3 mm シールド付きパワーインダクタ 47µH・300 mA 以上（FNR3015S470MT など。Extended）",
    ("Si1308EDL", "SOT-323"): "Vishay Si1308EDL-T1-GE3（SOT-323、Extended）",
    ("MBR0530", "D_SOD-123"): "MBR0530（SOD-123 ショットキー 30V 0.5A）",
    ("EPD_FPC_24P", "Jushuo_AFC07"): "JUSHUO AFC07-S24FCA-00（0.5 mm 24P FPC、Extended）。接点の向き（上接点か下接点か）を要確認",
    ("Stamp_UWB_F", "Hirose_FH12"): "Hirose FH12-12S-0.5SH(55)（0.5 mm 12P FPC）。在庫がなければ同じ寸法の互換品",
}


def hint(val, fp):
    for (v, f), h in HINT.items():
        if v == val and f in fp:
            return h
    return "要確認"


def main():
    b = pcbnew.LoadBoard(str(HERE / "watch" / "watch.kicad_pcb"))
    bb = b.GetBoardEdgesBoundingBox()
    ox, oy = bb.GetLeft(), bb.GetBottom()          # 基板の左下を原点（上が +Y）
    rows = []
    for f in b.GetFootprints():
        ref = f.GetReference()
        if ref.startswith("H") or ref in HAND or f.IsFlipped():
            continue
        fp = f.GetFPID().GetLibItemName().wx_str()
        p = f.GetPosition()
        rows.append(dict(ref=ref, val=f.GetValue(), fp=fp,
                         x=pcbnew.ToMM(p.x - ox), y=pcbnew.ToMM(oy - p.y), rot=f.GetOrientationDegrees() % 360))
    rows.sort(key=lambda r: (r["ref"][0], int("".join(c for c in r["ref"] if c.isdigit()) or 0)))
    out = HERE / "jlc"
    out.mkdir(exist_ok=True)
    groups = {}
    for r in rows:
        groups.setdefault((r["val"], r["fp"]), []).append(r["ref"])
    with open(out / "watch_bom_top.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Qty", "検索のヒント"])
        for (val, fp), refs in groups.items():
            w.writerow([val, ",".join(refs), fp, "", len(refs), hint(val, fp)])
    with open(out / "watch_cpl_top.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in rows:
            w.writerow([r["ref"], f"{r['x']:.2f}mm", f"{r['y']:.2f}mm", "Top", f"{r['rot']:.0f}"])
    print(f"top parts {len(rows)} in {len(groups)} kinds ->", out)
    for (val, fp), refs in groups.items():
        print(f"  {val:12s} {len(refs):2d}  {','.join(refs)}")


if __name__ == "__main__":
    main()
