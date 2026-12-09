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
                bodies.append(dict(ref=ref, value=f.GetValue(), fp=str(f.GetFPID().GetLibItemName()),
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


if __name__ == "__main__":
    geo = {"main": main_board().geometry(), "uwb": uwb_board().geometry()}
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "pcb_geometry.json").write_text(json.dumps(geo, indent=1))
    for k, g in geo.items():
        print(k, "pads", len(g["pads"]), "bodies", len(g["bodies"]), "holes", len(g["holes"]))
