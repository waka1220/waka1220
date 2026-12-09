"""
心拍共有デバイス「握る石（ペブル）」型 v0 — CadQuery パラメトリックモデル

使い方:
    pip install cadquery
    python pebble.py            # out/ に STEP / STL / GLB を書き出す

寸法は下の PARAMETERS を書き換えるだけで調整できる（単位は mm）。
座標: X = 長手方向, Y = 幅方向, Z = 上（親指側）。Z=0 が底面（手のひら側）。
印刷の向き・材料（PETG）・設定は README.md。
"""
from pathlib import Path
import cadquery as cq

# ============================================================
# PARAMETERS
# ============================================================
L, W, H = 72.0, 56.0, 28.5   # 外形: 長さ, 幅, 高さ（上面に画面とセンサーを並べるため v0 より一回り大きい）
WALL = 2.0                   # 肉厚
SPLIT_Z = 13.0               # 上下シェルの分割高さ
LIP_H, LIP_T, LIP_GAP = 2.5, 1.2, 0.2   # はめ合いリップ: 高さ, 厚み, クリアランス

# 外形プロファイル (z, 断面倍率)  … 下が平たく、上面は画面を置ける平らな台地になった石
PROFILE = [(0.0, 0.70), (2.0, 0.86), (5.0, 0.95), (9.0, 0.995), (14.0, 1.0),
           (19.0, 0.98), (23.0, 0.93), (26.0, 0.87), (28.5, 0.80)]
INNER_TOP_Z = 24.5           # 内側天井の高さ（親指くぼみ部の肉厚を確保）
TOP_FILLET = 2.0             # 上面のふちの丸み

# 上面: USB 側（手前）に親指くぼみ、奥に画面
DIMPLE_X = -15.6             # 親指くぼみの中心
DIMPLE_R, DIMPLE_DEPTH = 30.0, 2.5
# 底面（手のひらに当たる面）: 心拍センサーと LRA。どちらも肌に押し当てる
SENS_X = -14.5               # 心拍センサーと PPG 窓の中心（底面の平らな部分の中）
SENS_FLOOR = 1.2             # センサー直下の床を薄くして肌に近づける（LRA と同じ）
WIN_X, WIN_Y = 7.0, 4.5      # MAX3010x の LED/PD が覗く窓（y 方向, x 方向）

# 0.96" I2C OLED (SSD1306, 128x64) モジュール。寸法は一般的な 4 ピン品。実物を測って更新
DISP_X = 8.0                 # モジュール中心
DISP_PCB = (27.8, 27.3, 1.2) # 基板 (x, y, 厚み)。ピン側を手前（-x）に向ける
DISP_GLASS = (19.3, 26.7, 1.5)        # ガラス (x, y, 厚み)
DISP_GLASS_OFS = 2.5                  # ガラス中心の基板中心からのずれ（奥 +x 方向）
DISP_ACTIVE = (10.9, 21.7)            # 表示エリア (x, y)
DISP_ACTIVE_OFS = 1.5                 # 表示エリア中心のガラス中心からのずれ（+x）
DISP_BACK = 1.2                       # 基板裏の部品の高さ
DISP_SKIN = 1.0                       # ガラスの上に残す天板の厚み

