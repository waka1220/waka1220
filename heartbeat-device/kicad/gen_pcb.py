"""
基板レイアウト生成（KiCad 7 / pcbnew）

    python gen_kicad.py   # 先に回路図を作る
    python gen_pcb.py     # pebble.kicad_pcb, uwb/uwb.kicad_pcb, out/pcb_geometry.json

部品の配置・基板外形・穴だけを決める（配線は未。KiCad で開くとラッツネストが出る）。
座標はケースの CAD（cad/pebble.py）と同じ x, y [mm] で書き、KiCad 座標 (100 + x, 100 - y) に変換する。
x = 長手方向（USB-C 側が -x）、y = 幅方向。
"""
import json
import math
import re
import subprocess
from pathlib import Path

import pcbnew

HERE = Path(__file__).parent
FP = Path("/usr/share/kicad/footprints")
OX, OY = 100.0, 100.0
BOARD_T = 1.0                     # 板厚 1.0 mm（中板と同じ厚み）

# ケースと共通の寸法（cad/pebble.py と合わせる）
TRAY_A, TRAY_B, TRAY_XMIN = 32.6, 24.8, -31.6      # メイン基板 = 中板と同じ楕円 + 平らな端
SOCK_X0, SOCK_Y = 5.0, 11.5                         # J7/J8 と P1/P2 の 1 ピン目
UWB_POSTS = [(17.5, 11.5), (17.5, -11.5)]           # UWB 子基板の M2 スペーサー
MAIN_POSTS = [(-10, 13.5), (-10, -13.5), (8, 16.5), (8, -16.5)]   # 下シェルのボスに M2 で留める
UWB_RECT = (3.0, 20.5, 14.0)                        # UWB 子基板 (x0, x1, 半幅)


def P(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY - y))


def cad(v):
    return round(pcbnew.ToMM(v.x) - OX, 4), round(OY - pcbnew.ToMM(v.y), 4)


# ------------------------------------------------------------------
def netmap(sch):
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    net = out / (sch.stem + ".net")
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "-o", str(net), str(sch)], check=True, capture_output=True)
    t = net.read_text()
    m = {}
    parts = re.split(r'\(net \(code "\d+"\) \(name "([^"]+)"\)', t[t.index("(nets"):])
    for name, body in zip(parts[1::2], parts[2::2]):
        for ref, pin in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"', body):
            m[(ref, pin)] = name.lstrip("/")
    return m


