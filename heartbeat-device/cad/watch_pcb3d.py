"""
腕時計型のメイン基板の 3D モデル（見た目と干渉確認用）

    cd ../kicad && python gen_kicad.py && python gen_pcb.py --watch   # 回路図と基板（kicad/watch/）
    python watch_pcb3d.py                                              # out/watch_pcb_assembly.glb / .step

KiCad の基板データ（kicad/out/watch_pcb_geometry.json）から基板と部品を立体にして、
ケース（watch.py）の上下シェル・画面の押さえ枠・電池・フォーム・センサー・LRA・画面とぶつからないか確かめる。
あわせて、watch.py が仮に置いている部品の箱（XIAO・UWB の FPC コネクタ・J6・スイッチ）と KiCad の位置がずれていないかも見る。
部品の高さは下の数値で決めている（KiCad に 3D モデルが入っていない環境でも見られるように）。
"""
import json
import math
from pathlib import Path

import cadquery as cq

import watch as w

HERE = Path(__file__).parent
GEO = json.loads((HERE.parent / "kicad" / "out" / "watch_pcb_geometry.json").read_text())
OUT = HERE / "out"
CU = 0.05                       # パッドの厚み（見た目用）
WIRE_R = 0.3                    # AWG30 くらいの被覆線
box = w.box


def union(items):
    out = None
    for s in items:
        out = s if out is None else out.union(s)
    return out


def board(g, z0):
    t = g["thickness"]
    s = cq.Workplane("XY").workplane(offset=z0).polyline(g["outline"]).close().extrude(t)
    for x, y, d in g["holes"]:
        s = s.cut(cq.Workplane("XY").workplane(offset=z0 - 1).center(x, y).circle(d / 2).extrude(t + 2))
    for p in g["pads"]:
        if p["drill"]:
            s = s.cut(cq.Workplane("XY").workplane(offset=z0 - 1).center(p["x"], p["y"]).circle(p["drill"] / 2).extrude(t + 2))
    return s


def pad_xy(p):
    return (p["h"], p["w"]) if round(p["angle"]) % 180 == 90 else (p["w"], p["h"])


def pads(g, z0):
    t = g["thickness"]
    out = []
    for p in g["pads"]:
        if not p["plated"] or not (p["front"] or p["back"]):
            continue
        pw, ph = pad_xy(p)
        for on, z in ((p["front"], z0 + t), (p["back"], z0 - CU)):
            if on:
                s = cq.Workplane("XY").workplane(offset=z).center(p["x"], p["y"])
                s = s.circle(min(pw, ph) / 2).extrude(CU) if p["shape"] == "circle" else s.rect(pw, ph).extrude(CU)
                if p["drill"]:
                    s = s.cut(cq.Workplane("XY").workplane(offset=z - 1).center(p["x"], p["y"]).circle(p["drill"] / 2).extrude(3))
                out.append(s)
    return union(out)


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


def rounded(pts, rad):
    """折れ線の角を半径 rad の円弧にした点列（線の曲げ）"""
    V = cq.Vector
    out = [V(*pts[0])]
    for a, c, b in zip(pts, pts[1:], pts[2:]):
        a, c, b = V(*a), V(*c), V(*b)
        u, v = (a - c).normalized(), (b - c).normalized()
        half = u.getAngle(v) / 2
        r = min(rad, (a - c).Length * 0.9 * math.tan(half), (b - c).Length * 0.9 * math.tan(half))
        d = r / math.tan(half)
        p0, p1 = c + u * d, c + v * d
        ctr = c + (u + v).normalized() * (r / math.sin(half))
        e0, e1 = p0 - ctr, p1 - ctr
        ang = e0.getAngle(e1)
        n = (e0.cross(e1)).normalized()
        out.append(p0)
        for i in range(1, 6):
            t = ang * i / 6
            e = e0 * math.cos(t) + n.cross(e0) * math.sin(t)   # e0 を n のまわりに t 回す
            out.append(ctr + e)
        out.append(p1)
    out.append(V(*pts[-1]))
    return [tuple(q.toTuple()) for q in out]


