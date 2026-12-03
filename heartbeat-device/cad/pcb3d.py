"""
基板の 3D モデル（見た目と干渉確認用）

    python ../kicad/gen_pcb.py   # 先に基板レイアウトを作る（kicad/out/pcb_geometry.json）
    python pcb3d.py              # out/pcb_assembly.glb / pcb_assembly.step

KiCad の基板データ（外形・穴・パッド・部品の外形）から、メイン基板と UWB 子基板を立体にする。
部品の高さは下の HEIGHT で決めている（KiCad に 3D モデルが入っていない環境でも見られるように）。
ケース（pebble.py）と同じ座標なので、上下シェル・電池・LRA・画面との干渉もここで確認する。
"""
import json
from pathlib import Path

import cadquery as cq

import pebble as pb

HERE = Path(__file__).parent
GEO = json.loads((HERE.parent / "kicad" / "out" / "pcb_geometry.json").read_text())
OUT = HERE / "out"

MAIN_Z0 = pb.TRAY_Z                      # メイン基板は中板と同じ位置・厚み
UWB_Z0 = pb.uwb_z0                       # UWB 子基板の下面
CU = 0.05                                # パッドの厚み（見た目用）


def box(x0, x1, y0, y1, z0, z1):
    return pb.box(x0, x1, y0, y1, z0, z1)


def board(g, z0):
    t = g["thickness"]
    s = cq.Workplane("XY").workplane(offset=z0).polyline(g["outline"]).close().extrude(t)
    for c in g["cutouts"]:
        s = s.cut(cq.Workplane("XY").workplane(offset=z0 - 1).polyline(c).close().extrude(t + 2))
    for x, y, d in g["holes"]:
        s = s.cut(cq.Workplane("XY").workplane(offset=z0 - 1).center(x, y).circle(d / 2).extrude(t + 2))
    for p in g["pads"]:
        if p["drill"]:
            s = s.cut(cq.Workplane("XY").workplane(offset=z0 - 1).center(p["x"], p["y"]).circle(p["drill"] / 2).extrude(t + 2))
    return s


def pad_shape(p, z, h):
    w, l = (p["h"], p["w"]) if round(p["angle"]) % 180 == 90 else (p["w"], p["h"])
    wp = cq.Workplane("XY").workplane(offset=z).center(p["x"], p["y"])
    if p["shape"] == "circle" or (p["shape"] == "oval" and abs(w - l) < 1e-3):
        s = wp.circle(min(w, l) / 2).extrude(h)
    elif p["shape"] == "oval":
        s = wp.slot2D(max(w, l), min(w, l), 0 if w >= l else 90).extrude(h)
    else:
        s = wp.rect(w, l).extrude(h)
    if p["drill"]:
        s = s.cut(cq.Workplane("XY").workplane(offset=z - 1).center(p["x"], p["y"]).circle(p["drill"] / 2).extrude(h + 2))
    return s


def pads(g, z0):
    t = g["thickness"]
    out = None
    for p in g["pads"]:
        if not p["plated"] or not (p["front"] or p["back"]):
            continue
        for on, z in ((p["front"], z0 + t), (p["back"], z0 - CU)):
            if on:
                s = pad_shape(p, z, CU)
                out = s if out is None else out.union(s)
    return out


def body(g, ref):
    return next(b for b in g["bodies"] if b["ref"] == ref)


def union(items):
    out = None
    for s in items:
        out = s if out is None else out.union(s)
    return out