# 部品（実物を測ったら更新する）
XIAO = dict(l=21.0, w=17.8, h=4.5)        # XIAO ESP32C3 + 部品高さ（U.FL 外付けアンテナ）
# USB-C を外から直接挿せるように、石の端を平らにしてポートを面一で出す
X_FLAT = L / 2 - 2.5                       # 端を x = -X_FLAT で平らにカット（全長 -2.5 mm）
END_WALL = 1.6                             # 平らな端面の肉厚
USB_OVERHANG = 0.8                         # XIAO の USB-C が基板端から出ている量（実測して更新）
USB_HOLE = (9.8, 4.0)                      # レセプタクルが通る穴 (幅, 高さ)
USB_CB = (12.6, 7.2, 0.8)                  # プラグ根元が入る外側の座ぐり (幅, 高さ, 深さ)
XIAO_POS = (-X_FLAT + END_WALL + 0.1, 8.0) # (x 開始 = 基板の USB 側の端, z 下面)
# 電源スイッチ C&K PCM12（横向きスライド）はメイン基板の裏、平らな端にはんだ付けし、USB-C の下から端面に出す（線なし）
SW_BODY = (6.7, 2.6, 1.4)                  # 本体 (幅 y, 奥行き x, 高さ z)
SW_ACT = (1.3, 1.55)                       # レバー (幅, 本体からの突き出し)
SW_TRAVEL = 1.5                            # レバーの移動量
SW_X0 = -31.6                              # 本体のレバー側の面 = メイン基板の平らな端
SW_ZC = 7.0 - 0.05 - SW_BODY[2] / 2        # スイッチ中心の高さ（基板の下面のパッドから下がる）
SW_RECESS = (6.0, 2.3, 0.6)                # 爪をかけるための外側のくぼみ (幅, 高さ, 深さ)。USB-C の座ぐりと重ならない高さ
DRV = dict(l=25.8, w=17.8, h=4.6)          # Adafruit DRV2605L Haptic Motor Controller (#2305, STEMMA QT 版)
DRV_POS = (-2.1, 8.0)                      # モーター端子側を +x（LRA 側）に向ける
BATT = dict(l=30.0, w=20.0, h=4.0)         # LiPo 402030 (~250mAh)
# 底面をセンサーに譲ったので、電池は XIAO の上に両面フォームテープで載せる。長辺を y 方向、線は -y の端から出す
BATT_X = (-26.2, -26.2 + BATT["w"])        # x 範囲
FOAM_T = 1.0                               # 電池と XIAO の間の断熱フォーム（独立気泡 PE、両面粘着）。充電 IC の熱を電池に伝えにくくする
BATT_Z0 = XIAO_POS[1] + XIAO["h"] + FOAM_T # XIAO の上面（12.5）+ 断熱フォーム
LRA_D, LRA_H = 10.0, 4.0                   # Vybronics VG1040003D
LRA_X = 16.5
LRA_FLOOR = 1.2                            # LRA 直下の床を薄くして振動を伝える
SENSOR = dict(l=16.0, w=21.0, h=3.2)       # 黒い MAX30102 モジュール（ピンヘッダなし・部品面を下＝肌側に、21 mm 辺を横向き）
                                           # 基板 1.6 + 部品 1.6。実測したら更新
TRAY_Z, TRAY_T = 7.0, 1.0                  # 中板（XIAO と DRV を載せる）

# UWB 子基板（2 段目）: DWM3000 を載せた小基板を、中板（将来のメイン基板）のピンソケットに挿す
UWB_MOD = dict(l=23.0, w=13.0, h=2.9)      # Qorvo DWM3000（DWM1000 とピン互換・同寸）
UWB_ANT = 10.0                             # アンテナ部の長さ（この下は銅箔・部品禁止）
UWB_X0 = 7.5                               # モジュールの -x 端。アンテナを +x（画面側の先端）へ向ける
UWB_STACK = 6.8                            # 中板上面 → 子基板下面（低背ソケット + ヘッダ。実物に合わせて調整）
UWB_PCB_T = 1.0                            # 子基板の厚み
UWB_BOARD = (3.0, UWB_X0 + UWB_MOD["l"] - UWB_ANT, 14.0)   # 子基板 (x 開始, x 終わり, 半幅)。アンテナは基板の外に張り出す
SOCK_Y, SOCK_X0, SOCK_H = 11.5, 5.0, 5.0   # 1x4 ソケット 2 列（y = ±SOCK_Y）, 1 ピン目の x, 本体高さ
UWB_POSTS = [(17.5, 11.5), (17.5, -11.5)]  # 子基板を M2 ねじで留める支柱（振動対策）

OUT = Path(__file__).parent / "out"

# ============================================================
# helpers
# ============================================================
def scale_at(z):
    """PROFILE を線形補間して z における断面倍率を返す"""
    for (z0, s0), (z1, s1) in zip(PROFILE, PROFILE[1:]):
        if z0 <= z <= z1:
            return s0 + (s1 - s0) * (z - z0) / (z1 - z0)
    raise ValueError(z)