class Board:
    def __init__(self, path, nets):
        self.path = path
        self.b = pcbnew.NewBoard(str(path))
        self.b.GetDesignSettings().SetBoardThickness(pcbnew.FromMM(BOARD_T))
        self.nets = nets
        self.netitems = {}
        self.outline = []
        self.cutouts = []
        self.holes = []

    def net(self, name):
        if name not in self.netitems:
            ni = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(ni)
            self.netitems[name] = ni
        return self.netitems[name]

    def seg(self, a, b, layer=pcbnew.Edge_Cuts, w=0.1):
        s = pcbnew.PCB_SHAPE(self.b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(*a))
        s.SetEnd(P(*b))
        s.SetLayer(layer)
        s.SetWidth(pcbnew.FromMM(w))
        self.b.Add(s)

    def poly(self, pts, cut=False):
        for a, b in zip(pts, pts[1:] + pts[:1]):
            self.seg(a, b)
        (self.cutouts if cut else self.outline).append(pts) if cut else self.outline.extend(pts)

    def slot(self, x0, x1, y0, y1):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], cut=True)

    def fp(self, lib, name, ref, value, x, y, angle=0, libdir=None, back=False):
        f = pcbnew.FootprintLoad(str(libdir or FP / f"{lib}.pretty"), name)
        assert f is not None, (lib, name)
        f.SetFPID(pcbnew.LIB_ID(lib, name))
        f.SetReference(ref)
        f.SetValue(value)
        f.SetPosition(P(x, y))
        f.SetOrientationDegrees(angle)
        f.Value().SetVisible(False)
        if lib in ("Resistor_SMD", "Capacitor_SMD"):
            f.Reference().SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.6), pcbnew.FromMM(0.6)))
            f.Reference().SetTextThickness(pcbnew.FromMM(0.1))
        for p in f.Pads():
            n = self.nets.get((ref, p.GetNumber()))
            if n and not n.startswith("unconnected"):
                p.SetNet(self.net(n))
        self.b.Add(f)
        if back:                                   # 基板の裏に付ける（ボードに載せてから裏返す）
            f.Flip(f.GetPosition(), False)
        return f

    def hole(self, ref, x, y):
        f = self.fp("MountingHole", "MountingHole_2.2mm_M2", ref, "M2", x, y)
        f.Reference().SetVisible(False)
        self.holes.append((x, y, 2.2))

    def rect(self, x0, x1, y0, y1, layer=pcbnew.F_Fab, w=0.1):
        c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        for a, b in zip(c, c[1:] + c[:1]):
            self.seg(a, b, layer, w)

    def text(self, s, x, y, size=1.0, angle=0, layer=pcbnew.F_SilkS):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s)
        t.SetPosition(P(x, y))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size)))
        t.SetTextThickness(pcbnew.FromMM(size * 0.15))
        t.SetTextAngleDegrees(angle)
        self.b.Add(t)

    def save(self):
        pcbnew.SaveBoard(str(self.path), self.b)

    def geometry(self):
        pads, bodies = [], []
        for f in self.b.GetFootprints():
            ref = f.GetReference()
            for p in f.Pads():
                x, y = cad(p.GetPosition())
                attr = p.GetAttribute()
                pads.append(dict(
                    ref=ref, num=p.GetNumber(), net=p.GetNetname(), x=x, y=y,
                    w=pcbnew.ToMM(p.GetSize().x), h=pcbnew.ToMM(p.GetSize().y), angle=p.GetOrientationDegrees(),
                    shape={pcbnew.PAD_SHAPE_CIRCLE: "circle", pcbnew.PAD_SHAPE_OVAL: "oval"}.get(p.GetShape(), "rect"),
                    drill=pcbnew.ToMM(p.GetDrillSize().x) if attr in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) else 0,
                    plated=attr != pcbnew.PAD_ATTRIB_NPTH,
                    front=p.IsOnLayer(pcbnew.F_Cu), back=p.IsOnLayer(pcbnew.B_Cu)))
            xs, ys = [], []
            for it in f.GraphicalItems():
                if it.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab) and it.GetClass() != "PCB_TEXT" and it.GetClass() != "FP_TEXT":
                    bb = it.GetBoundingBox()
                    for v in (pcbnew.VECTOR2I(bb.GetLeft(), bb.GetTop()), pcbnew.VECTOR2I(bb.GetRight(), bb.GetBottom())):
                        cx, cy = cad(v)
                        xs.append(cx)
                        ys.append(cy)
            if xs:
                cx, cy = cad(f.GetPosition())
                bodies.append(dict(ref=ref, value=f.GetValue(), fp=str(f.GetFPID().GetLibItemName()), cx=cx, cy=cy,
                                   x0=min(xs), x1=max(xs), y0=min(ys), y1=max(ys), angle=f.GetOrientationDegrees(),
                                   back=f.IsFlipped()))
        return dict(outline=self.outline, cutouts=self.cutouts, holes=self.holes, pads=pads, bodies=bodies, thickness=BOARD_T)


# ------------------------------------------------------------------
SW_POS = (-30.0, 0.0, -90)     # 電源スイッチ（裏）: 中心 x, y, 角度。レバーを平らな端（-x）へ
J6_POS = (-4.4, -3.81, 180)     # OLED 用ピンソケット: OLED のピン列（x=-4.4, y=-3.81..3.81）の真下。1 ピン目が -y
U2_POS = (19.0, 0.0)            # DRV2605L（上面）。LRA の真上あたり、UWB 子基板の下
LRA_PADS = (24.7, 0.0)          # J5: LRA の線をはんだ付けするパッド（裏）。LRA（中心 x=16.5, φ10）と床の位置決めリングのすぐ外


