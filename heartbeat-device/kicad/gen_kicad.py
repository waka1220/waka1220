"""
KiCad 7 プロジェクト生成スクリプト（心拍ペブル v0）

    python gen_kicad.py

出力: pebble.kicad_pro / pebble.kicad_sch / pebble.kicad_sym / pebble.pretty/ / sym-lib-table / fp-lib-table
KiCad の公式シンボルライブラリ（/usr/share/kicad/symbols）からシンボル定義をコピーして回路図に埋め込む。
配線は「ピン → 短い線 → ネットラベル／電源シンボル」で表現している。
"""
import json
import os
import re
import uuid
from pathlib import Path

HERE = Path(__file__).parent
KICAD_SYM = Path(os.environ.get("KICAD_SYMBOL_DIR", "/usr/share/kicad/symbols"))
PROJECT = "pebble"
ROOT_UUID = str(uuid.uuid5(uuid.NAMESPACE_URL, "pebble-root"))
_uid_n = 0


def uid():
    global _uid_n
    _uid_n += 1
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"pebble-{_uid_n}"))


# ------------------------------------------------------------------
# S-expression helpers
# ------------------------------------------------------------------
def extract_block(text, start):
    depth, j, in_str = 0, start, False
    while True:
        c = text[j]
        if c == '"' and text[j - 1] != "\\":
            in_str = not in_str
        elif not in_str:
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return text[start:j + 1]
        j += 1


PIN_RE = re.compile(r'\(pin (\w+) \w+ \(at ([-\d.]+) ([-\d.]+) (\d+)\).*?\(name "([^"]*)".*?\(number "([^"]*)"', re.S)


def load_lib_symbol(lib, name, text=None):
    if text is None:
        text = (KICAD_SYM / f"{lib}.kicad_sym").read_text()
    blk = extract_block(text, text.index(f'(symbol "{name}"'))
    assert "(extends" not in blk, f"{lib}:{name} extends another symbol"
    pins = {}
    for typ, x, y, ang, pname, num in PIN_RE.findall(blk):
        pins[num] = dict(type=typ, x=float(x), y=float(y), ang=int(ang), name=pname)
    full = blk.replace(f'(symbol "{name}"', f'(symbol "{lib}:{name}"', 1)
    return full, pins


# ------------------------------------------------------------------
# Custom XIAO ESP32C3 symbol
# ------------------------------------------------------------------
XIAO_LEFT = [("1", "D0/A0"), ("2", "D1/A1"), ("3", "D2/A2"), ("4", "D3"), ("5", "D4/SDA"), ("6", "D5/SCL"), ("7", "D6/TX")]
XIAO_RIGHT = [("14", "5V"), ("13", "GND"), ("12", "3V3"), ("11", "D10/MOSI"), ("10", "D9/MISO"), ("9", "D8/SCK"), ("8", "D7/RX")]


def xiao_symbol_text():
    pins = []
    for i, (num, nm) in enumerate(XIAO_LEFT):
        y = 7.62 - 2.54 * i
        pins.append(f'      (pin bidirectional line (at -15.24 {y:.2f} 0) (length 2.54)\n'
                    f'        (name "{nm}" (effects (font (size 1.27 1.27)))) (number "{num}" (effects (font (size 1.27 1.27)))))')
    types = {"14": "power_in", "13": "power_in", "12": "power_out"}
    for i, (num, nm) in enumerate(XIAO_RIGHT):
        y = 7.62 - 2.54 * i
        t = types.get(num, "bidirectional")
        pins.append(f'      (pin {t} line (at 15.24 {y:.2f} 180) (length 2.54)\n'
                    f'        (name "{nm}" (effects (font (size 1.27 1.27)))) (number "{num}" (effects (font (size 1.27 1.27)))))')
    return f'''  (symbol "XIAO_ESP32C3" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)
    (property "Reference" "U" (at 0 11.43 0) (effects (font (size 1.27 1.27))))
    (property "Value" "XIAO_ESP32C3" (at 0 -11.43 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "pebble:XIAO_ESP32C3_THT" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "https://wiki.seeedstudio.com/XIAO_ESP32C3_Getting_Started/" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "ki_description" "Seeed Studio XIAO ESP32C3 module (USB-C, LiPo charger, U.FL antenna)" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (symbol "XIAO_ESP32C3_0_1"
      (rectangle (start -12.7 10.16) (end 12.7 -10.16) (stroke (width 0.254) (type default)) (fill (type background)))
    )
    (symbol "XIAO_ESP32C3_1_1"
{chr(10).join(pins)}
    )
  )'''