def loft(sections):
    """[(z, a, b), ...] の楕円断面を滑らかにロフトしたソリッド"""
    wp = None
    for i, (z, a, b) in enumerate(sections):
        if wp is None:
            wp = cq.Workplane("XY").workplane(offset=z).ellipse(a, b)
        else:
            wp = wp.workplane(offset=z - sections[i - 1][0]).ellipse(a, b)
    return wp.loft(ruled=False, combine=True)


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def inner_ab(z, extra=0.0):
    s = scale_at(z)
    return L / 2 * s - WALL - extra, W / 2 * s - WALL - extra


# ============================================================
# body
# ============================================================
outer = loft([(z, L / 2 * s, W / 2 * s) for z, s in PROFILE])
try:
    outer = outer.faces(">Z").edges().fillet(TOP_FILLET)
except Exception as e:  # noqa: BLE001
    print("top fillet skipped:", e)

inner_z = [WALL, 5.0, 9.0, 13.0, 18.0, 21.0, INNER_TOP_Z]
inner = loft([(z, *inner_ab(z)) for z in inner_z])

big = 200
outer = outer.intersect(box(-X_FLAT, big, -big, big, -big, big))
inner = inner.intersect(box(-X_FLAT + END_WALL, big, -big, big, -big, big))
shell = outer.cut(inner)

# XIAO の角が曲面の内壁に当たらないよう、XIAO の周りだけ内側を削る
xiao_pocket = box(-X_FLAT + END_WALL, XIAO_POS[0] + 8.0, -XIAO["w"] / 2 - 0.3, XIAO["w"] / 2 + 0.3,
                  TRAY_Z, XIAO_POS[1] + XIAO["h"] + 0.3)
shell = shell.cut(xiao_pocket)

# 親指くぼみ（球で削る）
dimple = cq.Workplane("XY").sphere(DIMPLE_R).translate((DIMPLE_X, 0, H - DIMPLE_DEPTH + DIMPLE_R))
shell = shell.cut(dimple)

# PPG 窓（底面）
shell = shell.cut(box(SENS_X - WIN_Y / 2, SENS_X + WIN_Y / 2, -WIN_X / 2, WIN_X / 2, -1, SENS_FLOOR + 0.5)
                  .edges("|Z").fillet(1.0))

# 画面: 内側からモジュールの逃げを掘り、天板を DISP_SKIN だけ残して表示エリアの窓を開ける
g_top = H - DISP_SKIN                        # ガラス上面
g_cx = DISP_X + DISP_GLASS_OFS
a_cx = g_cx + DISP_ACTIVE_OFS
disp_pocket = (box(DISP_X - DISP_PCB[0] / 2 - 0.3, DISP_X + DISP_PCB[0] / 2 + 0.3, -DISP_PCB[1] / 2 - 0.3, DISP_PCB[1] / 2 + 0.3,
                   INNER_TOP_Z - 6, g_top - DISP_GLASS[2])
               .union(box(g_cx - DISP_GLASS[0] / 2 - 0.2, g_cx + DISP_GLASS[0] / 2 + 0.2, -DISP_GLASS[1] / 2 - 0.2, DISP_GLASS[1] / 2 + 0.2,
                          g_top - DISP_GLASS[2] - 0.1, g_top)))
disp_win = (box(a_cx - DISP_ACTIVE[0] / 2 - 0.6, a_cx + DISP_ACTIVE[0] / 2 + 0.6, -DISP_ACTIVE[1] / 2 - 0.6, DISP_ACTIVE[1] / 2 + 0.6,
                g_top - 0.5, H + 1).edges("|Z").fillet(1.0))
shell = shell.cut(disp_pocket).cut(disp_win)