def main_board():
    nets = netmap(HERE / "pebble.kicad_sch")
    bd = Board(HERE / "pebble.kicad_pcb", nets)

    # 外形: 中板と同じ楕円、USB-C 側を平らにカット
    t0 = math.acos(TRAY_XMIN / TRAY_A)
    n = 96
    pts = [(TRAY_A * math.cos(-t0 + 2 * t0 * i / n), TRAY_B * math.sin(-t0 + 2 * t0 * i / n)) for i in range(n + 1)]
    pts = [(round(x, 3), round(y, 3)) for x, y in pts]
    bd.poly(pts[::-1])

    for i, (x, y) in enumerate(MAIN_POSTS):
        bd.hole(f"H{i + 1}", x, y)
    for i, (x, y) in enumerate(UWB_POSTS):
        bd.hole(f"H{i + 5}", x, y)

    mylib = HERE / "pebble.pretty"
    bd.fp("pebble", "XIAO_ESP32C3_SMD", "U1", "XIAO_ESP32C3", -21.3, 0, libdir=mylib)
    for i, ref in enumerate(["R1", "R2", "R3"]):
        bd.fp("Resistor_SMD", "R_0603_1608Metric", ref, "4.7k", -26 + 2 * i, 12, 90)
    bd.fp("Resistor_SMD", "R_0603_1608Metric", "R4", "220k", -26, -12, 90)
    bd.fp("Resistor_SMD", "R_0603_1608Metric", "R5", "220k", -24, -12, 90)
    bd.fp("Capacitor_SMD", "C_0603_1608Metric", "C4", "100n", -22, -12, 90)
    bd.fp("Button_Switch_SMD", "SW_SPDT_PCM12", "SW1", "C&K_PCM12", SW_POS[0], SW_POS[1], SW_POS[2], back=True)   # 裏・平らな端
    bd.fp("Connector_PinHeader_2.54mm", "PinHeader_1x07_P2.54mm_Vertical", "J1", "MAX30102_wires", -7.8, 7.62, 0)    # 真下（底面）のセンサーのピン列の上
    bd.fp("Connector_PinSocket_2.54mm", "PinSocket_1x04_P2.54mm_Vertical", "J6", "OLED_socket", *J6_POS)
    bd.fp("Connector_JST", "JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", "J3", "LiPo", -14, -17.8, 0)        # 電池は XIAO の上。-y の端から線が出る
    bd.fp("Package_SO", "VSSOP-10_3x3mm_P0.5mm", "U2", "DRV2605L", *U2_POS)
    bd.fp("Capacitor_SMD", "C_0603_1608Metric", "C7", "1u", U2_POS[0], U2_POS[1] + 3.4, 0)      # REG
    bd.fp("Capacitor_SMD", "C_0603_1608Metric", "C8", "1u", U2_POS[0], U2_POS[1] - 3.4, 0)      # VDD
    bd.fp("Capacitor_SMD", "C_0805_2012Metric", "C9", "10u", U2_POS[0] - 4.4, U2_POS[1], 90)   # VDD
    bd.fp("pebble", "LRA_Pads_SMD", "J5", "LRA", *LRA_PADS, libdir=mylib, back=True)          # 裏・LRA のすぐ横
    bd.fp("Connector_PinSocket_2.54mm", "PinSocket_1x04_P2.54mm_Vertical", "J7", "UWB_socket", SOCK_X0, SOCK_Y, 90)
    bd.fp("Connector_PinSocket_2.54mm", "PinSocket_1x04_P2.54mm_Vertical", "J8", "UWB_socket", SOCK_X0, -SOCK_Y, 90)

    bd.text("Heartbeat Pebble v0", 4, 20.5, 1.2)
    bd.text("BAT", -18.4, -17.8, 0.8)
    bd.text("UWB", 9, 14.3, 0.8)
    bd.text("SENSOR", -7.8, 9.9, 0.8)
    bd.text("OLED", J6_POS[0], -6.4, 0.8)
    bd.text("HAPTIC", U2_POS[0], U2_POS[1] + 5.6, 0.7)
    bd.rect(*UWB_RECT[:2], -UWB_RECT[2], UWB_RECT[2], layer=pcbnew.Dwgs_User)   # 2 段目の UWB 子基板
    bd.save()
    return bd


