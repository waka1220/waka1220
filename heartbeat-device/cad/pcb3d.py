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


WIRE_R = 0.3                             # AWG30 くらいの被覆線


def tube(pts, r=WIRE_R):
    """折れ線に沿った線（円柱 + 角に球）"""
    out = None
    for a, b in zip(pts, pts[1:]):
        va, vb = cq.Vector(*a), cq.Vector(*b)
        d = vb - va
        if d.Length < 1e-6:
            continue
        seg = cq.Workplane("XY").add(cq.Solid.makeCylinder(r, d.Length, va, d.normalized()))
        out = seg if out is None else out.union(seg)
    for c in pts[1:-1]:
        out = out.union(cq.Workplane("XY").add(cq.Solid.makeSphere(r, cq.Vector(*c), angleDegrees1=-90, angleDegrees2=90)))
    return out


J6_H = 8.5                               # OLED 用ピンソケット（2.54 mm 標準）の高さ
OLED_PIN_IN = 3.5                        # OLED のロングピンがソケットに入る深さ
OLED_HDR_T = 2.5                         # ロングピンヘッダの樹脂部の厚み（OLED 基板の裏に付く）


def wire_routes(gm, mt):
    """線の通り道。直交の折れ線で、高さ（z）をずらして交差させる。
    ケース・部品との干渉は check() で確認している"""
    pad = {(p["ref"], p["num"]): p for p in gm["pads"]}
    w = {"wire_red": [], "wire_black": [], "wire_lra": []}
    # 画面は線を使わない: OLED のロングピンが真下の J6（ピンソケット）に刺さる（build() の oled_pins）

    # 電池 → J3。電池（XIAO の上）の -y の端から出て、すぐ横の J3 に上から刺さる
    by = -pb.BATT["l"] / 2
    jt = mt + 6.0                                          # JST の上面（ここにプラグが刺さる）
    for key, j, z in (("wire_red", pad[("J3", "1")], 15.6), ("wire_black", pad[("J3", "2")], 14.9)):
        w[key].append([(j["x"], by, z), (j["x"], j["y"], z), (j["x"], j["y"], jt)])

    # DRV2605L の + / - 端子 → LRA（基板の穴から下へ）
    tx, sx = pb.DRV_POS[0] + pb.DRV["l"] - 1.0, pb.DRV_POS[0] + 28.35     # モーター端子, 基板の穴の中心
    for y in (1.5, -1.5):
        w["wire_lra"].append([(tx, y, MAIN_Z0 + 1.0 + 0.6 + 1.6), (tx, y, 11.0), (sx, y, 11.0), (sx, y, 4.8), (21.4, y, 4.8)])
    return w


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
        box(d0 + 9.1, d0 + 12.1, -1.5, 1.5, dz + 1.6, dz + 2.5),                         # DRV2605L
        box(d0 + 3.6, d0 + 9.6, 4.6, 8.9, dz + 1.6, dz + 4.0),                          # STEMMA QT ×2
        box(d0 + 3.6, d0 + 9.6, -8.9, -4.6, dz + 1.6, dz + 4.0),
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
    g["headers"] = union(hdrs)
    j6 = [p for p in gm["pads"] if p["ref"] == "J6"]
    jx = j6[0]["x"]
    jy0, jy1 = min(p["y"] for p in j6) - 1.27, max(p["y"] for p in j6) + 1.27
    socks.append(box(jx - 1.27, jx + 1.27, jy0, jy1, mt, mt + J6_H))                    # J6: OLED 用ピンソケット
    g["sockets"] = union(socks)
    g["jst"] = box(j3["x0"], j3["x1"], j3["y0"], j3["y1"], mt, mt + 6.0)
    # OLED のロングピンヘッダ: 樹脂部は OLED 基板の裏、ピンは真下の J6 に OLED_PIN_IN だけ刺さる
    g["oled_header"] = box(jx - 1.27, jx + 1.27, jy0, jy1, pb.DISP_PCB_BOT - OLED_HDR_T, pb.DISP_PCB_BOT)
    g["oled_pins"] = union(box(p["x"] - 0.32, p["x"] + 0.32, p["y"] - 0.32, p["y"] + 0.32,
                               mt + J6_H - OLED_PIN_IN, pb.DISP_PCB_BOT - OLED_HDR_T) for p in j6)
    # 心拍センサー: 基板の真下に 2.54 mm ピンヘッダで吊る（樹脂スペーサー 2.5 mm）。線はない。
    # ピンはセンサーの部品面（下）で面一に切る
    s_top = pb.SENS_FLOOR + pb.SENSOR["h"]
    hp = [p for p in gm["pads"] if p["ref"] == "J1"]
    g["sens_header"] = box(min(p["x"] for p in hp) - 1.27, max(p["x"] for p in hp) + 1.27,
                           min(p["y"] for p in hp) - 1.27, max(p["y"] for p in hp) + 1.27, s_top, MAIN_Z0)
    g["sens_pins"] = union(box(p["x"] - 0.32, p["x"] + 0.32, p["y"] - 0.32, p["y"] + 0.32, pb.SENS_FLOOR + 0.1, mt + 1.0) for p in hp)
    pins, dpins = [], []
    for p in gu["pads"]:
        if p["ref"] in ("P1", "P2"):
            pins.append(box(p["x"] - 0.32, p["x"] + 0.32, p["y"] - 0.32, p["y"] + 0.32, mt + 1.0, ut + 1.2))
    for p in gm["pads"]:
        if p["ref"] == "J5":
            # 裏に出たピンは 0.3 mm 以下に切りそろえる（下シェルの床・センサー枠に当てない）
            dpins.append(box(p["x"] - 0.32, p["x"] + 0.32, p["y"] - 0.32, p["y"] + 0.32, MAIN_Z0 - 0.3, dz + 2.2))
    g["uwb_pins"] = union(pins)
    g["drv_pins"] = union(dpins)

    # --- 線（行き先まで。色はネットで分ける: 赤 = 電源、黒 = GND、黄 = 信号、青 = LRA）
    for k, v in wire_routes(gm, mt).items():
        g[k] = union(tube(pts) for pts in v)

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
    # メイン基板を下シェルのボスに留める M2 ねじの頭（4 本）
    for x, y in pb.post_pts:
        sp.append(cq.Workplane("XY").workplane(offset=mt).center(x, y).circle(1.9).extrude(1.2))
    g["spacers"] = union(sp)
    return g