# 画面の押さえ枠（別パーツ）: コの字の枠で OLED 基板のふちを下から押し上げ、ガラスを天板の裏に当てる。
# 枠の耳を M2 ×6 のタッピングねじ 2 本で天井に留める。モジュールの取付穴は使わない（穴位置が品によって違うため）
DISP_PCB_BOT = g_top - DISP_GLASS[2] - DISP_PCB[2]    # OLED 基板の下面
DH_LIP, DH_T = 1.2, 1.2                               # 枠が基板にかかる幅, 枠の厚み
DH_SCREWS = [(DISP_X, 16.8), (DISP_X, -16.8)]          # 押さえ枠のねじ位置（天井に下穴）
dx0, dx1 = DISP_X - DISP_PCB[0] / 2, DISP_X + DISP_PCB[0] / 2
dy = DISP_PCB[1] / 2
DH_Z0 = min(DISP_PCB_BOT - DH_T, INNER_TOP_Z - 1.4)   # 枠の下面。ふちと耳の下面をそろえて、この面をベッドに置いて印刷できるようにする
disp_holder = (box(dx0 + 3.5, dx1 + 0.1, dy - DH_LIP, dy + 0.1, DH_Z0, DISP_PCB_BOT)        # +y のふち
               .union(box(dx0 + 3.5, dx1 + 0.1, -dy - 0.1, -dy + DH_LIP, DH_Z0, DISP_PCB_BOT))  # -y のふち
               .union(box(dx1 - DH_LIP, dx1 + 0.1, -dy - 0.1, dy + 0.1, DH_Z0, DISP_PCB_BOT)))   # +x のふち（ピン側は開ける）
for sx, sy in DH_SCREWS:                               # 耳（天井に沿わせる）
    ear = box(sx - 4.0, sx + 4.0, *(sorted([sy + (2.7 if sy > 0 else -2.7), (dy - DH_LIP) * (1 if sy > 0 else -1)])),
              DH_Z0, INNER_TOP_Z)
    disp_holder = disp_holder.union(ear)
disp_holder = disp_holder.cut(cq.Workplane("XY").pushPoints(DH_SCREWS).circle(1.15).extrude(10).translate((0, 0, INNER_TOP_Z - 5)))
# 天井側の下穴（φ1.6、深さ 3 mm。天板は 4 mm あるので外まで抜けない）
shell = shell.cut(cq.Workplane("XY").pushPoints(DH_SCREWS).circle(0.8).extrude(3.0 + 0.5).translate((0, 0, INNER_TOP_Z - 0.5)))

# USB-C 開口（平らな端面に、レセプタクル用の穴 + プラグ根元用の座ぐり）
usb_zc = XIAO_POS[1] + 1.0 + 1.6        # PCB 下面 + 板厚 + コネクタ中心
usb_hole = (box(-X_FLAT - 1, -X_FLAT + END_WALL + 0.5, -USB_HOLE[0] / 2, USB_HOLE[0] / 2,
                usb_zc - USB_HOLE[1] / 2, usb_zc + USB_HOLE[1] / 2).edges("|X").fillet(1.5))
usb_cb = (box(-X_FLAT - 1, -X_FLAT + USB_CB[2], -USB_CB[0] / 2, USB_CB[0] / 2,
              usb_zc - USB_CB[1] / 2, usb_zc + USB_CB[1] / 2).edges("|X").fillet(2.5))
shell = shell.cut(usb_hole).cut(usb_cb)

# 電源スイッチのスロット + 爪用のくぼみ
sw_slot_w = SW_ACT[0] + SW_TRAVEL + 0.6
sw_slot = box(-X_FLAT - 1, -X_FLAT + END_WALL + 0.5, -sw_slot_w / 2, sw_slot_w / 2,
              SW_ZC - 0.65, SW_ZC + 0.65)
sw_rec = (box(-X_FLAT - 1, -X_FLAT + SW_RECESS[2], -SW_RECESS[0] / 2, SW_RECESS[0] / 2,
              SW_ZC + 0.6 - SW_RECESS[1], SW_ZC + 0.6).edges("|X").fillet(0.9))
shell = shell.cut(sw_slot).cut(sw_rec)

# 分割
bottom = shell.intersect(box(-big, big, -big, big, -1, SPLIT_Z))
top = shell.cut(box(-big, big, -big, big, -1, SPLIT_Z))

# --- 下シェル: はめ合いリップ
a0, b0 = inner_ab(SPLIT_Z + LIP_H, LIP_GAP)
lip = (cq.Workplane("XY").workplane(offset=SPLIT_Z - 0.5)
       .ellipse(a0, b0).ellipse(a0 - LIP_T, b0 - LIP_T).extrude(LIP_H + 0.5))