def uwb_board():
    nets = netmap(HERE / "uwb" / "uwb.kicad_sch")
    bd = Board(HERE / "uwb" / "uwb.kicad_pcb", nets)
    x0, x1, hw = UWB_RECT
    r = 1.5
    pts = []
    for cx, cy, a0 in [(x1 - r, hw - r, 0), (x0 + r, hw - r, 90), (x0 + r, -hw + r, 180), (x1 - r, -hw + r, 270)]:
        for k in range(7):
            a = math.radians(a0 + 15 * k)
            pts.append((round(cx + r * math.cos(a), 3), round(cy + r * math.sin(a), 3)))
    bd.poly(pts)
    for i, (x, y) in enumerate(UWB_POSTS):
        bd.hole(f"H{i + 1}", x, y)
    # DWM3000: アンテナ（フットプリントの -Y 側）を +x（先端）へ。アンテナ部は基板の外に張り出す
    bd.fp("RF_Module", "DWM1000", "U3", "DWM3000", 19.0, 0, -90)
    bd.fp("Connector_PinHeader_2.54mm", "PinHeader_1x04_P2.54mm_Vertical", "P1", "to_main_J7", SOCK_X0, SOCK_Y, 90)
    bd.fp("Connector_PinHeader_2.54mm", "PinHeader_1x04_P2.54mm_Vertical", "P2", "to_main_J8", SOCK_X0, -SOCK_Y, 90)
    bd.fp("Capacitor_SMD", "C_0805_2012Metric", "C5", "10u", 13.6, 9.3, 0)
    bd.fp("Capacitor_SMD", "C_0603_1608Metric", "C6", "100n", 10.8, 9.3, 0)
    bd.fp("Resistor_SMD", "R_0603_1608Metric", "R6", "10k", 10.8, -9.3, 0)
    bd.text("UWB ch9", 4.6, 0, 1.0, 90)
    bd.save()
    return bd


# ------------------------------------------------------------------
# 腕時計型（cad/watch.py と同じ座標: X = バンドの方向、USB-C は +X の端面、Y = 腕に沿う方向）
W_HX, W_HY, W_R = 17.7, 20.7, 2.2            # 基板の外形: ケースの内側 36×42（角 R2.5）より 0.3 小さく
W_POSTS = [(-4.4, 1.8), (13.0, 1.2)]          # 下シェルの支柱に M2×5 で留める。+X 側（UWB アンテナのそば）は樹脂ねじ
W_XIAO = (7.4, -10.1)                         # XIAO の中心（USB-C を +X へ）
W_UWB = (6.07, 17.6, 6.99, 19.01)             # M5Stamp UWB F の外形 (x0, x1, y0, y1)。基板の上に両面テープで寝かせ、アンテナの辺を +X へ
W_UWB_ANT = 3.7                               # モジュールのアンテナ部（+X の辺から 3.7 mm）。この下は基板なし
W_J9 = (-7.5, 12.3)                           # UWB 用 FPC コネクタ（0.5 mm 12P）。口を +X（モジュール側）へ向ける
W_SW = (-11.0, -18.55)                         # 電源スイッチ（上面）。レバーを +Y の側面へ
W_J6 = (-17.0, 0.0)                           # 電子ペーパーの FPC コネクタ（0.5 mm 24P）の口の x と中心の y。口を -X の壁へ向ける
W_J1 = (-13.32, 19.1)                         # センサー用の丸ピン IC ソケット（裏）の 1 ピン目。+X へ 7 本並ぶ
W_BAT = (-13.8, -12.1)                        # 電池の線のパッド
W_WIRE_NOTCH = (-15.5, -14.1, -10.1)          # 電池の線を通す切り欠き（x, y0, y1）。-X の辺
W_U2 = (1.2, 8.5)                             # DRV2605L（裏）。LRA のすぐ横、センサーの上
W_LRA = (10.9, 12.2, 5.0)                     # LRA（VG1040003D、φ10×4）を裏に両面テープで貼る場所 (x, y, 半径)。cad/watch.py の LRA_C と同じ
W_LRA_PADS = (4.5, 13.4)                      # J5（裏）。基板の裏に貼る LRA（中心 10.9, 12.2、φ10）のすぐ外。LRA の面がパッドに触れないように


def arc(cx, cy, r, a0, a1, n=6):
    return [(round(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), 3),
             round(cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)), 3)) for k in range(n + 1)]


