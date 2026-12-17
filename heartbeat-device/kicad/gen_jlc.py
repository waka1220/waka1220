"""
JLCPCB に注文するファイルを、腕時計型の基板（watch/watch.kicad_pcb）から作る

    python gen_jlc.py        # jlc/watch_gerber.zip（ガーバー + ドリル）
                             # jlc/watch_bom_top.csv, jlc/watch_cpl_top.csv（上面だけ・Economic PCBA）

ガーバーは JLCPCB の KiCad 向けの指定どおり（Protel の拡張子、シルクからレジストの穴を抜く、ドリルは Excellon・mm・
PTH と NPTH を別ファイル）。座標の原点は基板の左下（ドリル・部品位置の原点にもそこを設定する）なので、
CPL の座標とガーバーがそのまま合う。配線が終わっていない基板だと zip の名前に _UNROUTED を付けて警告する。

方針: 上面の小さな SMD 部品だけを JLCPCB に載せてもらい、ほかは手ではんだ付けする。
  DRV2605L（U2）と C7–C9 も上面（左下）にあるので JLCPCB に載せてもらう（足のピッチ 0.5 mm の U2 を手で付けずに済む）。
  手付け: XIAO（U1）、電源スイッチ（SW1）、センサーのソケット（J1, 裏）、電池・LRA の線（J3, J5 は裏のパッドだけ）、
          テストパッド（TP1）
LCSC の部品番号はこの環境から確かめられないので空欄にしている。JLCPCB の画面で「検索のヒント」の値・大きさで選ぶ
（Basic 部品を優先すると追加料金がかからない）。
"""
import csv
import subprocess
import tempfile
import zipfile
from pathlib import Path
import pcbnew

HERE = Path(__file__).parent
HAND = {"U1", "SW1", "J1", "J3", "J5", "TP1"}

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
    ("DRV2605L", "VSSOP-10"): "TI DRV2605LDGSR（VSSOP-10、Extended）。1 番ピン（REG）は C7 の側。向きを JLCPCB のプレビューで確かめる",
    ("Si1308EDL", "SOT-323"): "Vishay Si1308EDL-T1-GE3（SOT-323、Extended）",
    ("MBR0530", "D_SOD-123"): "MBR0530（SOD-123 ショットキー 30V 0.5A）",
    ("EPD_FPC_24P", "Jushuo_AFC07"): "JUSHUO AFC07-S24FCA-00（0.5 mm 24P FPC、Extended）。接点の向き（上接点か下接点か）を要確認",
    ("Stamp_UWB_F", "Hirose_FH12"): "Hirose FH12-12S-0.5SH(55)（0.5 mm 12P FPC）。在庫がなければ同じ寸法の互換品",
}


# JLCPCB の部品の 0° の向きは、KiCad のフットプリントと種類によってずれる（JLCPCB のプレビューで確かめたもの）。
# CPL の回転 = KiCad の回転 + この値
JLC_ROT = {
    "VSSOP-10": 90,      # U2: そのままだと足の列が 90° ずれ、+270 では 1 番ピンが逆（左下）だった。+90 で 1 番ピンが右上の C7 の側
    "SOT-323": 180,      # Q1: そのままだと向きが違っていた
}


def jlc_rot(fp, rot):
    for k, d in JLC_ROT.items():
        if k in fp:
            return (rot + d) % 360
    return rot


def hint(val, fp):
    for (v, f), h in HINT.items():
        if v == val and f in fp:
            return h
    return "要確認"


PCB = HERE / "watch" / "watch.kicad_pcb"
LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"


def gerbers(b, out):
    """ガーバーとドリルを書き出して zip にまとめる。配線の残りの数を返す"""
    b.BuildConnectivity()
    unrouted = b.GetConnectivity().GetUnconnectedCount(True)
    name = "watch_gerber" + ("_UNROUTED" if unrouted else "")
    for old in out.glob("watch_gerber*.zip"):
        old.unlink()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        run = lambda *a: subprocess.run(["kicad-cli", "pcb", "export", *a, str(PCB)], check=True, capture_output=True)
        run("gerbers", "-o", f"{tmp}/", "-l", LAYERS, "--subtract-soldermask", "--use-drill-file-origin", "--no-x2")
        run("drill", "-o", f"{tmp}/", "--format", "excellon", "--drill-origin", "plot", "-u", "mm",
            "--excellon-zeros-format", "decimal", "--excellon-oval-format", "alternate", "--excellon-separate-th")
        files = sorted(p for p in tmp.iterdir() if p.is_file())
        with zipfile.ZipFile(out / f"{name}.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for p in files:
                z.write(p, p.name)
    print(f"{name}.zip:", " ".join(p.name for p in files))
    if unrouted:
        print(f"!! 配線が {unrouted} 本残っている。このまま注文しないこと（route_watch.py で配線する）")
    return unrouted


def main():
    b = pcbnew.LoadBoard(str(PCB))
    bb = b.GetBoardEdgesBoundingBox()
    ox, oy = bb.GetLeft(), bb.GetBottom()          # 基板の左下を原点（上が +Y）
    ds = b.GetDesignSettings()
    if ds.GetAuxOrigin() != pcbnew.VECTOR2I(ox, oy):   # ガーバー・ドリルの原点も同じ点にそろえる
        ds.SetAuxOrigin(pcbnew.VECTOR2I(ox, oy))
        pcbnew.SaveBoard(str(PCB), b)
    rows = []
    for f in b.GetFootprints():
        ref = f.GetReference()
        if ref.startswith("H") or ref in HAND:
            continue
        back = f.IsFlipped()
        assert not back, f"{ref} は裏。上面だけの実装では載らない"
        fp = f.GetFPID().GetLibItemName().wx_str()
        p = f.GetPosition()
        rows.append(dict(ref=ref, val=f.GetValue(), fp=fp, layer="Bottom" if back else "Top",
                         x=pcbnew.ToMM(p.x - ox), y=pcbnew.ToMM(oy - p.y), rot=f.GetOrientationDegrees() % 360))
    rows.sort(key=lambda r: (r["ref"][0], int("".join(c for c in r["ref"] if c.isdigit()) or 0)))
    out = HERE / "jlc"
    out.mkdir(exist_ok=True)
    gerbers(b, out)
    write(out, "top", rows)


def write(out, name, rows):
    """BOM と CPL を書く。CPL の座標は上から見た向き（裏の部品も左右反転しない）"""
    groups = {}
    for r in rows:
        groups.setdefault((r["val"], r["fp"]), []).append(r["ref"])
    with open(out / f"watch_bom_{name}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Qty", "検索のヒント"])
        for (val, fp), refs in groups.items():
            w.writerow([val, ",".join(refs), fp, "", len(refs), hint(val, fp)])
    with open(out / f"watch_cpl_{name}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in rows:
            w.writerow([r["ref"], f"{r['x']:.2f}mm", f"{r['y']:.2f}mm", r["layer"], f"{jlc_rot(r['fp'], r['rot']):.0f}"])
    n_back = sum(r["layer"] == "Bottom" for r in rows)
    print(f"[{name}] parts {len(rows)} (bottom {n_back}) in {len(groups)} kinds")
    for (val, fp), refs in groups.items():
        print(f"  {val:12s} {len(refs):2d}  {','.join(refs)}")


if __name__ == "__main__":
    main()