lip = lip.intersect(box(-X_FLAT + END_WALL + LIP_GAP, big, -big, big, -big, big))
# 電池の -x 側の角がリップにかかるので、そこだけリップを 0.3 mm 逃がす（+x 側は画面用ピンソケット J6 との間隔 0.5 mm）
lip = lip.cut(box(BATT_X[0] - 0.3, BATT_X[1] + 0.3, -BATT["l"] / 2 - 0.3, BATT["l"] / 2 + 0.3, SPLIT_Z - 1, SPLIT_Z + LIP_H + 1))
bottom = bottom.union(lip)

# --- 下シェル: LRA ポケット（床を薄く + 位置決めリング）
pocket_cut = (cq.Workplane("XY").workplane(offset=LRA_FLOOR)
              .center(LRA_X, 0).circle(LRA_D / 2 + 0.2).extrude(WALL))
ring = (cq.Workplane("XY").workplane(offset=WALL - 0.5).center(LRA_X, 0)
        .circle(LRA_D / 2 + 1.4).circle(LRA_D / 2 + 0.2).extrude(2.5))
bottom = bottom.cut(pocket_cut).union(ring)

# --- 下シェル: 心拍センサーのポケット（床を薄く + 位置決め枠）。部品面を下にして窓に押し当てる
sens_cut = box(SENS_X - SENSOR["l"] / 2 - 0.2, SENS_X + SENSOR["l"] / 2 + 0.2, -SENSOR["w"] / 2 - 0.2, SENSOR["w"] / 2 + 0.2,
               SENS_FLOOR, WALL + 0.1)
sens_fr = (cq.Workplane("XY").workplane(offset=WALL - 0.5).center(SENS_X, 0)
           .rect(SENSOR["l"] + 2.4, SENSOR["w"] + 2.4).rect(SENSOR["l"] + 0.4, SENSOR["w"] + 0.4).extrude(2.3))
bottom = bottom.cut(sens_cut).union(sens_fr)

# --- 下シェル: メイン基板を受けるボス。M2×6 タッピングねじで上から留める（下穴 φ1.6、深さ 4.5）
post_pts = [(-10, 13.5), (-10, -13.5), (8, 16.5), (8, -16.5)]   # メイン基板の M2 穴と同じ位置
POST_R, POST_PILOT, POST_PILOT_DEPTH = 2.5, 1.6, 4.5
for px, py in post_pts:
    bottom = bottom.union(cq.Workplane("XY").workplane(offset=WALL - 0.5)
                          .center(px, py).circle(POST_R).extrude(TRAY_Z - WALL + 0.5))
    bottom = bottom.cut(cq.Workplane("XY").workplane(offset=TRAY_Z - POST_PILOT_DEPTH)
                        .center(px, py).circle(POST_PILOT / 2).extrude(POST_PILOT_DEPTH + 0.1))

# ============================================================
# 中板（別パーツ）
# ============================================================
ta, tb = inner_ab(TRAY_Z, 0.4)
tray = (cq.Workplane("XY").workplane(offset=TRAY_Z).ellipse(ta, tb).extrude(TRAY_T))
tray = tray.intersect(box(-X_FLAT + END_WALL + 0.3, big, -big, big, -big, big))
# ケーブルを挿す力を受け止めるストッパー（XIAO の後ろ端）
xe = XIAO_POS[0] + XIAO["l"]
tray = tray.union(box(xe + 0.2, xe + 1.8, -6, 6, TRAY_Z + TRAY_T - 0.1, TRAY_Z + TRAY_T + 2.5))
# 配線用スロット
tray = tray.cut(box(-6, -3, -6, 6, TRAY_Z - 1, TRAY_Z + 3))
tray = tray.cut(box(11, 15, -7, 7, TRAY_Z - 1, TRAY_Z + 3))
# UWB 子基板の支柱（M2 タッピング用の下穴つき）
tray_top = TRAY_Z + TRAY_T
uwb_z0 = tray_top + UWB_STACK              # 子基板下面
for px, py in UWB_POSTS:
    tray = tray.union(cq.Workplane("XY").workplane(offset=tray_top - 0.1).center(px, py)
                      .circle(2.25).circle(0.8).extrude(UWB_STACK + 0.1))