def xiao_footprint_text():
    pads = []
    for i, (num, _) in enumerate(XIAO_LEFT):
        pads.append((num, -7.62, -7.62 + 2.54 * i))
    for i, (num, _) in enumerate(reversed(XIAO_RIGHT)):   # 8 (bottom) → 14 (top)
        pads.append((num, 7.62, 7.62 - 2.54 * i))
    pad_txt = "\n".join(
        f'  (pad "{n}" thru_hole {"rect" if n == "1" else "circle"} (at {x:.2f} {y:.2f}) (size 1.7 1.7) (drill 1.0) (layers "*.Cu" "*.Mask"))'
        for n, x, y in pads)
    return f'''(footprint "XIAO_ESP32C3_THT" (version 20221018) (generator pebble_gen)
  (layer "F.Cu")
  (descr "Seeed XIAO ESP32C3, 2x7 pins 2.54mm, rows 15.24mm apart. PLACEHOLDER: verify against Seeed official footprint before ordering")
  (attr through_hole)
  (fp_text reference "REF**" (at 0 -12) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
  (fp_text value "XIAO_ESP32C3_THT" (at 0 12) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (fp_text user "USB-C" (at 0 -9.2) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))
  (fp_rect (start -8.9 -10.5) (end 8.9 10.5) (stroke (width 0.12) (type default)) (fill none) (layer "F.SilkS"))
  (fp_rect (start -8.9 -10.5) (end 8.9 10.5) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
  (fp_rect (start -4.5 -11.5) (end 4.5 -7.5) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
  (fp_rect (start -9.4 -11.8) (end 9.4 11) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
{pad_txt}
)
'''


# ------------------------------------------------------------------
# Schematic builder
# ------------------------------------------------------------------
G = 1.27


def snap(v):
    return round(v / G) * G