def build():
    g = GEO
    mb, mt = w.MB_Z0, w.MB_Z0 + g["thickness"]
    body = {b["ref"]: b for b in g["bodies"]}
    pad = {(p["ref"], p["num"]): p for p in g["pads"]}
    s = {}
    s["main_pcb"] = board(g, mb)
    s["pads"] = pads(g, mb)

    # XIAO: 基板 21 mm + USB-C の張り出し。高さは watch.py と同じ
    u1 = body["U1"]
    x0 = u1["x0"] + 0.05
    x1 = x0 + w.XIAO["l"]
    s["xiao"] = (box(x0, x1, u1["y0"] + 0.05, u1["y1"] - 0.05, mt + CU, mt + w.XIAO["h"])
                 .union(box(x1 - 7.5, x1 + w.USB_OVERHANG, u1["cy"] - 4.5, u1["cy"] + 4.5, mt + 1.0, mt + 1.0 + 3.2)))
    # XIAO の裏の VBAT にスルーホール（U1.15）から流したはんだ（裏側に 0.15 mm 盛り上がる）。裏の GND パッドには穴なし
    s["bat_solder"] = union(cq.Workplane("XY").workplane(offset=mb - 0.15).center(pad[("U1", n)]["x"], pad[("U1", n)]["y"])
                            .ellipse(1.2, 0.7).extrude(0.15) for n in ("15",) if ("U1", n) in pad)   # 裏のパッド 2.4 x 1.4

    # UWB モジュール（M5Stamp UWB F）: 基板の上に寝かせてアンテナの辺を +X へ。KiCad では外形の線だけなので watch.py の形を使う
    s["dwm"] = w.parts["uwb"]
    s["uwb_antenna"] = w.parts["uwb_antenna"]
    # FPC コネクタ J9（高さ 2.0）と、そこからモジュールの裏のコネクタへ寝かせた FPC ケーブル
    j9 = body["J9"]
    s["uwb_fpc"] = (box(j9["x0"] + 0.05, j9["x1"] - 0.05, j9["y0"] + 0.05, j9["y1"] - 0.05, mt + CU, mt + w.J9["h"])
                    .union(box(j9["x1"] - 0.05, w.UWB_X0 + 0.4, w.fpc_y[0], w.fpc_y[1], mt + 0.6, mt + 0.9)))

    # 電子ペーパーの FPC コネクタ J6（0.5 mm 24P、口は -X）と、パネルから折り返して差し込む FPC（watch.py の形）
    j6 = body["J6"]
    s["epd_conn"] = box(j6["x0"], j6["x1"], j6["y0"], j6["y1"], mt + CU, mt + w.J6["h"])
    s["epd_fpc"] = w.parts["epd_fpc"]

    # 電源スイッチ PCM12（上面、レバーが -Y）。本体 6.7×2.6×1.4、レバー 1.3 幅
    sx, sy = body["SW1"]["cx"], body["SW1"]["cy"]
    s["switch"] = (box(sx - 3.35, sx + 3.35, sy - 1.6, sy + 1.0, mt + CU, mt + 1.4)
                   .union(box(sx - 1.4, sx - 0.1, sy - 1.6 - w.SW_ACT[1], sy - 1.6, mt + 0.2, mt + 1.2)))

    # センサー用の丸ピン IC ソケット（裏、高さ SENS_SOCK_H）と、センサーから上に立てたピン
    j1 = [p for p in g["pads"] if p["ref"] == "J1"]
    jy = j1[0]["y"]
    s["sens_socket"] = box(min(p["x"] for p in j1) - 1.27, max(p["x"] for p in j1) + 1.27, jy - 1.27, jy + 1.27,
                           mb - CU - w.SENS_SOCK_H, mb - CU)
    s["sens_pins"] = union(box(p["x"] - 0.25, p["x"] + 0.25, p["y"] - 0.25, p["y"] + 0.25, w.SENS_ZB, mb - 0.5) for p in j1)

    # 受動部品・DRV2605L（上面と裏）
    # 分解図で表と裏を別々に動かせるように分ける
    top_parts, back_parts = [], []
    for b in g["bodies"]:
        r = b["ref"]
        if (r[0] in "RCLQD" and r[1:].isdigit()) or r == "U2":
            h = {"U": 1.1, "L": 1.5, "Q": 1.0, "D": 1.2}.get(r[0], 0.9 if "0805" in b["fp"] else 0.5)
            z0, z1 = (mb - CU - h, mb - CU) if b["back"] else (mt + CU, mt + CU + h)
            (back_parts if b["back"] else top_parts).append(box(b["x0"], b["x1"], b["y0"], b["y1"], z0, z1))
    s["smd"] = union(top_parts)
    s["smd_back"] = union(back_parts)

    # ねじの頭（上面）。H2 は UWB アンテナのそばなので樹脂ねじ
    s["screws"] = union(cq.Workplane("XY").workplane(offset=mt).center(x, y).circle(1.9).extrude(1.2) for x, y, _ in g["holes"])

    # --- 線
    # 電池の 2 本: 電池の -X の端（保護回路のある端）から出て、電池と壁の間で上へ曲げ、
    # 基板の裏の J3 のパッドの下に寝かせて、下からはんだ付け（基板は切らない）。曲げは半径 0.8 mm 前後
    bat_end = -w.BATT["l"] / 2
    wx = -w.IN_X / 2 + 0.9                             # 壁（x = -18）と電池の端（x = -15）の間を立ち上がる
    z_bat = w.FLOOR + w.BATT["h"] - 1.0                # 保護回路の高さ（電池の上寄り）から出る
    z_lay = mb - CU - WIRE_R                           # 基板の裏・パッドの下に寝かせた高さ
    wires_bat, joints = [], []
    for n in ("1", "2"):
        p = pad[("J3", n)]
        yy = p["y"]
        tip = p["x"] + 0.6                             # 被覆をむいた先がパッドの中ほどまで
        wires_bat.append(tube(rounded([(bat_end, yy, z_bat), (wx, yy, z_bat), (wx, yy, z_lay), (tip, yy, z_lay)], 0.8)))
        # はんだの山（パッドの下で線を包む）
        joints.append(cq.Workplane("XY").workplane(offset=mb - CU - 0.5).center(p["x"] - 0.1, yy)
                      .ellipse(0.95, 0.72).extrude(0.5).edges("<Z").fillet(0.3))
    s["wire_red"], s["wire_black"] = wires_bat
    s["bat_joint"] = union(joints)
    # LRA の 2 本: LRA のふちから真上の J5（裏）へ
    lra_x0 = w.LRA_C[0] - w.LRA_D / 2
    s["wire_lra"] = union(tube([(lra_x0 + 0.4, pad[("J5", n)]["y"], w.LRA_FLOOR + w.LRA_H - 0.6),
                                (pad[("J5", n)]["x"], pad[("J5", n)]["y"], w.LRA_FLOOR + w.LRA_H - 0.6),
                                (pad[("J5", n)]["x"], pad[("J5", n)]["y"], mb - CU)]) for n in ("1", "2"))
    return s