def watch_board():
    d = HERE / "watch"
    nets = netmap(d / "watch.kicad_sch")
    bd = Board(d / "watch.kicad_pcb", nets)
    bd.b.GetDesignSettings().m_CopperEdgeClearance = pcbnew.FromMM(0.3)     # 基板メーカーの標準（JLCPCB など）に合わせる
    mylib = HERE / "pebble.pretty"

    # UWB モジュールは基板に載せるだけ（FPC ケーブルでつなぐ）。アンテナ部の下だけ角を切り欠く
    notch_x = round(W_UWB[1] - W_UWB_ANT - 0.3, 2)
    notch_y = round(W_UWB[2] - 0.3, 2)

    X, Y, r = W_HX, W_HY, W_R
    wx, wy0, wy1 = W_WIRE_NOTCH
    pts = arc(-X + r, -Y + r, r, 180, 270) + arc(X - r, -Y + r, r, 270, 360)
    pts += [(X, notch_y), (notch_x, notch_y), (notch_x, Y)]
    pts += arc(-X + r, Y - r, r, 90, 180)
    pts += [(-X, wy1), (wx, wy1), (wx, wy0), (-X, wy0)]
    bd.poly(pts)
    for i, (x, y) in enumerate(W_POSTS):
        bd.hole(f"H{i + 1}", x, y)

    bd.fp("pebble", "XIAO_ESP32C3_SMD", "U1", "XIAO_ESP32C3", *W_XIAO, 180, libdir=mylib)
    # 電子ペーパーの FPC コネクタ。フットプリントの口（ローカル y = +3.65）を -X へ向ける
    bd.fp("Connector_FFC-FPC", "Jushuo_AFC07-S24FCA-00_1x24-1MP_P0.50_Horizontal", "J6", "EPD_FPC_24P",
          W_J6[0] + 3.65, W_J6[1], -90)
    bd.fp("Connector_FFC-FPC", "Hirose_FH12-12S-0.5SH_1x12-1MP_P0.50mm_Horizontal", "J9", "Stamp_UWB_F", *W_J9, 90)
    bd.fp("Connector_PinSocket_2.54mm", "PinSocket_1x07_P2.54mm_Vertical", "J1", "MAX30102_socket", *W_J1, 90, back=True)
    bd.fp("Button_Switch_SMD", "SW_SPDT_PCM12", "SW1", "C&K_PCM12", *W_SW, 0)            # レバーを -Y の側面へ
    bd.fp("pebble", "BAT_Pads_SMD", "J3", "LiPo", *W_BAT, libdir=mylib)
    R, C, C8 = ("Resistor_SMD", "R_0603_1608Metric"), ("Capacitor_SMD", "C_0603_1608Metric"), ("Capacitor_SMD", "C_0805_2012Metric")
    # プルアップと UWB の 3V3（上面、XIAO の上の列）
    for i, (ref, val, lib) in enumerate([("R1", "4.7k", R), ("R2", "4.7k", R), ("R3", "10k", R), ("R6", "10k", R),
                                         ("R7", "10k", R), ("C5", "10u", C8), ("C6", "100n", C)]):
        bd.fp(*lib, ref, val, -0.8 + 1.55 * i + (0.2 if i >= 5 else 0) + (0.2 if i >= 6 else 0), 4.5, 90)
    bd.fp(*R, "R4", "220k", -10.0, -13.3, 90)
    bd.fp(*R, "R5", "220k", -8.4, -13.3, 90)
    bd.fp(*C, "C4", "100n", -6.8, -13.3, 90)
    # 電子ペーパーの昇圧回路。J6 の真ん中のピン（8〜17 番: 信号と 3V3）の前は配線のためにあけ、
    # 部品はつながるピンの近くに分ける: 上の端（2 番 GDR・3 番 RESE・5 番 VSH2）は J6 の +Y 側、
    # 下の端（18〜24 番）のコンデンサとチャージポンプ（D1, D2, C12）は J6 の右下
    bd.fp("Inductor_SMD", "L_Changjiang_FNR3015S", "L1", "47u", -8.8, 4.4, 0)
    bd.fp(*R, "R9", "2.2", -16.05, 10.9, 90)
    bd.fp(*R, "R8", "1M", -14.55, 10.9, 90)
    bd.fp("Package_TO_SOT_SMD", "SOT-323_SC-70", "Q1", "Si1308EDL", -11.9, 11.1, 90)
    bd.fp("Diode_SMD", "D_SOD-123", "D3", "MBR0530", -14.35, 14.0, 0)
    bd.fp(*C, "C13", "1u", -15.3, 16.1, 0)           # VSH2（5 番）
    bd.fp(*C, "C14", "1u", -12.3, 16.1, 0)           # 3V3（15・16 番）
    bd.fp(*C8, "C10", "4.7u", 0.4, 1.2, 0)            # 3V3 の入力（XIAO と抵抗の列の間）
    for i, ref in enumerate(["C15", "C16", "C11", "C17"]):        # VDD, VSH1, PREVGH, VSL
        bd.fp(*C, ref, "1u", -9.75 + 1.55 * i, -3.9, 90)
    bd.fp(*C, "C18", "1u", -9.1, -6.15, 0)           # PREVGL
    bd.fp(*C, "C19", "1u", -6.1, -6.15, 0)           # VCOM
    bd.fp("Diode_SMD", "D_SOD-123", "D1", "MBR0530", -8.2, -8.1, 0)
    bd.fp("Diode_SMD", "D_SOD-123", "D2", "MBR0530", -8.2, -10.45, 0)
    bd.fp(*C8, "C12", "4.7u", -4.7, -9.1, 90)
    bd.fp("TestPoint", "TestPoint_Pad_D1.0mm", "TP1", "EPD_BUSY", -8.5, 0.0, back=True)   # 試験用のパッドだけなので裏へ
    # ハプティクドライバと LRA のパッド（裏）
    bd.fp("Package_SO", "VSSOP-10_3x3mm_P0.5mm", "U2", "DRV2605L", *W_U2, back=True)
    bd.fp("Capacitor_SMD", "C_0603_1608Metric", "C7", "1u", W_U2[0], W_U2[1] + 3.4, 0, back=True)
    bd.fp("Capacitor_SMD", "C_0603_1608Metric", "C8", "1u", W_U2[0], W_U2[1] - 3.4, 0, back=True)
    bd.fp("Capacitor_SMD", "C_0805_2012Metric", "C9", "10u", W_U2[0] - 4.6, W_U2[1], 90, back=True)
    bd.fp("pebble", "LRA_Pads_SMD", "J5", "LRA", *W_LRA_PADS, 180, libdir=mylib, back=True)
    # LRA を貼る場所の円（裏のシルク）。アンテナの切り欠きにかかる所は描かない
    cx, cy, r = W_LRA
    ring = arc(cx, cy, r, 0, 360, 40)
    for a, b in zip(ring, ring[1:]):
        if max(a[0], b[0]) < notch_x - 0.3 or min(a[1], b[1]) < notch_y - 0.3:
            bd.seg(a, b, layer=pcbnew.B_SilkS, w=0.15)
    bd.text("LRA", cx - 1.5, cy, 0.8, layer=pcbnew.B_SilkS)

    bd.text("Heartbeat v1", -7.0, -6.0, 0.8, layer=pcbnew.B_SilkS)
    bd.text("BAT", W_BAT[0] + 3.2, W_BAT[1], 0.8, 90)
    bd.text("SENSOR", W_J1[0] + 7.62, W_J1[1] - 2.3, 0.8, layer=pcbnew.B_SilkS)
    bd.text("EPD", W_J6[0] + 3.0, W_J6[1] + 10.4, 0.8)
    bd.text("UWB", W_J9[0] + 1.0, W_J9[1] - 6.0, 0.8)
    bd.rect(W_UWB[0], W_UWB[1], W_UWB[2], W_UWB[3], layer=pcbnew.Dwgs_User)   # M5Stamp UWB F の置き場所
    bd.text("HAPTIC", W_U2[0] - 1.0, W_U2[1] - 5.8, 0.8, layer=pcbnew.B_SilkS)
    bd.rect(notch_x, X + 0.3, notch_y, Y, layer=pcbnew.Dwgs_User)          # UWB アンテナの下（基板なし）
    bd.save()
    g = bd.geometry()
    g["antenna_notch"] = [notch_x, notch_y]
    return g


if __name__ == "__main__":
    import sys
    if "--watch" in sys.argv:
        g = watch_board()
        (HERE / "out").mkdir(exist_ok=True)
        (HERE / "out" / "watch_pcb_geometry.json").write_text(json.dumps(g, indent=1))
        print("watch pads", len(g["pads"]), "bodies", len(g["bodies"]), "notch", g["antenna_notch"])
        for b in g["bodies"]:
            print(f"  {b['ref']:4s} x {b['x0']:6.2f}..{b['x1']:6.2f}  y {b['y0']:6.2f}..{b['y1']:6.2f}  {'back' if b['back'] else 'top'}")
        sys.exit()
    geo = {"main": main_board().geometry(), "uwb": uwb_board().geometry()}
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "pcb_geometry.json").write_text(json.dumps(geo, indent=1))
    for k, g in geo.items():
        print(k, "pads", len(g["pads"]), "bodies", len(g["bodies"]), "holes", len(g["holes"]))