class Sch:
    def __init__(self):
        self.libs = {}
        self.items = []
        self.refs = {}

    def lib(self, lib_id, text=None):
        if lib_id not in self.libs:
            lib, name = lib_id.split(":")
            self.libs[lib_id] = load_lib_symbol(lib, name, text)
        return self.libs[lib_id][1]

    def place(self, lib_id, ref, value, x, y, rot=0, fp="", props=None, hide_ref=False, ref_at=None, val_at=None):
        pins = self.lib(lib_id)
        x, y = snap(x), snap(y)
        hidden = " hide" if hide_ref else ""
        rx, ry, rj = (x + ref_at[0], y + ref_at[1], "") if ref_at else (x + 2.54, y - 1.27, " (justify left)")
        vx, vy, vj = (x + val_at[0], y + val_at[1], "") if val_at else (x + 2.54, y + 1.27, " (justify left)")
        lines = [f'  (symbol (lib_id "{lib_id}") (at {x:.2f} {y:.2f} {rot}) (unit 1)',
                 f'    (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)',
                 f'    (uuid {uid()})',
                 f'    (property "Reference" "{ref}" (at {rx:.2f} {ry:.2f} 0) (effects (font (size 1.27 1.27)){rj}{hidden}))',
                 f'    (property "Value" "{value}" (at {vx:.2f} {vy:.2f} 0) (effects (font (size 1.27 1.27)){vj}{hidden}))',
                 f'    (property "Footprint" "{fp}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))']
        for k, v in (props or {}).items():
            lines.append(f'    (property "{k}" "{v}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))')
        for num in pins:
            lines.append(f'    (pin "{num}" (uuid {uid()}))')
        lines.append(f'    (instances (project "{PROJECT}" (path "/{ROOT_UUID}" (reference "{ref}") (unit 1))))')
        lines.append('  )')
        self.items.append("\n".join(lines))
        self.refs[ref] = (lib_id, x, y, rot)
        return ref

    def pin_pos(self, ref, num):
        lib_id, x, y, rot = self.refs[ref]
        p = self.lib(lib_id)[num]
        assert rot == 0
        # symbol coords (y up) -> schematic (y down)
        px, py = x + p["x"], y - p["y"]
        a = p["ang"]
        # outward direction = opposite of pin pointing direction
        dx = {0: -1, 90: 0, 180: 1, 270: 0}[a]
        dy = {0: 0, 90: 1, 180: 0, 270: -1}[a]
        return px, py, dx, dy

    def wire(self, x1, y1, x2, y2):
        self.items.append(f'  (wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f})) (stroke (width 0) (type default)) (uuid {uid()}))')

    def label(self, net, x, y, dx, dy):
        ang = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[(dx, dy)]
        just = "left" if ang in (0, 90) else "right"
        self.items.append(f'  (label "{net}" (at {x:.2f} {y:.2f} {ang}) (fields_autoplaced)\n'
                          f'    (effects (font (size 1.27 1.27)) (justify {just} bottom)) (uuid {uid()}))')

    _pwr_n = 0

    def power(self, kind, x, y, dx, dy):
        Sch._pwr_n += 1
        if kind == "GND":
            rot = {(0, 1): 0, (1, 0): 90, (0, -1): 180, (-1, 0): 270}[(dx, dy)]
        else:
            rot = {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270}[(dx, dy)]
        self.lib(f"power:{kind}")
        ref = f"#PWR{Sch._pwr_n:03d}"
        self.items.append(
            f'  (symbol (lib_id "power:{kind}") (at {x:.2f} {y:.2f} {rot}) (unit 1) (in_bom yes) (on_board yes) (dnp no)\n'
            f'    (uuid {uid()})\n'
            f'    (property "Reference" "{ref}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))\n'
            f'    (property "Value" "{kind}" (at {x + dx * 5.6:.2f} {y + dy * 3.3:.2f} 0) (effects (font (size 1.27 1.27)){" hide" if (kind == "GND" and dx) else ""}))\n'
            f'    (property "Footprint" "" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))\n'
            f'    (pin "1" (uuid {uid()}))\n'
            f'    (instances (project "{PROJECT}" (path "/{ROOT_UUID}" (reference "{ref}") (unit 1))))\n  )')

    def pwr_flag(self, x, y):
        Sch._pwr_n += 1
        self.lib("power:PWR_FLAG")
        ref = f"#FLG{Sch._pwr_n:03d}"
        self.items.append(
            f'  (symbol (lib_id "power:PWR_FLAG") (at {x:.2f} {y:.2f} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no)\n'
            f'    (uuid {uid()})\n'
            f'    (property "Reference" "{ref}" (at {x:.2f} {y - 1.9:.2f} 0) (effects (font (size 1.27 1.27)) hide))\n'
            f'    (property "Value" "PWR_FLAG" (at {x:.2f} {y - 3.81:.2f} 0) (effects (font (size 1.27 1.27))))\n'
            f'    (property "Footprint" "" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))\n'
            f'    (pin "1" (uuid {uid()}))\n'
            f'    (instances (project "{PROJECT}" (path "/{ROOT_UUID}" (reference "{ref}") (unit 1))))\n  )')

    def connect(self, ref, num, net, stub=2.54, stubs=None):
        """ピン先に stub の線を引いて、ネットラベル・電源シンボル・NC を付ける"""
        x, y, dx, dy = self.pin_pos(ref, num)
        if net == "NC":
            self.items.append(f'  (no_connect (at {x:.2f} {y:.2f}) (uuid {uid()}))')
            return
        ex, ey = x + dx * stub, y + dy * stub
        self.wire(x, y, ex, ey)
        if net in ("GND", "+3V3"):
            self.power(net, ex, ey, dx, dy)
        else:
            self.label(net, ex, ey, dx, dy)

    def text(self, s, x, y, size=1.27):
        s = s.replace('"', "'").replace("\n", "\\n")
        self.items.append(f'  (text "{s}" (at {x:.2f} {y:.2f} 0)\n    (effects (font (size {size} {size})) (justify left bottom)) (uuid {uid()}))')

    def save(self, path, title):
        libs = "\n".join(t for t, _ in self.libs.values())
        out = f'''(kicad_sch (version 20230121) (generator pebble_gen)
  (uuid {ROOT_UUID})
  (paper "A4")
  (title_block
    (title "{title}")
    (date "2026-12-03")
    (rev "v0")
    (comment 1 "XIAO ESP32C3 + MAX30102 module + DRV2605L + LRA VG1040003D")
  )
  (lib_symbols
{libs}
  )
{chr(10).join(self.items)}
  (sheet_instances (path "/" (page "1")))
)
'''
        path.write_text(out)