COLORS = {
    "main_pcb": (0.08, 0.36, 0.22), "uwb_pcb": (0.08, 0.36, 0.22), "pads": (0.86, 0.70, 0.30),
    "xiao": (0.12, 0.42, 0.27), "xiao_metal": (0.78, 0.79, 0.82), "drv": (0.17, 0.27, 0.62), "chips": (0.08, 0.08, 0.09),
    "resistors": (0.10, 0.10, 0.10), "capacitors": (0.72, 0.58, 0.38), "sockets": (0.10, 0.10, 0.11), "headers": (0.10, 0.10, 0.11), "uwb_pins": (0.86, 0.70, 0.30), "drv_pins": (0.86, 0.70, 0.30),
    "jst": (0.93, 0.91, 0.84), "foam": (0.96, 0.88, 0.45), "oled_header": (0.10, 0.10, 0.11), "oled_pins": (0.86, 0.70, 0.30), "sens_header": (0.10, 0.10, 0.11), "sens_pins": (0.86, 0.70, 0.30),
    "wire_red": (0.85, 0.12, 0.12), "wire_black": (0.12, 0.12, 0.12), "wire_sig": (0.95, 0.75, 0.10), "wire_lra": (0.25, 0.45, 0.85),
    "dwm_pcb": (0.15, 0.30, 0.25), "dwm_can": (0.80, 0.81, 0.84), "uwb_antenna": (0.90, 0.35, 0.30),
    "spacers": (0.70, 0.71, 0.74),
    "shell_top": (0.86, 0.68, 0.62), "shell_bottom": (0.86, 0.68, 0.62), "battery": (0.80, 0.80, 0.82), "lra": (0.85, 0.65, 0.15),
    "sensor": (0.45, 0.20, 0.55), "display": (0.10, 0.12, 0.16), "switch": (0.20, 0.20, 0.22), "disp_holder": (0.70, 0.71, 0.76),
}


def check(g):
    print("== 基板 × ケース 干渉チェック (mm^3, 0 なら OK) ==")
    others = {"shell_top": pb.top, "shell_bottom": pb.bottom, "disp_holder": pb.disp_holder,
              **{k: v for k, v in pb.parts.items() if k in ("battery", "foam", "lra", "display", "sensor", "switch")}}
    ok = True
    for gn, gs in g.items():
        for on, os_ in others.items():
            if (gn, on) == ("sens_pins", "sensor"):        # ピンはセンサーの穴を通っている（意図どおり）
                continue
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
    # 線の行き先と位置関係を見るための周辺部品。センサー・画面・スイッチは上シェルに付いている
    for k in ("shell_top", "shell_bottom", "battery", "foam", "lra", "sensor", "display", "disp_holder", "switch"):
        shape = {"shell_top": pb.top, "shell_bottom": pb.bottom, "disp_holder": pb.disp_holder}.get(k) or pb.parts[k]
        asm.add(shape, name=k, color=cq.Color(*COLORS[k]))
    asm.save(str(OUT / "pcb_assembly.glb"))
    asm.save(str(OUT / "pcb_assembly.step"))
    print("exported ->", OUT / "pcb_assembly.glb")