COLORS = {
    "main_pcb": (0.08, 0.36, 0.22), "pads": (0.86, 0.70, 0.30), "bat_solder": (0.75, 0.75, 0.78), "bat_joint": (0.78, 0.78, 0.80),
    "xiao": (0.18, 0.37, 0.72), "dwm": (0.72, 0.74, 0.78), "uwb_antenna": (0.90, 0.35, 0.30), "uwb_fpc": (0.85, 0.55, 0.20),
    "epd_conn": (0.10, 0.10, 0.11), "epd_fpc": (0.85, 0.55, 0.20), "switch": (0.20, 0.20, 0.22), "smd": (0.10, 0.10, 0.12), "smd_back": (0.10, 0.10, 0.12), "screws": (0.70, 0.71, 0.74),
    "wire_red": (0.85, 0.12, 0.12), "wire_black": (0.12, 0.12, 0.12), "wire_lra": (0.25, 0.45, 0.85), "sens_socket": (0.10, 0.10, 0.11), "sens_pins": (0.86, 0.70, 0.30),
    "shell_bottom": (0.60, 0.62, 0.65), "shell_top": (0.77, 0.78, 0.80),
    "battery": (0.80, 0.80, 0.82), "foam": (0.96, 0.88, 0.45), "sensor": (0.45, 0.20, 0.55), "lra": (0.85, 0.65, 0.15),
    "display": (0.90, 0.90, 0.87),
}


