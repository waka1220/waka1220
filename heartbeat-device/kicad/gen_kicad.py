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


def xiao_symbol_text(name="XIAO_ESP32C3", bat_minus=True, desc="Seeed Studio XIAO ESP32C3 module (USB-C, LiPo charger, U.FL antenna)", url="https://wiki.seeedstudio.com/XIAO_ESP32C3_Getting_Started/", fp="pebble:XIAO_ESP32C3_THT"):
    pins = []
    for i, (num, nm) in enumerate(XIAO_LEFT):
        y = 7.62 - 2.54 * i
        pins.append(f'      (pin bidirectional line (at -15.24 {y:.2f} 0) (length 2.54)\n'
                    f'        (name "{nm}" (effects (font (size 1.27 1.27)))) (number "{num}" (effects (font (size 1.27 1.27)))))')
    # 裏面の電池パッド（BAT+ / BAT-）。メイン基板のスルーホールから下側ではんだを流して付ける
    pins.append('      (pin power_in line (at -15.24 -12.70 0) (length 2.54)\n'
                '        (name "BAT+" (effects (font (size 1.27 1.27)))) (number "15" (effects (font (size 1.27 1.27)))))')
    if bat_minus:
        pins.append('      (pin power_in line (at 15.24 -12.70 180) (length 2.54)\n'
                    '        (name "BAT-" (effects (font (size 1.27 1.27)))) (number "16" (effects (font (size 1.27 1.27)))))')
    types = {"14": "power_in", "13": "power_in", "12": "power_out"}
    for i, (num, nm) in enumerate(XIAO_RIGHT):
        y = 7.62 - 2.54 * i
        t = types.get(num, "bidirectional")
        pins.append(f'      (pin {t} line (at 15.24 {y:.2f} 180) (length 2.54)\n'
                    f'        (name "{nm}" (effects (font (size 1.27 1.27)))) (number "{num}" (effects (font (size 1.27 1.27)))))')
    return f'''  (symbol "{name}" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)
    (property "Reference" "U" (at 0 11.43 0) (effects (font (size 1.27 1.27))))
    (property "Value" "{name}" (at 0 -16.51 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "{fp}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "{url}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "ki_description" "{desc}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (symbol "{name}_0_1"
      (rectangle (start -12.7 10.16) (end 12.7 -13.97) (stroke (width 0.254) (type default)) (fill (type background)))
    )
    (symbol "{name}_1_1"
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


XIAO_BAT_PADS = [("15", -4.0, -2.0), ("16", -4.0, 2.0)]   # (番号, x, y) 仮位置。y は KiCad 座標（下向き）


def xiao_smd_footprint_text():
    """XIAO をメイン基板に直接はんだ付けする版（キャスタレーション）。基板の向きに合わせて USB-C を -X に向けてある。
    ピン位置は仮: 2.54 mm ピッチ、列間 15.24 mm。Seeed 公式フットプリントと照合すること。"""
    pads = []
    for i in range(7):                       # 1..7 = D0..D6 (USB 側から)
        pads.append((str(i + 1), -7.62 + 2.54 * i, 8.0))
    for k in range(7):                       # 14..8 = 5V, GND, 3V3, D10, D9, D8, D7 (USB 側から)
        pads.append((str(14 - k), -7.62 + 2.54 * k, -8.0))
    pad_txt = "\n".join(
        f'  (pad "{n}" smd rect (at {x:.2f} {y:.2f}) (size 1.3 2.2) (layers "F.Cu" "F.Paste" "F.Mask"))'
        for n, x, y in pads)
    # 裏面 BAT+ / BAT- の真下にスルーホール。基板の裏からはんだを流し込んで XIAO のパッドとつなぐ。
    # 位置は仮（USB 側寄り・中心線の両側）: Seeed フォーラムの DXF か実物で必ず合わせること
    for n, x, y in XIAO_BAT_PADS:
        pad_txt += f'\n  (pad "{n}" thru_hole circle (at {x:.2f} {y:.2f}) (size 2.0 2.0) (drill 1.2) (layers "*.Cu" "*.Mask"))'
    pad_txt += f'\n  (fp_text user "BAT+" (at {XIAO_BAT_PADS[0][1]:.2f} {XIAO_BAT_PADS[0][2] - 1.8:.2f}) (layer "F.Fab") (effects (font (size 0.6 0.6) (thickness 0.1))))'
    pad_txt += f'\n  (fp_text user "BAT-" (at {XIAO_BAT_PADS[1][1]:.2f} {XIAO_BAT_PADS[1][2] + 1.8:.2f}) (layer "F.Fab") (effects (font (size 0.6 0.6) (thickness 0.1))))'
    return f'''(footprint "XIAO_ESP32C3_SMD" (version 20221018) (generator pebble_gen)
  (layer "F.Cu")
  (descr "Seeed XIAO ESP32C3 surface-mounted by its castellated pads, USB-C toward -X. PLACEHOLDER: verify against Seeed official footprint. Pads 15/16 = plated holes under the bottom-side BAT+/BAT- pads (PLACEHOLDER position), filled with solder from the back. Keep other copper away from the XIAO's bottom-side test pads")
  (attr smd)
  (fp_text reference "REF**" (at 0 -10.6) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
  (fp_text value "XIAO_ESP32C3_SMD" (at 0 10.6) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (fp_text user "USB-C" (at -8.5 0 90) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))
  (fp_rect (start -10.5 -8.9) (end 10.5 8.9) (stroke (width 0.12) (type default)) (fill none) (layer "F.SilkS"))
  (fp_rect (start -10.5 -8.9) (end 10.5 8.9) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
  (fp_rect (start -11.3 -4.5) (end -3.0 4.5) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
  (fp_rect (start -11.6 -9.4) (end 11.0 9.4) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
{pad_txt}
)
'''


def bat_pads_footprint_text():
    """電池の線（+ / −）を直接はんだ付けするパッド。腕時計型ではコネクタを使わない"""
    return '''(footprint "BAT_Pads_SMD" (version 20221018) (generator pebble_gen)
  (layer "F.Cu")
  (descr "Two solder pads for the LiPo leads (cut off the JST plug). Pad 1 = BAT+ (red), pad 2 = BAT- (black)")
  (attr smd)
  (fp_text reference "REF**" (at 0 -3.2) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))
  (fp_text value "BAT_Pads_SMD" (at 0 3.2) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))
  (fp_text user "+" (at 2.0 -1.5) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.18))))
  (fp_text user "-" (at 2.0 1.5) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.18))))
  (fp_rect (start -1.4 -2.8) (end 1.4 2.8) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
  (pad "1" smd rect (at 0 -1.5) (size 2.0 1.6) (layers "F.Cu" "F.Paste" "F.Mask"))
  (pad "2" smd rect (at 0 1.5) (size 2.0 1.6) (layers "F.Cu" "F.Paste" "F.Mask"))
)
'''


def wire_pads_footprint_text(n=5, pitch=2.0):
    """線を直接はんだ付けするパッドの列（センサーからの 5 本）。基板の裏に置く"""
    pads = "\n".join(f'  (pad "{i + 1}" smd {"rect" if i == 0 else "roundrect (roundrect_rratio 0.25)"} (at {(i - (n - 1) / 2) * pitch:.2f} 0) (size 1.4 2.0) (layers "F.Cu" "F.Paste" "F.Mask"))'
                      for i in range(n))
    w = (n - 1) * pitch / 2 + 1.0
    return f'''(footprint "Wire_Pads_1x{n:02d}_P{pitch:.1f}mm_SMD" (version 20221018) (generator pebble_gen)
  (layer "F.Cu")
  (descr "{n} solder pads for wires, {pitch} mm pitch. Pad 1 is square")
  (attr smd)
  (fp_text reference "REF**" (at 0 -2.2) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))
  (fp_text value "Wire_Pads" (at 0 2.2) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))
  (fp_rect (start {-w:.2f} -1.25) (end {w:.2f} 1.25) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
  (fp_rect (start {-w + 0.2:.2f} -1.0) (end {w - 0.2:.2f} 1.0) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
{pads}
)
'''


# XIAO ESP32S3 Plus。Seeed 公式の KiCad ライブラリ（Seeed-Studio/OPL_Kicad_Library の
# "Seeed Studio XIAO Series Library/XIAO-ESP32-S3-Plus-SMD.kicad_mod"）の寸法を、USB-C が -X を向くように 180° 回した。
# 公式は USB-C が +X、1 番ピンが (7.62, -8.255)。ここでは (x, y) -> (-x, -y)。
# ふちのパッド: 公式は幅 0.95・長さ 2.032、中心 8.255（外の端 9.271）。外の端を前の版と同じ 9.1 に止め
# （パッドのすぐ外を通る線とのすき間を残す）、内の端は公式どおり 7.239。XIAO のふち（8.89）の半円の穴は全部パッドに乗る
S3P_EDGE_Y = 8.17                      # ふちのパッドの列（中心）
S3P_EDGE_SIZE = (0.95, 1.862)          # 幅 x 長さ
# 裏の電池パッド（公式 32 = VBAT、2.5 x 1.1 mm、中心 (5.518, 0.994)）の下にスルーホールを開け、基板の裏からはんだを流し込む。
# 穴はパッドの中の USB 側寄り（x = 6.4）: XIAO の下を通る UWB と電子ペーパーの線をよけるため。
# 裏の GND パッド（公式 33）は XIAO の中でふちの GND（13 番）とつながっているので、穴は開けない
S3P_VBAT_PAD = (5.518, 0.994)
XIAO_S3P_BAT = [("15", 6.4, 0.994)]    # 15 = BAT+（VBAT）
# 穴の輪は表が φ1.0（まわりの線をよけるため小さい）。裏はこて先を当てられるよう 2.4 x 1.4 の楕円の SMD パッド（同じ番号）を重ねる
S3P_BAT_BACK = (2.4, 1.4)
# 公式の 15〜23（ふちの追加のパッド、D11〜D19）と 24〜31・34（裏のパッド）は使わないので、銅を置かず Dwgs.User に印だけ描く（Fab に描くと 3D の XIAO の箱が広がる）
S3P_EXTRA_EDGE = [(-6.35, 8.655), (-3.81, 8.655), (-1.27, 8.655), (1.27, 8.655), (3.81, 8.655), (6.35, 8.655),
                  (6.35, -8.655), (3.81, -8.655), (1.27, -8.655)]
S3P_BOTTOM = [(-8.636, 1.27), (-8.636, -1.27), (-6.096, 1.27), (-6.096, -1.27),
              (-3.556, 1.27), (-3.556, -1.27), (-1.016, 1.27), (-1.016, -1.27)]


def xiao_s3p_smd_footprint_text():
    """XIAO ESP32S3 Plus をメイン基板に直接はんだ付けする版（ふちの半円の穴）。USB-C は -X"""
    w, l = S3P_EDGE_SIZE
    pads = []
    for i in range(7):                       # 1..7 = D0..D6 (USB 側から)
        pads.append((str(i + 1), -7.62 + 2.54 * i, S3P_EDGE_Y))
    for k in range(7):                       # 14..8 = 5V, GND, 3V3, D10, D9, D8, D7 (USB 側から)
        pads.append((str(14 - k), -7.62 + 2.54 * k, -S3P_EDGE_Y))
    out = [f'  (pad "{n}" smd roundrect (at {x:.3f} {y:.3f}) (size {w} {l}) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))'
           for n, x, y in pads]
    for n, x, y in XIAO_S3P_BAT:
        out.append(f'  (pad "{n}" thru_hole circle (at {x:.3f} {y:.3f}) (size 1.0 1.0) (drill 0.7) (layers "*.Cu" "*.Mask"))')
        out.append(f'  (pad "{n}" smd oval (at {x:.3f} {y:.3f}) (size {S3P_BAT_BACK[0]} {S3P_BAT_BACK[1]}) (layers "B.Cu" "B.Mask"))')
    fab = []
    for x, y in S3P_EXTRA_EDGE:
        fab.append(f'  (fp_rect (start {x - 0.475:.3f} {y - 0.616:.3f}) (end {x + 0.475:.3f} {y + 0.616:.3f}) (stroke (width 0.05) (type default)) (fill none) (layer "Dwgs.User"))')
    for x, y in S3P_BOTTOM:
        fab.append(f'  (fp_circle (center {x:.3f} {y:.3f}) (end {x + 0.85:.3f} {y:.3f}) (stroke (width 0.05) (type default)) (fill none) (layer "Dwgs.User"))')
    fab.append('  (fp_rect (start 0.625 -2.525) (end 3.125 0.275) (stroke (width 0.05) (type default)) (fill none) (layer "Dwgs.User"))')
    for (x, y), nm in ((S3P_VBAT_PAD, "VBAT"), ((5.518, -1.006), "GND")):   # XIAO の裏の電池パッド（2.5 x 1.1）
        fab.append(f'  (fp_rect (start {x - 1.25:.3f} {y - 0.55:.3f}) (end {x + 1.25:.3f} {y + 0.55:.3f}) (stroke (width 0.05) (type default)) (fill none) (layer "Dwgs.User"))')
        fab.append(f'  (fp_text user "{nm}" (at {x:.2f} {y + (1.2 if nm == "VBAT" else -1.2):.2f}) (layer "F.Fab") (effects (font (size 0.5 0.5) (thickness 0.08))))')
    return f'''(footprint "XIAO_ESP32S3Plus_SMD" (version 20221018) (generator pebble_gen)
  (layer "F.Cu")
  (descr "Seeed XIAO ESP32S3 Plus surface-mounted by its castellated pads, USB-C toward -X. Edge pads from Seeed's official XIAO-ESP32-S3-Plus-SMD footprint (rotated 180 deg). Pad 15 = plated hole under the bottom-side VBAT pad (official pad 32), filled with solder from the back. The bottom GND pad (33) is tied to edge pin 13 inside the XIAO, so it gets no hole. Extra edge pads (D11-D19) and bottom pads are not used: drawn on Dwgs.User only")
  (attr smd)
  (fp_text reference "REF**" (at 0 -10.6) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
  (fp_text value "XIAO_ESP32S3_Plus" (at 0 10.6) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (fp_text user "USB-C" (at -8.5 0 90) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))
  (fp_rect (start -10.5 -8.9) (end 10.5 8.9) (stroke (width 0.12) (type default)) (fill none) (layer "F.SilkS"))
  (fp_rect (start -10.5 -8.9) (end 10.5 8.9) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
  (fp_rect (start -11.3 -4.5) (end -3.0 4.5) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
  (fp_rect (start -11.6 -9.4) (end 11.0 9.4) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
{chr(10).join(fab)}
{chr(10).join(out)}
)
'''


def lra_pads_footprint_text():
    """LRA の 2 本の線をはんだ付けするパッド。基板の裏（LRA のすぐ横）に置く。極性なし"""
    return '''(footprint "LRA_Pads_SMD" (version 20221018) (generator pebble_gen)
  (layer "F.Cu")
  (descr "Two solder pads for the leads of an LRA (Vybronics VG1040003D). Place on the back next to the LRA")
  (attr smd)
  (fp_text reference "REF**" (at 0 -3.2) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))
  (fp_text value "LRA_Pads_SMD" (at 0 3.2) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))
  (fp_text user "LRA" (at 2.2 0 90) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))
  (fp_rect (start -1.4 -2.8) (end 1.4 2.8) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
  (pad "1" smd rect (at 0 -1.5) (size 2.0 1.6) (layers "F.Cu" "F.Paste" "F.Mask"))
  (pad "2" smd rect (at 0 1.5) (size 2.0 1.6) (layers "F.Cu" "F.Paste" "F.Mask"))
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

    def junction(self, x, y):
        self.items.append(f'  (junction (at {x:.2f} {y:.2f}) (diameter 0) (color 0 0 0 0) (uuid {uid()}))')

    def save(self, path, title, comment="XIAO ESP32C3 + MAX30102 module + DRV2605L + OLED + LRA", paper="A4", rev="v0"):
        libs = "\n".join(t for t, _ in self.libs.values())
        out = f'''(kicad_sch (version 20230121) (generator pebble_gen)
  (uuid {ROOT_UUID})
  (paper "{paper}")
  (title_block
    (title "{title}")
    (date "2026-12-03")
    (rev "{rev}")
    (comment 1 "{comment}")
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
    s.place("pebble:XIAO_ESP32C3", "U1", "XIAO_ESP32C3", 63.5, 63.5, fp="pebble:XIAO_ESP32C3_SMD", ref_at=(0, -11.43), val_at=(0, 16.51))
    u1 = {"1": "NC", "2": "VBAT_SENSE", "3": "PPG_INT", "4": "UWB_CS", "5": "SDA", "6": "SCL", "7": "NC",
          "8": "UWB_IRQ", "9": "UWB_SCK", "10": "UWB_MISO", "11": "UWB_MOSI", "12": "+3V3", "13": "GND", "14": "NC",
          "15": "VBAT_SW", "16": "GND"}
    for n, net in u1.items():
        s.connect("U1", n, net, stub=10.16 if n == "12" else 5.08)
    s.text("U.FL: 2.4GHz FPC antenna\nD9 = BOOT button (use as pairing button after boot)\nD0/D8/D9 are strapping pins. D8-D10 = SPI to UWB board:\nUWB_CS has a 10k pull-up on the UWB board so D9 stays high at boot\nBAT+/BAT- (15/16): plated holes under the XIAO's back pads,\nsoldered from the main board's back. Charging works only when SW1 is ON\nMOD (TBD): XIAO charger ISET resistor 2.7k -> R = 1000/I, chosen once the battery is known", 48.26, 93.98)

    # ---- J1 MAX30102 module (black board, 7 pins)
    s.place("Connector_Generic:Conn_01x07", "J1", "MAX30102_module", 142.24, 55.88,
            fp="Connector_PinHeader_2.54mm:PinHeader_1x07_P2.54mm_Vertical")
    j1 = {"1": "+3V3", "2": "SCL", "3": "SDA", "4": "PPG_INT", "5": "NC", "6": "NC", "7": "GND"}
    for n, net in j1.items():
        s.connect("J1", n, net, stub=10.16 if n == "1" else 5.08)
    s.text("J1 pins: VIN SCL SDA INT IRD RD GND\nSensor hangs face-down under the board\non a 2.54mm header (2.5mm spacer).\nModule is flipped: check pin order!\nRemove the module's 3x 4.7k (472) pull-ups to 1.8V;\nR1-R3 pull SDA/SCL/INT up to 3.3V", 128.27, 78.74)

    # ---- U2 DRV2605L haptic driver (on the main board) + J5 LRA pads (back side)
    s.place("Driver_Haptic:DRV2605LDGS", "U2", "DRV2605L", 152.4, 116.84, fp="Package_SO:VSSOP-10_3x3mm_P0.5mm",
            ref_at=(5.08, -11.43), val_at=(5.08, 11.43))
    s.connect("U2", "3", "SDA", stub=5.08)
    s.connect("U2", "2", "SCL", stub=5.08)
    s.connect("U2", "4", "GND", stub=5.08)                  # IN/TRIG unused
    s.connect("U2", "5", "+3V3", stub=10.16)                # EN high: standby via I2C MODE register
    s.connect("U2", "8", "GND", stub=5.08)
    vx, vy, _, _ = s.pin_pos("U2", "6")                     # VDD/NC -> VDD (pin 10)
    wx, wy, _, _ = s.pin_pos("U2", "10")
    s.wire(wx, wy, wx, wy - 2.54)
    s.wire(wx, wy - 2.54, wx, wy - 5.08)
    s.power("+3V3", wx, wy - 5.08, 0, -1)
    s.wire(vx, vy, vx, vy - 2.54)
    s.wire(vx, vy - 2.54, wx, wy - 2.54)
    s.junction(wx, wy - 2.54)
    s.connect("U2", "1", "DRV_REG", stub=5.08)
    s.place("Connector_Generic:Conn_01x02", "J5", "LRA_VG1040003D", 180.34, 111.76, fp="pebble:LRA_Pads_SMD")
    for pin_u, pin_j, net in (("7", "1", "LRA+"), ("9", "2", "LRA-")):
        ux, uy, _, _ = s.pin_pos("U2", pin_u)
        jx, jy, _, _ = s.pin_pos("J5", pin_j)
        s.wire(ux, uy, jx, jy)
        s.label(net, ux + 2.54, uy, 1, 0)
    for ref, val, x, fp, n1 in (("C7", "1u", 165.1, FP_C, "DRV_REG"), ("C8", "1u", 177.8, FP_C, "+3V3"),
                                ("C9", "10u", 190.5, "Capacitor_SMD:C_0805_2012Metric", "+3V3")):
        s.place("Device:C", ref, val, x, 139.7, fp=fp)
        s.connect(ref, "1", n1, stub=2.54)
        s.connect(ref, "2", "GND", stub=2.54)
    s.text("U2: DRV2605L on the main board (top), I2C 0x5A.\nEN tied high: standby via the MODE register. IN/TRIG unused.\n"
           "C7 = REG bypass, C8/C9 = VDD bypass, all close to U2.\nJ5 = two pads on the board's BACK next to the LRA:\n"
           "solder the LRA VG1040003D leads there (polarity free).\nRun auto-calibration once: LRA mode, 2.5 Vrms, 170 Hz", 127.0, 163.83)

    # ---- J6 0.96" I2C OLED (SSD1306, 0x3C)
    s.place("Connector_Generic:Conn_01x04", "J6", "OLED_socket", 205.74, 55.88,
            fp="Connector_PinSocket_2.54mm:PinSocket_1x04_P2.54mm_Vertical")
    j6 = {"1": "GND", "2": "+3V3", "3": "SCL", "4": "SDA"}             # OLED のピンの並びそのまま
    for n, net in j6.items():
        s.connect("J6", n, net, stub=10.16 if n == "2" else 5.08)
    s.text("J6: 2.54mm 1x4 socket (8.5mm tall) right under the\nOLED pins. OLED (SSD1306 0x3C) gets a long-pin header\npointing down; closing the top shell plugs it in.\nOrder GND VCC SCL SDA (some boards: VCC GND ...\ncheck silkscreen and swap nets!)", 190.5, 74.93)

    # ---- J7 / J8 sockets for the UWB daughter board (2nd level, DWM3000)
    for ref, y, pins in [("J7", 101.6, {"1": "+3V3", "2": "GND", "3": "UWB_SCK", "4": "UWB_MISO"}),
                         ("J8", 127.0, {"1": "UWB_MOSI", "2": "UWB_CS", "3": "UWB_IRQ", "4": "GND"})]:
        s.place("Connector_Generic:Conn_01x04", ref, "UWB_socket", 215.9, y,
                fp="Connector_PinSocket_2.54mm:PinSocket_1x04_P2.54mm_Vertical")
        for n, net in pins.items():
            s.connect(ref, n, net, stub=10.16 if net == "+3V3" else 5.08)
    s.text("J7/J8: low-profile 1x4 sockets, y = +/-11.5 mm apart\nUWB daughter board (kicad/uwb/) plugs in here.\nOptional: leave empty, everything else works", 226.06, 96.52)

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
    s.place("Switch:SW_SPDT", "SW1", "C&K_PCM12", 58.42, 152.4, fp="Button_Switch_SMD:SW_SPDT_PCM12")
    s.connect("SW1", "2", "VBAT_RAW", stub=5.08)
    s.connect("SW1", "1", "VBAT_SW", stub=5.08)
    s.connect("SW1", "3", "NC")
    s.text("SW1: soldered on the main board's underside at the\nflat end; lever pokes out under USB-C (pin 3 unused)", 45.72, 142.24)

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


def add_dwm(s, x=101.6, y=88.9, note_x=63.5, note_y=139.7, antenna_note="Point it toward the pebble tip (away from display, battery, LRA)."):
    """DWM3000 (U3) と、そのまわりの配線・注記"""
    t = (KICAD_SYM / "RF_Module.kicad_sym").read_text()
    blk = extract_block(t, t.index('(symbol "DWM1000"')).replace('"DWM1000', '"DWM3000')
    s.lib("RF_Module:DWM3000", "(kicad_symbol_lib\n" + blk + "\n)")
    s.place("RF_Module:DWM3000", "U3", "DWM3000", x, y, fp="RF_Module:DWM1000",
            ref_at=(-17.78, -30.48), val_at=(10.16, -30.48))
    # 3.3 V: pins 5, 6, 7 tied together
    ends = []
    for n in ("5", "6", "7"):
        px, py, dx, dy = s.pin_pos("U3", n)
        s.wire(px, py, px, py - 2.54)
        ends.append((px, py - 2.54))
    (x5, yy), (x6, _), (x7, _) = ends
    s.wire(x7, yy, x6, yy)
    s.wire(x6, yy, x5, yy)
    s.wire(x6, yy, x6, yy - 2.54)
    s.junction(x6, yy)
    s.power("+3V3", x6, yy - 2.54, 0, -1)
    s.connect("U3", "8", "GND")        # 16, 21, 23, 24 (VSS) are stacked on the same point
    sig = {"20": "UWB_SCK", "19": "UWB_MISO", "18": "UWB_MOSI", "17": "UWB_CS", "22": "UWB_IRQ"}
    for n, net in sig.items():
        s.connect("U3", n, net, stub=5.08)
    s.connect("U3", "2", "GND", stub=5.08)     # WAKEUP unused -> GND
    for n in ("1", "3", "4", "9", "10", "11", "12", "13", "14", "15"):
        s.connect("U3", n, "NC")
    s.text("WAKEUP tied low (unused). RSTn left open: use SPI soft reset.\nGPIO0-7, EXTON unused.\nDWM3000 is pin-compatible with DWM1000 (same land pattern).\nVerify against the Qorvo DWM3000 datasheet before ordering.", note_x, note_y)
    s.text("ANTENNA: keep the antenna end (~10 mm) hanging past the board edge.\nNo copper, traces or parts under / around it on any layer.\n" + antenna_note, note_x, note_y + 15.24)
    s.text("Channel: use ch9 (~8 GHz) only in Japan, indoor use only. ch5 is not allowed.", note_x, note_y + 27.94)


def build_uwb():
    s = Sch()
    add_dwm(s)
    for ref, y, pins in [("P1", 71.12, {"1": "+3V3", "2": "GND", "3": "UWB_SCK", "4": "UWB_MISO"}),
                         ("P2", 96.52, {"1": "UWB_MOSI", "2": "UWB_CS", "3": "UWB_IRQ", "4": "GND"})]:
        s.place("Connector_Generic:Conn_01x04", ref, "to_main_J7" if ref == "P1" else "to_main_J8", 165.1, y,
                fp="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical")
        for n, net in pins.items():
            s.connect(ref, n, net, stub=10.16 if net == "+3V3" else 5.08)
    s.text("P1/P2: pin headers on the underside,\nplug into main board J7/J8", 154.94, 109.22)

    s.place("Device:R", "R6", "10k", 147.32, 132.08, fp=FP_R)
    s.connect("R6", "1", "+3V3")
    s.connect("R6", "2", "UWB_CS")
    s.place("Device:C", "C5", "10u", 160.02, 132.08, fp="Capacitor_SMD:C_0805_2012Metric")
    s.connect("C5", "1", "+3V3")
    s.connect("C5", "2", "GND")
    s.place("Device:C", "C6", "100n", 172.72, 132.08, fp=FP_C)
    s.connect("C6", "1", "+3V3")
    s.connect("C6", "2", "GND")
    s.text("R6: CS pull-up (keeps XIAO D9/MISO quiet at boot)\nC5/C6: next to DWM3000 VDD3V3", 147.32, 154.94)
    for x, net in [(195.58, "+3V3"), (205.74, "GND")]:
        s.pwr_flag(x, 132.08)
        s.wire(x, 132.08, x, 137.16)
        s.power(net, x, 137.16, 0, 1)
    s.text("UWB daughter board (2nd level)  -  DWM3000", 25.4, 25.4, size=2.0)
    return s


def build_watch():
    """腕時計型のメイン基板（1 枚）。UWB は M5Stamp UWB F を FPC ケーブルでつなぐ"""
    s = Sch()
    custom_text = "(kicad_symbol_lib (version 20220914) (generator pebble_gen)\n" + xiao_symbol_text(
        "XIAO_ESP32S3_Plus", False, "Seeed Studio XIAO ESP32S3 Plus module (USB-C, LiPo charger, U.FL antenna)",
        "https://wiki.seeedstudio.com/xiao_esp32s3_getting_started/", "pebble:XIAO_ESP32S3Plus_SMD") + "\n)\n"
    s.lib("pebble:XIAO_ESP32S3_Plus", custom_text)

    # ---- U1 XIAO ESP32S3 Plus（USB-C をケースの端面へ）
    s.place("pebble:XIAO_ESP32S3_Plus", "U1", "XIAO_ESP32S3_Plus", 63.5, 63.5, fp="pebble:XIAO_ESP32S3Plus_SMD", ref_at=(0, -11.43), val_at=(0, 16.51))
    u1 = {"1": "EPD_CS", "2": "VBAT_SENSE", "3": "EPD_RST", "4": "UWB_CS", "5": "SDA", "6": "SCL", "7": "EPD_DC",
          "8": "UWB_IRQ", "9": "UWB_SCK", "10": "UWB_MISO", "11": "UWB_MOSI", "12": "+3V3", "13": "GND", "14": "NC",
          "15": "VBAT_SW"}
    for n, net in u1.items():
        s.connect("U1", n, net, stub=10.16 if n == "12" else 5.08)
    s.text("XIAO ESP32S3 Plus. U.FL: 2.4GHz FPC antenna (stick it inside the lid, away from the UWB antenna)\nD0-D10 = GPIO1-6, 43, 44, 7-9. None matters at boot (D2 = GPIO3 selects JTAG only if an eFuse is burned; BOOT = GPIO0 on the XIAO)\nD8-D10 = SPI shared by the UWB module (J9) and the e-paper (J6, write-only):\nR6 pulls UWB_CS high, R7 pulls EPD_CS (D0 = GPIO1) high\nD6 = EPD_DC (also U0TXD: boot log only toggles DC while EPD_CS is high)\nBAT+ (15): plated hole under the XIAO's back VBAT pad (its back GND pad = edge pin 13 inside the XIAO),\nsoldered from the main board's back (keep the solder flat: battery foam is below).\nCharging works only when SW1 is ON. The extra edge pads D11-D19 are left unconnected", 48.26, 93.98)

    # ---- J1 MAX30102 module: low-profile round-pin socket on the board's back, the sensor's pins plug in from below
    s.place("Connector_Generic:Conn_01x07", "J1", "MAX30102_socket", 142.24, 55.88,
            fp="Connector_PinSocket_2.54mm:PinSocket_1x07_P2.54mm_Vertical")
    j1 = {"1": "+3V3", "2": "SCL", "3": "SDA", "4": "NC", "5": "NC", "6": "NC", "7": "GND"}
    for n, net in j1.items():
        s.connect("J1", n, net, stub=10.16 if n == "1" else 5.08)
    s.text("J1: single-row round-pin IC socket (~3 mm tall) on the board's BACK.\nModule pins VIN SCL SDA INT IRD RD GND (IRD / RD unused).\nThe sensor (face down on the case back) gets bare pins pointing up\nthat plug into J1. Module is flipped: check pin 1 end!\nRemove the module's 3x 4.7k (472) pull-ups to 1.8V;\nR1/R2 pull SDA/SCL up to 3.3V.\nINT is not wired (no free GPIO): firmware polls the FIFO", 128.27, 76.2)

    # ---- U2 DRV2605L (board back, above the LRA) + J5 LRA pads (back)
    s.place("Driver_Haptic:DRV2605LDGS", "U2", "DRV2605L", 152.4, 116.84, fp="Package_SO:VSSOP-10_3x3mm_P0.5mm",
            ref_at=(5.08, -11.43), val_at=(5.08, 11.43))
    s.connect("U2", "3", "SDA", stub=5.08)
    s.connect("U2", "2", "SCL", stub=5.08)
    s.connect("U2", "4", "GND", stub=5.08)
    s.connect("U2", "5", "+3V3", stub=10.16)
    s.connect("U2", "8", "GND", stub=5.08)
    vx, vy, _, _ = s.pin_pos("U2", "6")
    wx, wy, _, _ = s.pin_pos("U2", "10")
    s.wire(wx, wy, wx, wy - 2.54)
    s.wire(wx, wy - 2.54, wx, wy - 5.08)
    s.power("+3V3", wx, wy - 5.08, 0, -1)
    s.wire(vx, vy, vx, vy - 2.54)
    s.wire(vx, vy - 2.54, wx, wy - 2.54)
    s.junction(wx, wy - 2.54)
    s.connect("U2", "1", "DRV_REG", stub=5.08)
    s.place("Connector_Generic:Conn_01x02", "J5", "LRA_VG1040003D", 180.34, 111.76, fp="pebble:LRA_Pads_SMD")
    for pin_u, pin_j, net in (("7", "1", "LRA+"), ("9", "2", "LRA-")):
        ux, uy, _, _ = s.pin_pos("U2", pin_u)
        jx, jy, _, _ = s.pin_pos("J5", pin_j)
        s.wire(ux, uy, jx, jy)
        s.label(net, ux + 2.54, uy, 1, 0)
    for ref, val, x, fp, n1 in (("C7", "1u", 165.1, FP_C, "DRV_REG"), ("C8", "1u", 177.8, FP_C, "+3V3"),
                                ("C9", "10u", 190.5, "Capacitor_SMD:C_0805_2012Metric", "+3V3")):
        s.place("Device:C", ref, val, x, 139.7, fp=fp)
        s.connect(ref, "1", n1, stub=2.54)
        s.connect(ref, "2", "GND", stub=2.54)
    s.text("U2: DRV2605L on the board's BACK, above the LRA, I2C 0x5A.\nEN tied high: standby via the MODE register. IN/TRIG unused.\n"
           "C7 = REG bypass, C8/C9 = VDD bypass, all close to U2 (back).\nJ5 = two pads on the BACK next to the LRA:\n"
           "solder the LRA VG1040003D leads there (polarity free).\nRun auto-calibration once: LRA mode, 2.5 Vrms, 170 Hz", 127.0, 163.83)

    # ---- J6 e-paper GDEY0154D67 (1.54in 200x200, SSD1681): 0.5 mm 24P FPC + Good Display reference driver
    s.place("Connector_Generic:Conn_01x24", "J6", "EPD_GDEY0154D67", 381.0, 226.06,
            fp="Connector_FFC-FPC:Jushuo_AFC07-S24FCA-00_1x24-1MP_P0.50_Horizontal")
    j6 = {"1": "NC", "2": "EPD_GDR", "3": "EPD_RESE", "4": "NC", "5": "EPD_VSH2", "6": "NC", "7": "NC", "8": "GND",
          "9": "EPD_BUSY", "10": "EPD_RST", "11": "EPD_DC", "12": "EPD_CS", "13": "UWB_SCK", "14": "UWB_MOSI",
          "15": "+3V3", "16": "+3V3", "17": "GND", "18": "EPD_VDD", "19": "NC", "20": "EPD_VSH1", "21": "EPD_PREVGH",
          "22": "EPD_VSL", "23": "EPD_PREVGL", "24": "EPD_VCOM"}
    for n, net in j6.items():
        if n == "16":   # VCI joins VDDIO's stub: one +3V3 symbol for both
            x1, y1, dx1, _ = s.pin_pos("J6", "15")
            x2, y2, _, _ = s.pin_pos("J6", "16")
            ex = x1 + dx1 * 12.7
            s.wire(x2, y2, ex, y2); s.wire(ex, y2, ex, y1); s.junction(ex, y1); continue
        s.connect("J6", n, net, stub=12.7 if n == "15" else 5.08)
    # boost: L1 / Q1 / R8 / R9 make VGH, and through the C12 charge pump VGL, from 3.3 V
    s.place("Device:L", "L1", "47u", 228.6, 195.58, fp="Inductor_SMD:L_Changjiang_FNR3015S")
    s.connect("L1", "1", "+3V3", stub=5.08)
    s.connect("L1", "2", "EPD_SW", stub=5.08)
    s.place("Device:Q_NMOS_GSD", "Q1", "Si1308EDL", 228.6, 233.68, fp="Package_TO_SOT_SMD:SOT-323_SC-70",
            ref_at=(7.62, -1.27), val_at=(7.62, 1.27))
    s.connect("Q1", "1", "EPD_GDR", stub=5.08)
    s.connect("Q1", "2", "EPD_RESE", stub=5.08)
    s.connect("Q1", "3", "EPD_SW", stub=5.08)
    for ref, val, x, n1, n2 in (("R8", "1M", 220.98, "EPD_GDR", "GND"), ("R9", "2.2", 236.22, "EPD_RESE", "GND")):
        s.place("Device:R", ref, val, x, 259.08, fp=FP_R)
        s.connect(ref, "1", n1, stub=5.08)
        s.connect(ref, "2", n2, stub=5.08)
    for ref, y, k, a_ in (("D3", 205.74, "EPD_PREVGH", "EPD_SW"), ("D2", 228.6, "GND", "EPD_PUMP"),
                          ("D1", 251.46, "EPD_PUMP", "EPD_PREVGL")):
        s.place("Device:D_Schottky", ref, "MBR0530", 256.54, y, fp="Diode_SMD:D_SOD-123")
        s.connect(ref, "1", k, stub=5.08)
        s.connect(ref, "2", a_, stub=5.08)
    caps = [("C10", "4.7u", "+3V3", "GND"), ("C12", "4.7u", "EPD_SW", "EPD_PUMP"), ("C11", "1u", "EPD_PREVGH", "GND"),
            ("C13", "1u", "EPD_VSH2", "GND"), ("C14", "1u", "+3V3", "GND"), ("C15", "1u", "EPD_VDD", "GND"),
            ("C16", "1u", "EPD_VSH1", "GND"), ("C17", "1u", "EPD_VSL", "GND"), ("C18", "1u", "EPD_PREVGL", "GND"),
            ("C19", "1u", "EPD_VCOM", "GND")]
    for i, (ref, val, n1, n2) in enumerate(caps):
        x, y = 284.48 + (i % 5) * 12.7, 205.74 + (i // 5) * 45.72
        s.place("Device:C", ref, val, x, y, fp="Capacitor_SMD:C_0805_2012Metric" if val == "4.7u" else FP_C)
        s.connect(ref, "1", n1, stub=5.08)
        s.connect(ref, "2", n2, stub=5.08)
    s.place("Device:R", "R7", "10k", 200.66, 208.28, fp=FP_R)
    s.connect("R7", "1", "+3V3", stub=5.08)
    s.connect("R7", "2", "EPD_CS", stub=5.08)
    s.place("Connector:TestPoint", "TP1", "EPD_BUSY", 200.66, 233.68, fp="TestPoint:TestPoint_Pad_D1.0mm")
    s.connect("TP1", "1", "EPD_BUSY", stub=5.08)
    s.text("J6: e-paper GDEY0154D67 (Good Display; Seeed 104990843 is the same panel), 0.5 mm 24P FPC.\n"
           "L1 Q1 R8 R9 D1-D3 C10-C19 = Good Display reference circuit (datasheet sec. 13). Caps 25 V.\n"
           "BS1 = GND: 4-wire SPI, write only (SCK = D8, SDI = D10, shared with the UWB module).\n"
           "BUSY goes to TP1 only (no free GPIO): firmware waits fixed times (GxEPD2 with BUSY = -1).\n"
           "R3 pulls EPD_RST (D2) high, R7 pulls EPD_CS (D0) high.\n"
           "The FPC folds 180 deg under the panel at the -X end and drops into J6:\n"
           "check the contact side against the connector before ordering", 195.58, 177.8)

    # ---- J9 FPC connector for the M5Stamp UWB F (QM33120W) module, 0.5 mm 12P
    s.place("Connector_Generic:Conn_01x12", "J9", "Stamp_UWB_F", 299.72, 78.74,
            fp="Connector_FFC-FPC:Hirose_FH12-12S-0.5SH_1x12-1MP_P0.50mm_Horizontal")
    j9 = {"1": "+3V3", "2": "+3V3", "3": "NC", "4": "UWB_IRQ", "5": "GND", "6": "NC", "7": "GND",
          "8": "UWB_MISO", "9": "UWB_MOSI", "10": "UWB_CS", "11": "GND", "12": "UWB_SCK"}
    for n, net in j9.items():
        if n == "2":   # pin 2 joins pin 1's stub: one +3V3 symbol for both
            x1, y1, dx1, dy1 = s.pin_pos("J9", "1")
            x2, y2, _, _ = s.pin_pos("J9", "2")
            ex = x1 + dx1 * 10.16
            s.wire(x2, y2, ex, y2)
            s.wire(ex, y2, ex, y1)
            s.junction(ex, y1)
            continue
        s.connect("J9", n, net, stub=10.16 if n == "1" else 5.08)
    s.text("J9: 0.5 mm 12P FPC to the M5Stamp UWB F (module pins: 1-2 3V3, 3 GP7, 4 IRQ,\n5 WAKEUP, 6 RSTn, 7 GND, 8 MISO, 9 MOSI, 10 CSn, 11 GND, 12 CLK).\nWAKEUP tied low, RSTn open (10k pull-up on the module), GP7 unused.\nUse the bundled same-side cable. BEFORE POWER-ON check with a meter that\nJ9 pin 1/2 reach the module's 3V3 and pin 7/11 its GND: a reversed cable kills it.\nModule sits at the USB-C end, antenna over the board cut-out (no copper under it)", 254.0, 124.46)
    s.place("Device:R", "R6", "10k", 345.44, 132.08, fp=FP_R)
    s.connect("R6", "1", "+3V3")
    s.connect("R6", "2", "UWB_CS")
    s.place("Device:C", "C5", "10u", 358.14, 132.08, fp="Capacitor_SMD:C_0805_2012Metric")
    s.connect("C5", "1", "+3V3")
    s.connect("C5", "2", "GND")
    s.place("Device:C", "C6", "100n", 370.84, 132.08, fp=FP_C)
    s.connect("C6", "1", "+3V3")
    s.connect("C6", "2", "GND")
    s.text("R6: CS pull-up (keeps XIAO D9/MISO quiet at boot)\nC5/C6: next to J9 (module wants < 12 mVpp ripple)", 345.44, 147.32)

    # ---- I2C pull-ups + EPD reset pull-up
    for i, (ref, net, val) in enumerate([("R1", "SDA", "4.7k"), ("R2", "SCL", "4.7k"), ("R3", "EPD_RST", "10k")]):
        x = 40.64 + i * 10.16
        s.place("Device:R", ref, val, x, 111.76, fp=FP_R)
        s.connect(ref, "1", "+3V3")
        s.connect(ref, "2", net)

    # ---- Power: battery pads, switch, divider
    s.place("Connector_Generic:Conn_01x02", "J3", "LiPo_200mAh", 30.48, 152.4, fp="pebble:BAT_Pads_SMD")
    s.connect("J3", "1", "VBAT_RAW", stub=5.08)
    s.connect("J3", "2", "GND", stub=5.08)
    s.place("Switch:SW_SPDT", "SW1", "C&K_PCM12", 58.42, 152.4, fp="Button_Switch_SMD:SW_SPDT_PCM12")
    s.connect("SW1", "2", "VBAT_RAW", stub=5.08)
    s.connect("SW1", "1", "VBAT_SW", stub=5.08)
    s.connect("SW1", "3", "NC")
    s.text("J3: solder pads for the LiPo leads (cut off the JST plug).\nLeads come up through the notch in the board edge.\nSW1: top side at the board edge, lever toward the case side wall (pin 3 unused)", 45.72, 139.7)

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

    s.pwr_flag(210.82, 152.4)
    s.wire(210.82, 152.4, 210.82, 157.48)
    s.power("GND", 210.82, 157.48, 0, 1)
    s.text("Heartbeat Pebble v1 watch  -  one main board, nets connect by label name", 25.4, 25.4, size=2.0)
    return s


def write_watch():
    """kicad/watch/: 腕時計型のメイン基板。ライブラリは親フォルダの pebble.kicad_sym / pebble.pretty を共有する"""
    global PROJECT, ROOT_UUID
    saved = PROJECT, ROOT_UUID
    PROJECT, ROOT_UUID = "watch", str(uuid.uuid5(uuid.NAMESPACE_URL, "pebble-watch-root"))
    d = HERE / "watch"
    d.mkdir(exist_ok=True)
    sch = build_watch()
    sch.save(d / "watch.kicad_sch", "Heartbeat Pebble v1 (watch)",
             "XIAO ESP32S3 Plus + Stamp UWB F (FPC) + DRV2605L + 1.54in e-paper (FPC) + MAX30102", paper="A3", rev="v1")
    (d / "sym-lib-table").write_text(
        '(sym_lib_table\n  (lib (name "pebble")(type "KiCad")(uri "${KIPRJMOD}/../pebble.kicad_sym")(options "")(descr "Heartbeat pebble custom symbols"))\n)\n')
    (d / "fp-lib-table").write_text(
        '(fp_lib_table\n  (lib (name "pebble")(type "KiCad")(uri "${KIPRJMOD}/../pebble.pretty")(options "")(descr "Heartbeat pebble custom footprints"))\n)\n')
    pro = {"meta": {"filename": "watch.kicad_pro", "version": 1},
           "sheets": [[ROOT_UUID, ""]], "boards": [], "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []}}
    (d / "watch.kicad_pro").write_text(json.dumps(pro, indent=2))
    PROJECT, ROOT_UUID = saved


def write_uwb():
    global PROJECT, ROOT_UUID
    saved = PROJECT, ROOT_UUID
    PROJECT, ROOT_UUID = "uwb", str(uuid.uuid5(uuid.NAMESPACE_URL, "pebble-uwb-root"))
    d = HERE / "uwb"
    d.mkdir(exist_ok=True)
    sch = build_uwb()
    sch.save(d / "uwb.kicad_sch", "Heartbeat Pebble - UWB board", "DWM3000 daughter board, plugs into main J7/J8")
    pro = {"meta": {"filename": "uwb.kicad_pro", "version": 1},
           "sheets": [[ROOT_UUID, ""]], "boards": [], "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []}}
    (d / "uwb.kicad_pro").write_text(json.dumps(pro, indent=2))
    PROJECT, ROOT_UUID = saved


def write_project():
    sch, custom_sym = build()
    sch.save(HERE / f"{PROJECT}.kicad_sch", "Heartbeat Pebble")
    (HERE / f"{PROJECT}.kicad_sym").write_text(custom_sym)
    fpdir = HERE / f"{PROJECT}.pretty"
    fpdir.mkdir(exist_ok=True)
    (fpdir / "XIAO_ESP32C3_THT.kicad_mod").write_text(xiao_footprint_text())
    (fpdir / "XIAO_ESP32C3_SMD.kicad_mod").write_text(xiao_smd_footprint_text())
    (fpdir / "XIAO_ESP32S3Plus_SMD.kicad_mod").write_text(xiao_s3p_smd_footprint_text())
    (fpdir / "LRA_Pads_SMD.kicad_mod").write_text(lra_pads_footprint_text())
    (fpdir / "BAT_Pads_SMD.kicad_mod").write_text(bat_pads_footprint_text())
    (fpdir / "Wire_Pads_1x05_P2.0mm_SMD.kicad_mod").write_text(wire_pads_footprint_text())
    (HERE / "sym-lib-table").write_text(
        '(sym_lib_table\n  (lib (name "pebble")(type "KiCad")(uri "${KIPRJMOD}/pebble.kicad_sym")(options "")(descr "Heartbeat pebble custom symbols"))\n)\n')
    (HERE / "fp-lib-table").write_text(
        '(fp_lib_table\n  (lib (name "pebble")(type "KiCad")(uri "${KIPRJMOD}/pebble.pretty")(options "")(descr "Heartbeat pebble custom footprints"))\n)\n')
    pro = {"meta": {"filename": f"{PROJECT}.kicad_pro", "version": 1},
           "sheets": [[ROOT_UUID, ""]], "boards": [], "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []}}
    (HERE / f"{PROJECT}.kicad_pro").write_text(json.dumps(pro, indent=2))
    write_uwb()
    write_watch()
    print("written", HERE)


if __name__ == "__main__":
    write_project()