# ============================================================
# 部品のダミー（干渉チェック・見た目用）
# ============================================================
xz = XIAO_POS[1]
parts = {
    "xiao":    box(XIAO_POS[0], XIAO_POS[0] + XIAO["l"], -XIAO["w"] / 2, XIAO["w"] / 2, xz, xz + XIAO["h"])
               .union(box(XIAO_POS[0] - USB_OVERHANG, XIAO_POS[0] + 7.5, -4.5, 4.5, xz + 1.0, xz + 1.0 + 3.2)),
    "drv2605": box(DRV_POS[0], DRV_POS[0] + DRV["l"], -DRV["w"] / 2, DRV["w"] / 2, DRV_POS[1], DRV_POS[1] + DRV["h"]),
    "battery": box(BATT_X[0], BATT_X[1], -BATT["l"] / 2, BATT["l"] / 2, BATT_Z0, BATT_Z0 + BATT["h"]),
    "foam":    box(BATT_X[0], XIAO_POS[0] + XIAO["l"], -XIAO["w"] / 2 + 0.4, XIAO["w"] / 2 - 0.4, BATT_Z0 - FOAM_T, BATT_Z0),
    "lra":     cq.Workplane("XY").workplane(offset=LRA_FLOOR).center(LRA_X, 0).circle(LRA_D / 2).extrude(LRA_H),
    "switch":  box(SW_X0, SW_X0 + SW_BODY[1], -SW_BODY[0] / 2, SW_BODY[0] / 2,
                   SW_ZC - SW_BODY[2] / 2, SW_ZC + SW_BODY[2] / 2)
               .union(box(SW_X0 - SW_ACT[1], SW_X0 + 0.01, -SW_ACT[0] / 2 - SW_TRAVEL / 2,
                          SW_ACT[0] / 2 - SW_TRAVEL / 2, SW_ZC - 0.5, SW_ZC + 0.5)),
    "display": box(dx0, dx1, -dy, dy, DISP_PCB_BOT, g_top - DISP_GLASS[2])                           # 基板
               .union(box(dx0 + 3.0, dx1 - 1.6, -dy + 1.6, dy - 1.6, DISP_PCB_BOT - DISP_BACK, DISP_PCB_BOT))  # 裏の部品（ふちとピン列の下は空いている）
               .union(box(g_cx - DISP_GLASS[0] / 2, g_cx + DISP_GLASS[0] / 2, -DISP_GLASS[1] / 2, DISP_GLASS[1] / 2,
                          g_top - DISP_GLASS[2], g_top - 0.01)),
    "uwb_sockets": (box(SOCK_X0 - 1.27, SOCK_X0 + 3 * 2.54 + 1.27, SOCK_Y - 1.25, SOCK_Y + 1.25, tray_top, tray_top + SOCK_H)
                    .union(box(SOCK_X0 - 1.27, SOCK_X0 + 3 * 2.54 + 1.27, -SOCK_Y - 1.25, -SOCK_Y + 1.25, tray_top, tray_top + SOCK_H))),
    "uwb_board": (box(UWB_BOARD[0], UWB_BOARD[1], -UWB_BOARD[2], UWB_BOARD[2], uwb_z0, uwb_z0 + UWB_PCB_T)
                  .cut(cq.Workplane("XY").pushPoints(UWB_POSTS).circle(1.1).extrude(50).translate((0, 0, uwb_z0 - 1)))
                  .union(box(SOCK_X0 - 1.27, SOCK_X0 + 3 * 2.54 + 1.27, SOCK_Y - 1.25, SOCK_Y + 1.25, tray_top + SOCK_H, uwb_z0))
                  .union(box(SOCK_X0 - 1.27, SOCK_X0 + 3 * 2.54 + 1.27, -SOCK_Y - 1.25, -SOCK_Y + 1.25, tray_top + SOCK_H, uwb_z0))),
    "uwb":     box(UWB_X0, UWB_X0 + UWB_MOD["l"] - UWB_ANT, -UWB_MOD["w"] / 2, UWB_MOD["w"] / 2,
                   uwb_z0 + UWB_PCB_T, uwb_z0 + UWB_PCB_T + UWB_MOD["h"]),
    "uwb_antenna": box(UWB_X0 + UWB_MOD["l"] - UWB_ANT, UWB_X0 + UWB_MOD["l"], -UWB_MOD["w"] / 2, UWB_MOD["w"] / 2,
                       uwb_z0 + UWB_PCB_T, uwb_z0 + UWB_PCB_T + UWB_MOD["h"]),
    "sensor":  box(SENS_X - SENSOR["l"] / 2, SENS_X + SENSOR["l"] / 2, -SENSOR["w"] / 2, SENSOR["w"] / 2,
                   SENS_FLOOR, SENS_FLOOR + SENSOR["h"]),
}