def build():
    gm, gu = GEO["main"], GEO["uwb"]
    mt = MAIN_Z0 + gm["thickness"]            # メイン基板の上面
    ut = UWB_Z0 + gu["thickness"]             # UWB 子基板の上面
    g = {}

    g["main_pcb"] = board(gm, MAIN_Z0)
    g["uwb_pcb"] = board(gu, UWB_Z0)
    g["pads"] = pads(gm, MAIN_Z0).union(pads(gu, UWB_Z0))

    # --- XIAO ESP32C3（キャスタレーションで直接はんだ付け）
    xb = body(gm, "U1")
    x0, x1 = pb.XIAO_POS[0], pb.XIAO_POS[0] + pb.XIAO["l"]
    g["xiao"] = (box(x0, x1, -pb.XIAO["w"] / 2, pb.XIAO["w"] / 2, mt + CU, mt + CU + 1.0)
                 .union(box(x0 + 7.8, x1 - 1.2, -6.5, 6.5, mt + 1.0, mt + 3.4)))
    g["xiao_metal"] = (box(x0 - pb.USB_OVERHANG, x0 + 7.5, -4.5, 4.5, mt + 1.0, mt + 4.2)
                       .union(box(x1 - 4.0, x1 - 2.5, 5.0, 6.5, mt + 1.0, mt + 2.2)))       # USB-C, U.FL

    # --- Adafruit DRV2605L（J5 のピンでメイン基板に載せる）
    dz = mt + 0.6
    d0, d1 = pb.DRV_POS[0], pb.DRV_POS[0] + pb.DRV["l"]
    g["drv"] = box(d0, d1, -pb.DRV["w"] / 2, pb.DRV["w"] / 2, dz, dz + 1.6)
    g["chips"] = union([
        box(4.5, 7.5, -1.5, 1.5, dz + 1.6, dz + 2.5),                                   # DRV2605L
        box(-1.0, 5.0, 4.6, 8.9, dz + 1.6, dz + 4.0),                                   # STEMMA QT ×2
        box(-1.0, 5.0, -8.9, -4.6, dz + 1.6, dz + 4.0),
    ])

    # --- 受動部品
    pas_r, pas_c = [], []
    for gg, top in ((gm, mt), (gu, ut)):
        for b in gg["bodies"]:
            if b["ref"][0] in "RC" and b["ref"][1:].isdigit():
                h = 0.9 if "0805" in b["fp"] else 0.5
                (pas_r if b["ref"][0] == "R" else pas_c).append(box(b["x0"], b["x1"], b["y0"], b["y1"], top + CU, top + CU + h))
    g["resistors"] = union(pas_r)
    g["capacitors"] = union(pas_c)

    # --- コネクタ: UWB ソケット（低背）、電池の JST、子基板裏のピンヘッダ
    socks = [box(body(gm, r)["x0"], body(gm, r)["x1"], body(gm, r)["y0"], body(gm, r)["y1"], mt, mt + pb.SOCK_H) for r in ("J7", "J8")]
    hdrs = [box(body(gu, r)["x0"], body(gu, r)["x1"], body(gu, r)["y0"], body(gu, r)["y1"], UWB_Z0 - 1.8, UWB_Z0) for r in ("P1", "P2")]
    j3 = body(gm, "J3")
    g["sockets"] = union(socks)
    g["headers"] = union(hdrs)
    g["jst"] = box(j3["x0"], j3["x1"], j3["y0"], j3["y1"], mt, mt + 6.0)
    pins, dpins = [], []
    for p in gu["pads"]:
        if p["ref"] in ("P1", "P2"):
            pins.append(box(p["x"] - 0.32, p["x"] + 0.32, p["y"] - 0.32, p["y"] + 0.32, mt + 1.0, ut + 1.2))
    for p in gm["pads"]:
        if p["ref"] == "J5":
            # 真下が電池（すき間 0.5 mm）なので、裏に出たピンは 0.3 mm 以下に切りそろえる
            dpins.append(box(p["x"] - 0.32, p["x"] + 0.32, p["y"] - 0.32, p["y"] + 0.32, MAIN_Z0 - 0.3, dz + 2.2))
    g["uwb_pins"] = union(pins)
    g["drv_pins"] = union(dpins)

    # --- 線（センサー・画面・スイッチ・電池パッドへ。色はネットで分ける）
    wires = {"wire_red": [], "wire_black": [], "wire_sig": []}
    for p in gm["pads"]:
        if p["ref"] in ("J1", "J4", "J6", "SW1") and p["net"]:
            k = "wire_red" if p["net"] in ("+3V3", "VBAT_SW", "VBAT_RAW") else "wire_black" if p["net"] == "GND" else "wire_sig"
            wires[k].append(cq.Workplane("XY").workplane(offset=mt).center(p["x"], p["y"]).circle(0.45).extrude(3.5))
    for k, v in wires.items():
        g[k] = union(v)

    # --- DWM3000
    ub = body(gu, "U3")
    ant_x = ub["x1"] - pb.UWB_ANT
    g["dwm_pcb"] = box(ub["x0"], ant_x, ub["y0"], ub["y1"], ut + CU, ut + CU + 0.8)
    g["dwm_can"] = box(ub["x0"] + 0.6, ant_x - 0.6, ub["y0"] + 0.8, ub["y1"] - 0.8, ut + CU + 0.8, ut + CU + pb.UWB_MOD["h"])
    g["uwb_antenna"] = box(ant_x, ub["x1"], ub["y0"], ub["y1"], ut + CU, ut + CU + 0.8)

    # --- M2 スペーサー（メイン基板 ↔ UWB 子基板）とねじ頭
    sp = []
    for x, y, _ in gu["holes"]:
        sp.append(cq.Workplane("XY").workplane(offset=mt).center(x, y).polygon(6, 3.6).circle(1.0).extrude(UWB_Z0 - mt))
        sp.append(cq.Workplane("XY").workplane(offset=ut).center(x, y).circle(1.9).extrude(1.2))
        sp.append(cq.Workplane("XY").workplane(offset=MAIN_Z0 - 1.2).center(x, y).circle(1.9).extrude(1.2))
    g["spacers"] = union(sp)
    return g