# ------------------------------------------------------------------
# Netlist (design)
# ------------------------------------------------------------------
FP_R = "Resistor_SMD:R_0603_1608Metric"
FP_C = "Capacitor_SMD:C_0603_1608Metric"


def build():
    s = Sch()
    custom_text = "(kicad_symbol_lib (version 20220914) (generator pebble_gen)\n" + xiao_symbol_text() + "\n)\n"
    s.lib("pebble:XIAO_ESP32C3", custom_text)

    # ---- U1 XIAO
    s.place("pebble:XIAO_ESP32C3", "U1", "XIAO_ESP32C3", 63.5, 63.5, fp="pebble:XIAO_ESP32C3_THT", ref_at=(0, -11.43), val_at=(0, 11.43))
    u1 = {"1": "NC", "2": "VBAT_SENSE", "3": "PPG_INT", "4": "HAP_EN", "5": "SDA", "6": "SCL", "7": "NC",
          "8": "NC", "9": "NC", "10": "NC", "11": "NC", "12": "+3V3", "13": "GND", "14": "NC"}
    for n, net in u1.items():
        s.connect("U1", n, net, stub=10.16 if n == "12" else 5.08)
    s.text("U.FL: 2.4GHz FPC antenna\nD9 = BOOT button (use as pairing button after boot)\nD0/D8/D9 are strapping pins: keep free", 48.26, 82.55)

    # ---- J1 MAX30102 module (black board, 7 pins)
    s.place("Connector_Generic:Conn_01x07", "J1", "MAX30102_module", 142.24, 55.88,
            fp="Connector_PinHeader_2.54mm:PinHeader_1x07_P2.54mm_Vertical")
    j1 = {"1": "+3V3", "2": "SCL", "3": "SDA", "4": "PPG_INT", "5": "NC", "6": "NC", "7": "GND"}
    for n, net in j1.items():
        s.connect("J1", n, net, stub=10.16 if n == "1" else 5.08)
    s.text("J1 pins: VIN SCL SDA INT IRD RD GND\nRemove the module's 3x 4.7k (472) pull-ups to 1.8V;\nR1-R3 pull SDA/SCL/INT up to 3.3V", 128.27, 71.12)

    # ---- U2 DRV2605L + LRA
    s.place("Driver_Haptic:DRV2605LDGS", "U2", "DRV2605LDGS", 152.4, 119.38, fp="Package_SO:VSSOP-10_3x3mm_P0.5mm", ref_at=(8.89, -11.43), val_at=(8.89, 11.43))
    u2 = {"1": "DRV_REG", "2": "SCL", "3": "SDA", "4": "GND", "5": "HAP_EN", "7": "LRA+", "8": "GND", "9": "LRA-", "10": "+3V3"}
    for n, net in u2.items():
        s.connect("U2", n, net, stub=5.08)
    x6, y6, _, _ = s.pin_pos("U2", "6")
    x10, y10, _, _ = s.pin_pos("U2", "10")
    s.wire(x6, y6, x6, y10 - 5.08)
    s.wire(x6, y10 - 5.08, x10, y10 - 5.08)   # pin 6 (VDD/NC) も 3V3 へ
    s.place("Connector_Generic:Conn_01x02", "J2", "LRA_VG1040003D", 205.74, 114.3,
            fp="Connector_PinHeader_1.27mm:PinHeader_1x02_P1.27mm_Vertical")
    s.connect("J2", "1", "LRA+", stub=5.08)
    s.connect("J2", "2", "LRA-", stub=5.08)
    s.text("LRA: Vybronics VG1040003D\n170Hz, 2.5Vrms, solder thin wires", 195.58, 124.46)

    # decoupling & REG
    for ref, val, x in [("C1", "1u", 119.38), ("C2", "100n", 127.0)]:
        s.place("Device:C", ref, val, x, 137.16, fp=FP_C)
        s.connect(ref, "1", "+3V3")
        s.connect(ref, "2", "GND")
    s.place("Device:C", "C3", "1u", 185.42, 139.7, fp=FP_C)
    s.connect("C3", "1", "DRV_REG")
    s.connect("C3", "2", "GND")
    s.text("C1/C2: place next to U2 VDD (pin 10)", 111.76, 149.86)

    # ---- I2C / INT pull-ups
    for i, (ref, net) in enumerate([("R1", "SDA"), ("R2", "SCL"), ("R3", "PPG_INT")]):
        x = 40.64 + i * 10.16
        s.place("Device:R", ref, "4.7k", x, 111.76, fp=FP_R)
        s.connect(ref, "1", "+3V3")
        s.connect(ref, "2", net)

    # ---- Power: battery, switch, divider
    s.place("Connector_Generic:Conn_01x02", "J3", "LiPo_402030", 30.48, 152.4,
            fp="Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical")
    # J3 pins face left by default -> put labels to the left
    s.connect("J3", "1", "VBAT_RAW", stub=5.08)
    s.connect("J3", "2", "GND", stub=5.08)
    s.place("Switch:SW_SPDT", "SW1", "C&K_PCM12", 58.42, 152.4, fp="Connector_PinHeader_1.27mm:PinHeader_1x03_P1.27mm_Vertical")
    s.connect("SW1", "2", "VBAT_RAW", stub=5.08)
    s.connect("SW1", "1", "VBAT_SW", stub=5.08)
    s.connect("SW1", "3", "NC")
    s.text("SW1: mounted in top shell next to USB-C,\nwired to these 3 pads (pin 3 unused)", 45.72, 142.24)
    s.place("Connector_Generic:Conn_01x02", "J4", "XIAO_BAT_pads", 101.6, 152.4,
            fp="Connector_PinHeader_1.27mm:PinHeader_1x02_P1.27mm_Vertical")
    s.connect("J4", "1", "VBAT_SW", stub=5.08)
    s.connect("J4", "2", "GND", stub=5.08)
    s.text("J4: wires to XIAO back-side BAT+ / BAT- pads\nCharging works only when SW1 is ON", 86.36, 162.56)

    s.place("Device:R", "R4", "220k", 30.48, 172.72, fp=FP_R)
    s.connect("R4", "1", "VBAT_SW")
    s.connect("R4", "2", "VBAT_SENSE")
    s.place("Device:R", "R5", "220k", 48.26, 172.72, fp=FP_R)
    s.connect("R5", "1", "VBAT_SENSE")
    s.connect("R5", "2", "GND")
    s.place("Device:C", "C4", "100n", 66.04, 172.72, fp=FP_C)
    s.connect("C4", "1", "VBAT_SENSE")
    s.connect("C4", "2", "GND")
    s.text("VBAT_SENSE = VBAT / 2\n(XIAO D1 = A1 / GPIO3)", 78.74, 173.99)

    # PWR_FLAG on GND (no power_out pin drives GND)
    s.pwr_flag(210.82, 152.4)
    s.wire(210.82, 152.4, 210.82, 157.48)
    s.power("GND", 210.82, 157.48, 0, 1)

    s.text("Heartbeat Pebble v0  -  nets connect by label name", 25.4, 25.4, size=2.0)
    return s, custom_text