printed = {"shell_top": top, "shell_bottom": bottom, "tray": tray, "disp_holder": disp_holder}


def check_interference():
    print("== 干渉チェック (mm^3, 0 なら OK) ==")
    ok = True
    for pn, p in parts.items():
        for sn, s in printed.items():
            v = p.intersect(s).val().Volume() if p.intersect(s).solids().size() else 0.0
            if v > 0.01:
                ok = False
                print(f"  NG  {pn:8s} x {sn:12s}: {v:.2f}")
    for i, (an, a) in enumerate(parts.items()):
        for bn, b in list(parts.items())[i + 1:]:
            r = a.intersect(b)
            v = r.val().Volume() if r.solids().size() else 0.0
            if v > 0.01:
                ok = False
                print(f"  NG  {an:8s} x {bn:12s}: {v:.2f}")
    # クリアランス確認（UWB 子基板まわり）
    def gap(a, b):
        return parts[a].val().distance(b.val() if hasattr(b, "val") else b)
    for a, b in [("uwb_board", "drv2605"), ("uwb", "display"), ("uwb_antenna", "display"), ("uwb_antenna", "lra")]:
        print(f"  gap {a} - {b}: {gap(a, parts[b]):.2f} mm")
    for sn in ("shell_top", "shell_bottom"):
        print(f"  gap uwb_antenna - {sn}: {gap('uwb_antenna', printed[sn]):.2f} mm")
    print("  all clear" if ok else "  ↑ 要修正")
    return ok


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    check_interference()
    colors = {"shell_top": (0.93, 0.80, 0.74), "shell_bottom": (0.86, 0.68, 0.62), "tray": (0.75, 0.75, 0.72),
              "xiao": (0.15, 0.45, 0.30), "drv2605": (0.20, 0.30, 0.65), "battery": (0.80, 0.80, 0.82), "foam": (0.96, 0.88, 0.45),
              "lra": (0.85, 0.65, 0.15), "sensor": (0.45, 0.20, 0.55), "switch": (0.20, 0.20, 0.22), "display": (0.10, 0.12, 0.16),
              "uwb_sockets": (0.12, 0.12, 0.12), "uwb_board": (0.10, 0.40, 0.25), "uwb": (0.72, 0.74, 0.78),
              "uwb_antenna": (0.90, 0.35, 0.30), "disp_holder": (0.70, 0.71, 0.76)}
    asm = cq.Assembly()
    for name, obj in {**printed, **parts}.items():
        asm.add(obj, name=name, color=cq.Color(*colors[name]))
    for name, obj in printed.items():
        cq.exporters.export(obj, str(OUT / f"{name}.stl"), tolerance=0.05, angularTolerance=0.15)
        cq.exporters.export(obj, str(OUT / f"{name}.step"))
    asm.save(str(OUT / "assembly.step"))
    asm.save(str(OUT / "assembly.glb"))
    for name, obj in printed.items():
        bb = obj.val().BoundingBox()
        print(f"{name:12s} {bb.xlen:5.1f} x {bb.ylen:5.1f} x {bb.zlen:5.1f} mm  vol {obj.val().Volume()/1000:.1f} cm3")
    print("exported ->", OUT)