COLORS = {
    "main_pcb": (0.08, 0.36, 0.22), "uwb_pcb": (0.08, 0.36, 0.22), "pads": (0.86, 0.70, 0.30),
    "xiao": (0.12, 0.42, 0.27), "xiao_metal": (0.78, 0.79, 0.82), "drv": (0.17, 0.27, 0.62), "chips": (0.08, 0.08, 0.09),
    "resistors": (0.10, 0.10, 0.10), "capacitors": (0.72, 0.58, 0.38), "sockets": (0.10, 0.10, 0.11), "headers": (0.10, 0.10, 0.11), "uwb_pins": (0.86, 0.70, 0.30), "drv_pins": (0.86, 0.70, 0.30),
    "jst": (0.93, 0.91, 0.84),
    "wire_red": (0.85, 0.12, 0.12), "wire_black": (0.12, 0.12, 0.12), "wire_sig": (0.95, 0.75, 0.10),
    "dwm_pcb": (0.15, 0.30, 0.25), "dwm_can": (0.80, 0.81, 0.84), "uwb_antenna": (0.90, 0.35, 0.30),
    "spacers": (0.70, 0.71, 0.74),
    "shell_bottom": (0.86, 0.68, 0.62), "battery": (0.80, 0.80, 0.82), "lra": (0.85, 0.65, 0.15),
}


def check(g):
    print("== 基板 × ケース 干渉チェック (mm^3, 0 なら OK) ==")
    others = {"shell_top": pb.top, "shell_bottom": pb.bottom,
              **{k: v for k, v in pb.parts.items() if k in ("battery", "lra", "display", "sensor", "switch")}}
    ok = True
    for gn, gs in g.items():
        for on, os_ in others.items():
            r = gs.intersect(os_)
            v = r.val().Volume() if r.solids().size() else 0.0
            if v > 0.01:
                ok = False
                print(f"  NG  {gn:12s} x {on:12s}: {v:.2f}")
    print("  all clear" if ok else "  ↑ 要修正")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    g = build()
    check(g)
    asm = cq.Assembly()
    for k, v in g.items():
        asm.add(v, name=k, color=cq.Color(*COLORS[k]))
    for k in ("shell_bottom", "battery", "lra"):           # 位置関係を見るための周辺部品
        asm.add(pb.bottom if k == "shell_bottom" else pb.parts[k], name=k, color=cq.Color(*COLORS[k]))
    asm.save(str(OUT / "pcb_assembly.glb"))
    asm.save(str(OUT / "pcb_assembly.step"))
    print("exported ->", OUT / "pcb_assembly.glb")