def write_project():
    sch, custom_sym = build()
    sch.save(HERE / f"{PROJECT}.kicad_sch", "Heartbeat Pebble")
    (HERE / f"{PROJECT}.kicad_sym").write_text(custom_sym)
    fpdir = HERE / f"{PROJECT}.pretty"
    fpdir.mkdir(exist_ok=True)
    (fpdir / "XIAO_ESP32C3_THT.kicad_mod").write_text(xiao_footprint_text())
    (HERE / "sym-lib-table").write_text(
        '(sym_lib_table\n  (lib (name "pebble")(type "KiCad")(uri "${KIPRJMOD}/pebble.kicad_sym")(options "")(descr "Heartbeat pebble custom symbols"))\n)\n')
    (HERE / "fp-lib-table").write_text(
        '(fp_lib_table\n  (lib (name "pebble")(type "KiCad")(uri "${KIPRJMOD}/pebble.pretty")(options "")(descr "Heartbeat pebble custom footprints"))\n)\n')
    pro = {"meta": {"filename": f"{PROJECT}.kicad_pro", "version": 1},
           "sheets": [[ROOT_UUID, ""]], "boards": [], "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []}}
    (HERE / f"{PROJECT}.kicad_pro").write_text(json.dumps(pro, indent=2))
    print("written", HERE)


if __name__ == "__main__":
    write_project()