def vol(a, b):
    r = a.intersect(b)
    return r.val().Volume() if r.solids().size() else 0.0


def check(s):
    print("== 基板 × ケース・部品 干渉チェック (mm^3, 0 なら OK) ==")
    others = {"shell_top": w.top, "shell_bottom": w.bottom,
              **{k: w.parts[k] for k in ("battery", "foam", "sensor", "lra", "display")}}
    allowed = {("sens_pins", "sensor"), ("wire_lra", "lra")}         # ピンはセンサーの穴を通る・線の根元は LRA に付いている
    ok = True
    s = {k: v for k, v in s.items() if v is not None}     # 裏に部品がないときなど、空のものは除く
    for gn, gs in s.items():
        for on, os_ in others.items():
            if (gn, on) in allowed:
                continue
            v = vol(gs, os_)
            if v > 0.01:
                ok = False
                print(f"  NG  {gn:12s} x {on:12s}: {v:.2f}")
    names = list(s)
    skip = {("main_pcb", "pads"), ("main_pcb", "bat_solder"), ("pads", "bat_solder"), ("pads", "smd"), ("pads", "smd_back"), ("pads", "xiao"),
            ("pads", "dwm"), ("pads", "uwb_antenna"), ("pads", "uwb_fpc"), ("dwm", "uwb_fpc"), ("pads", "epd_conn"), ("pads", "switch"),
            ("pads", "wire_lra"), ("pads", "sens_socket"), ("pads", "sens_pins"), ("sens_socket", "sens_pins"), ("pads", "wire_red"), ("pads", "wire_black"),
            ("bat_joint", "wire_red"), ("bat_joint", "wire_black"), ("bat_joint", "pads"),
            ("main_pcb", "wire_lra"), ("pads", "screws")}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if (a, b) in skip or (b, a) in skip:
                continue
            v = vol(s[a], s[b])
            if v > 0.01:
                ok = False
                print(f"  NG  {a} x {b}: {v:.2f}")
    print("  all clear" if ok else "  ↑ 要修正")
    sb = s["sens_socket"].val().BoundingBox()
    print(f"  センサーの上面 〜 ソケットの下面: {sb.zmin - (w.SENS_ZB + w.SENS_PCB_T):.2f} mm（ピンはソケットに {w.MB_Z0 - 0.5 - sb.zmin:.2f} mm 入る）")
    # watch.py の仮の箱と KiCad の位置のずれ
    print("== watch.py の部品の箱と KiCad のずれ (mm) ==")
    for kk, wk in (("xiao", "xiao"), ("uwb_fpc", "uwb_fpc"), ("epd_conn", "epd_conn"), ("switch", "switch"), ("sens_socket", "sens_socket")):
        a, b = s[kk].val().BoundingBox(), w.parts[wk].val().BoundingBox()
        dev = max(abs(a.xmin - b.xmin), abs(a.xmax - b.xmax), abs(a.ymin - b.ymin), abs(a.ymax - b.ymax))
        print(f"  {kk:12s} {dev:5.2f}" + ("" if dev < 0.6 else "  ← watch.py を直す"))
    return ok


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    s = build()
    check(s)
    asm = cq.Assembly()
    for k, v in s.items():
        if v is not None:
            asm.add(v, name=k, color=cq.Color(*COLORS[k]))
    for k in ("shell_bottom", "battery", "foam", "sensor", "lra"):
        asm.add(w.bottom if k == "shell_bottom" else w.parts[k], name=k, color=cq.Color(*COLORS[k]))
    asm.add(w.parts["display"], name="display", color=cq.Color(*COLORS["display"]))   # 電子ペーパー（上シェルの天井に貼る）
    asm.add(w.top, name="shell_top", color=cq.Color(*COLORS["shell_top"]))      # 上シェル（v1）とバンドも見られるように
    asm.add(w.band, name="band", color=cq.Color(*w.COLORS["band"]))
    asm.save(str(OUT / "watch_pcb_assembly.glb"))
    asm.save(str(OUT / "watch_pcb_assembly.step"))
    print("exported ->", OUT / "watch_pcb_assembly.glb")
