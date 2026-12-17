"""
心拍ペブル v0 回路図 (schemdraw)
    pip install schemdraw
    python schematic.py   -> schematic.svg / schematic.png
ネットは名前（SDA, SCL, 3V3 …）でつながっている。同じ名前のラベル同士が接続。
"""
from pathlib import Path
import schemdraw
import schemdraw.elements as elm

HERE = Path(__file__).parent
schemdraw.config(fontsize=11, lw=1.3)


def tag(at, name, direction="right", length=0.9):
    """ピン先に短い線を引いてネット名を付ける"""
    ln = elm.Line().at(at)
    ln = getattr(ln, direction)(length)
    loc = {"right": "right", "left": "left", "up": "top", "down": "bottom"}[direction]
    return ln.label(name, loc=loc, fontsize=11, color="#c00020")


def pin(name, side, anchor=None, **kw):
    return elm.IcPin(name=name, side=side, anchorname=anchor or name.replace("/", "_").replace("+", "P").replace("-", "N"), **kw)


with schemdraw.Drawing(show=False) as d:
    d.config(unit=2.2)

    # ---------------- U1 XIAO ESP32S3 Plus ----------------
    u1 = elm.Ic(pins=[
        pin("BAT-", "left", "BATN"), pin("BAT+", "left", "BATP"),
        pin("GND", "left"), pin("5V", "left", "V5"), pin("3V3", "left", "V33"),
        pin("D7", "right", "D7"), pin("D8 SCK", "right", "D8"), pin("D9 MISO", "right", "D9"), pin("D10 MOSI", "right", "D10"),
        pin("A1", "right", "A1"), pin("D5 SCL", "right", "D5"),
        pin("D4 SDA", "right", "D4"), pin("D3", "right", "D3"),
        pin("D2", "right", "D2"), pin("U.FL", "top", "ANT"),
    ], edgepadW=1.4, edgepadH=0.6, pinspacing=0.9, w=8.0, label="U1  XIAO ESP32S3 Plus", lblloc="bottom", lblofst=0.3).at((0, 0)).right()
    d += u1
    d += tag(u1.V33, "3V3", "left")
    d += tag(u1.V5, "NC", "left")
    d += (g := elm.Line().at(u1.GND).left(0.9))
    d += elm.Ground().at(g.end)
    d += tag(u1.BATP, "VBAT_SW", "left")
    d += (g := elm.Line().at(u1.BATN).left(0.9))
    d += elm.Ground().at(g.end)
    d += tag(u1.D2, "PPG_INT", "right")
    d += tag(u1.D3, "UWB_CS", "right")
    d += tag(u1.D7, "UWB_IRQ", "right")
    d += tag(u1.D8, "UWB_SCK", "right")
    d += tag(u1.D9, "UWB_MISO", "right")
    d += tag(u1.D10, "UWB_MOSI", "right")
    d += tag(u1.D4, "SDA", "right")
    d += tag(u1.D5, "SCL", "right")
    d += tag(u1.A1, "VBAT_SENSE", "right")
    d += elm.Line().at(u1.ANT).up(0.6)
    d += elm.Antenna().label("2.4 GHz FPC antenna", loc="right", fontsize=10)

    # ---------------- J1 MAX30102 module ----------------
    j1 = elm.Ic(pins=[
        pin("GND", "left"), pin("RD", "left"), pin("IRD", "left"), pin("INT", "left"),
        pin("SCL", "left"), pin("SDA", "left"), pin("VIN", "left"),
    ], edgepadW=0.6, edgepadH=0.5, pinspacing=0.9, w=3.4, label="J1  MAX30102 module\n(remove its 3x 4.7k pull-ups)", lblloc="bottom", lblofst=0.3).at((13, 0.4)).right()
    d += j1
    d += tag(j1.VIN, "3V3", "left")
    d += tag(j1.SDA, "SDA", "left")
    d += tag(j1.SCL, "SCL", "left")
    d += tag(j1.INT, "PPG_INT", "left")
    d += elm.NoConnect().at(j1.IRD)
    d += elm.NoConnect().at(j1.RD)
    d += (g := elm.Line().at(j1.GND).left(0.9))
    d += elm.Ground().at(g.end)

    # ---------------- J6 OLED ----------------
    j6 = elm.Ic(pins=[pin("SDA", "left"), pin("SCL", "left"), pin("VCC", "left"), pin("GND", "left")],
                edgepadW=0.6, edgepadH=0.5, pinspacing=0.9, w=3.0,
                label="J6  OLED 0.96in\nSSD1306 I2C 0x3C", lblloc="bottom", lblofst=0.3).at((21, 0.4)).right()
    d += j6
    d += (g := elm.Line().at(j6.GND).left(0.9))
    d += elm.Ground().at(g.end)
    d += tag(j6.VCC, "3V3", "left")
    d += tag(j6.SCL, "SCL", "left")
    d += tag(j6.SDA, "SDA", "left")

    # ---------------- U2 DRV2605L (on the main board) + M1 LRA on J5 pads ----------------
    u2 = elm.Ic(pins=[
        pin("IN/TRIG", "left", "IN"), pin("EN", "left"), pin("SDA", "left"), pin("SCL", "left"), pin("GND", "left"),
        pin("VDD", "left", "VIN"), pin("OUT-", "right", "OUTN"), pin("OUT+", "right", "OUTP"),
    ], edgepadW=0.6, edgepadH=0.5, pinspacing=0.9, w=3.6,
        label="U2  DRV2605L\n(on the main board)\nC7 REG 1u, C8 1u + C9 10u on VDD", lblloc="bottom", lblofst=0.3).at((13, -7.5)).right()
    d += u2
    d += tag(u2.VIN, "3V3", "left", 2.6)
    d += tag(u2.EN, "3V3", "left", 2.6)
    d += (g := elm.Line().at(u2.GND).left(0.9))
    d += elm.Ground().at(g.end)
    d += (g := elm.Line().at(u2.IN).left(0.9))
    d += elm.Ground().at(g.end)
    d += tag(u2.SCL, "SCL", "left", 2.6)
    d += tag(u2.SDA, "SDA", "left", 2.6)
    # LRA
    d += elm.Line().at(u2.OUTP).right(1.0)
    d += elm.Line().up(0.9)
    d += elm.Line().right(1.4)
    top = d.here
    d += elm.Line().at(u2.OUTN).right(1.0)
    d += elm.Line().down(0.9)
    d += elm.Line().right(1.4)
    bot = d.here
    d += elm.Motor().endpoints(top, bot).label("M1  LRA\nVG1040003D\n170Hz 2.5Vrms\nleads on J5 pads\n(board back)", loc="bottom", ofst=0.3, fontsize=10)

    # ---------------- J7/J8 UWB daughter board (DWM3000) ----------------
    j7 = elm.Ic(pins=[pin("GND", "left"), pin("IRQ", "left"), pin("CS", "left"), pin("MOSI", "left"),
                      pin("MISO", "left"), pin("SCK", "left"), pin("3V3", "left", "V33")],
                edgepadW=0.6, edgepadH=0.5, pinspacing=0.9, w=3.4,
                label="J7/J8  UWB board (2nd level)\nDWM3000, ch9, plug-in\n(10k CS pull-up + 10u/100n on it)",
                lblloc="bottom", lblofst=0.3).at((27, -7.5)).right()
    d += j7
    d += tag(j7.V33, "3V3", "left", 1.2)
    d += tag(j7.SCK, "UWB_SCK", "left", 1.2)
    d += tag(j7.MISO, "UWB_MISO", "left", 1.2)
    d += tag(j7.MOSI, "UWB_MOSI", "left", 1.2)
    d += tag(j7.CS, "UWB_CS", "left", 1.2)
    d += tag(j7.IRQ, "UWB_IRQ", "left", 1.2)
    d += (g := elm.Line().at(j7.GND).left(0.9))
    d += elm.Ground().at(g.end)

    # ---------------- I2C / INT pull-ups ----------------
    x0, y0 = -1.0, -4.5
    for i, (ref, net) in enumerate([("R1", "SDA"), ("R2", "SCL"), ("R3", "PPG_INT")]):
        x = x0 + i * 2.2
        d += elm.Vdd().at((x, y0)).label("3V3", fontsize=10)
        d += elm.Resistor().at((x, y0)).down().label(f"{ref}\n4.7k", loc="bottom", ofst=0.15, fontsize=10)
        d += elm.Line().down(0.5)
        d += elm.Label().label(net, loc="bottom", color="#c00020", fontsize=11)

    # ---------------- Power: battery, switch, divider ----------------
    bx, by = -1.0, -11.0
    d += (bt := elm.BatteryCell().at((bx, by)).up())
    bt_top = bt.end
    d += elm.Label().at((bx - 2.3, by + 1.1)).label("BT1  LiPo 3.7V\n402030 200mAh", fontsize=10)
    d += elm.Ground().at((bx, by))
    d += elm.Switch().at(bt_top).right().label("SW1 slide", fontsize=10)
    d += elm.Dot()
    node = d.here
    d += elm.Line().right(1.2).label("VBAT_SW", loc="right", color="#c00020", fontsize=11)
    d += elm.Resistor().at(node).down().label("R4\n220k", loc="bottom", fontsize=10)
    d += elm.Dot()
    mid = d.here
    d += elm.Resistor().down().label("R5\n220k", loc="bottom", fontsize=10)
    d += elm.Ground()
    d += elm.Line().at(mid).right(1.6)
    d += elm.Dot()
    tap = d.here
    d += elm.Line().right(1.0).label("VBAT_SENSE", loc="right", color="#c00020", fontsize=11)
    d += elm.Capacitor().at(tap).down().label("C4\n100nF", loc="bottom", fontsize=10).length(1.6)
    d += elm.Ground()

    d.save(str(HERE / "schematic.svg"))
    d.save(str(HERE / "schematic.png"), dpi=110)
print("saved")
