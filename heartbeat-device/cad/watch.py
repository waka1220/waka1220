"""
心拍ペブル — 腕時計型 v1 — CadQuery パラメトリックモデル

    python watch.py            # out/ に STEP / STL / GLB を書き出す

座標: X = バンドの方向（12 時 ↔ 6 時）, Y = 腕に沿う方向（USB-C は +X の端面）, Z = 上（画面側）。
Z = 0 が裏ぶたの面（手首側）。センサーの台座だけ Z < 0 に出っ張る。
石型（pebble.py）からの変更:
  - Apple Watch バンド（44/45/49 mm 用）をはめるスライド溝を、ケースの両端に直接開ける
  - 心拍センサーのチップを裏の台座の面と同じ高さまで出して、肌に直接当てる
  - 画面（OLED）はガラスの長辺を腕の方向（Y）に向けて、横長に見える向き
  - 電池は裏ぶたの上（メイン基板の下）、XIAO と UWB モジュール（M5Stamp UWB F）はメイン基板の上。電池は -Y 側の列、センサーと LRA は +Y 側の列。
    UWB モジュールは基板に寝かせて FPC ケーブルでつなぎ、アンテナの辺を +X（USB 側）の角の切り欠きの上へ
  - 画面は I2C キャラクタ液晶（スイッチサイエンス SSCI-014052、AQM0802A 8 文字×2 行）。液晶の長辺を腕の方向（Y）へ
  - USB-C は +X の端面（バンドの溝の上）。上下の分割はほぼ真ん中
寸法のうち「要実測」は手元の実物を測って書き換える。
"""
import math
from pathlib import Path
import cadquery as cq

# ============================================================
# PARAMETERS
# ============================================================
OUT_X = 45.6                              # バンド方向の長さ（両端はバンドの溝のため平らに切る）
# 上から見た形: 超楕円 |x/A|^N + |y/B|^N = 1。バンドを止めない側（±Y の側面）は弧を描いてふくらむ
SE_A, SE_B, SE_N = 30.0, 25.3, 2.5
# 横から見た形: 高さごとの倍率 (z, X 方向, Y 方向)。±Y の側面は真ん中をふくらませ、上へ向かって大きくすぼめる。
# 裏の近くは心拍センサーのポケットが角まで来るのですぼめられない
H = 19.3                                  # 裏ぶたの面 → 上面（液晶の基板 1.6 + 液晶 1.8 が入るように 19.0 から 0.3 上げた）
PROFILE = [(0.0, 0.94, 0.985), (0.8, 0.975, 0.99), (2.0, 0.995, 1.0), (4.5, 1.01, 1.025), (9.0, 1.015, 1.04),
           (13.0, 1.01, 1.025), (H - 2.5, 0.99, 0.99), (H - 1.5, 0.96, 0.95), (H - 0.7, 0.92, 0.9), (H, 0.87, 0.84)]
OUT_Y = 2 * SE_B * max(p[2] for p in PROFILE)
IN_X, IN_Y, IN_R = 36.0, 42.0, 2.5        # 内側の空間
FLOOR = 1.6                               # 裏ぶたの厚み
INNER_TOP_Z = 16.9                        # 天井の高さ（= 液晶の基板の上面）
SPLIT_Z = 9.4                             # 上下の分割高さ（ほぼ真ん中。USB-C の穴は上下にまたがる）
LIP_H, LIP_T, LIP_GAP = 1.8, 1.2, 0.2     # はめ合いリップ

# --- Apple Watch バンドのスライド溝（44/45/49 mm 用のバンド）。断面は T 字。要実測（試し刷り用の小片も出力する）
SLOT_ZC = 3.8                             # 溝の中心の高さ（裏に近づけて、バンドが手首の近くから出るように）
SLOT_NECK = (1.0, 3.2)                    # 入口 (奥行き x, 高さ z)。試し刷りで 3.0 は少しきつかったので 0.2 広げた
SLOT_IN = (2.4, 4.4)                      # 中の広い部分 (奥行き x, 高さ z)
SLOT_DETENT = (1.8, 0.8)                  # バンドのロックピンが落ちる穴 (直径, 深さ)。溝の奥の真ん中
SLOT_LEN = 28.0                           # バンドが収まる溝の長さ（試し刷り片で合った長さ）。-Y の側面から差し込み、+Y 側は y = SLOT_LEN/2 で止まる
END_WALL = OUT_X / 2 - IN_X / 2           # 両端の壁の厚み（溝 3.4 + 奥の壁 1.4）

# --- メイン基板（KiCad で外形を作り直す）
MB_Z0, MB_T = 6.8, 1.0
MB_TOP = MB_Z0 + MB_T
POSTS = [(-7.6, 1.5), (13.0, 1.2)]        # M2 ねじの支柱（電池の列とセンサーの列の間）。+X 側は UWB モジュールのそばなので樹脂ねじ
WIRE_NOTCH = (-15.5, -12.6, -8.6)         # 電池の線を通す基板の切り欠き（x, y0, y1）と、そこだけ受けを切る
ANT_NOTCH = (13.6, 6.69)                  # UWB アンテナの下の基板の切り欠き（ここから +X・+Y の角は基板なし。kicad/gen_pcb.py と同じ）
POST_R, POST_PILOT, POST_PILOT_DEPTH = 1.6, 1.6, 4.5

# --- 裏ぶたの上（メイン基板の下）: +Y 側に電池、-Y 側に心拍センサーと LRA
BATT = dict(l=30.0, w=20.0, h=4.0)        # LiPo 402030（200 mAh 前後）。長辺を X 方向。厚さ 5 mm まで入る
BATT_Y0 = -20.6                           # 電池の -Y 端（電池は -Y 側の列）
FOAM_T = 1.0                              # 電池の上の断熱フォーム（5 mm 厚の電池なら外す）
SENSOR = dict(l=21.0, w=16.0)             # MAX30102 黒基板 (x, y)。要実測
SENS_PCB_T = 1.6
SENS_CHIP = (5.6, 3.3, 1.55)              # MAX30102 本体 (x, y, 高さ)。基板の裏（肌側）の真ん中にあるとして置く。要実測
SENS_PARTS_H = 0.75                       # 基板の裏の、チップ以外の部品の高さ（要実測）
SENS_C = (-5.7, 12.2)                     # センサー基板の中心（センサーと LRA は +Y 側の列）
SENS_ROW_Y = 19.1                         # センサーのピン列（7 本、2.54 mm）の Y。センサーの +Y のふちから 1.1 mm。要実測
SENS_SOCK_H = 3.0                         # 基板の裏の丸ピン IC ソケット（1 列 7 ピン）の高さ。要実測
PAD_H = 0.8                               # 裏の台座の出っ張り（肌に押し当てて外の光を遮る）
PAD_FLOOR = 0.7                           # 台座の部分の床の厚み
LRA_D, LRA_H, LRA_FLOOR = 10.0, 4.0, 1.0
LRA_C = (10.9, 12.2)

# --- メイン基板の上
XIAO = dict(l=21.0, w=17.8, h=4.5)        # 長辺を X、USB-C を +X の端面（バンドの溝の上）へ
XIAO_X1 = IN_X / 2 - 0.1                  # USB-C 側の基板の端
XIAO_CY = -10.1                           # 内側の角の丸みに当たらない位置
USB_OVERHANG = 0.8
USB_HOLE = (9.8, 4.0)
USB_CB = (12.6, 6.8)                      # プラグ根元が入る座ぐり (幅, 高さ)。下の溝との間に 1 mm 残す
# M5Stamp UWB F（QM33120W、ch9）: 12.02 (アンテナの辺) × 11.53 × 基板 0.62 + シールド 1.0。裏の FPC コネクタ（0.5 mm 12P）で 2.8 mm
UWB = dict(l=11.53, w=12.02, pcb=0.62, can=1.0, conn=1.18)
UWB_ANT = 3.7                             # アンテナ部（アンテナの辺から。シールドなし）
UWB_X1, UWB_Y0 = 17.6, 6.99               # アンテナの辺（+X）, -Y 端。kicad/gen_pcb.py の W_UWB と同じ
UWB_X0, UWB_Y1 = UWB_X1 - UWB["l"], UWB_Y0 + UWB["w"]
UWB_Z0 = MB_TOP + UWB["conn"]             # モジュールの基板の下面（裏のコネクタで基板の上に立つ。すき間は両面テープ）
J9 = dict(x0=-15.85, x1=-10.15, y0=7.7, y1=16.9, h=2.0)   # UWB 用 FPC コネクタ（Hirose FH12、口は +X）
FPC_W = 6.5                               # 0.5 mm 12P の FPC ケーブルの幅
J6_H = 5.0                                # 画面用の低背ピンソケット（1x5, 2.54 mm）
J3 = dict(x=-13.8, y=-10.6, l=2.0, w=4.6, h=0.6)  # 電池の線のはんだ付けパッド（コネクタは使わない。はんだの盛りまで）
SW_BODY = (6.7, 2.6, 1.4)                 # 電源スイッチ PCM12 (幅 x, 奥行き y, 高さ z)。メイン基板の上、-Y の壁ぎわ
SW_ACT, SW_TRAVEL = (1.3, 1.55), 1.5
SW_X = -11.0                              # 電源スイッチは -Y の側面（センサーのソケットと反対側）
SW_RECESS = (9.0, 4.0)                    # 指先でレバーに届くくぼみ (幅, 高さ)。奥は壁の内側 0.5 mm まで

# --- 画面: I2C キャラクタ液晶ボード（スイッチサイエンス SSCI-014052 = 秋月 AQM0802A-RN-GBW 8 文字×2 行 + ピッチ変換基板）
# 液晶の長辺が Y = 腕の方向で横長に見える。ピン列（XRST VDD GND SDA SCL、2.54 mm）は -X 側
DISP_PCB = (26.0, 30.0, 1.6)              # 変換基板 (x, y, 厚み)。要実測（写真からの見積もり）
DISP_GLASS = (19.5, 30.0, 1.8)            # 液晶 AQM0802A の外形 (x, y, 厚み)。表示部 27.0 × 10.5
DISP_GLASS_OFS = (DISP_PCB[0] - DISP_GLASS[0]) / 2   # 液晶はピンと反対の +X のふちにそろえて載っている（要実測）
DISP_BACK = 0.3                           # 基板裏の部品の高さ（変換基板の裏は部品なし。はんだの盛りだけ）
DISP_PINS = 5
DISP_HDR = 2.5                            # ピンヘッダの樹脂の厚み（基板の下）
DISP_Y = 0.0
DISP_RECESS = 0.6                         # 液晶の上面を外の面から下げる深さ
DH_LIP, DH_T = 1.2, 1.2                   # 押さえ枠
DH_SCREWS = [(-6.0, -17.2), (-6.0, 17.2), (15.8, 0.0)]    # 押さえ枠のねじ（M2×4）
DH_CB = (4.4, 1.2)                        # 耳の下からのねじ頭の座ぐり (直径, 深さ)。天井が 2.4 mm なので M2×4 が 2.0 mm だけ入るように

OUT = Path(__file__).parent / "out"


# ============================================================
# helpers
# ============================================================
def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def rrect(lx, ly, r, z0, z1, cx=0.0, cy=0.0, grow=0.0):
    return (cq.Workplane("XY").workplane(offset=z0).center(cx, cy)
            .rect(lx + 2 * grow, ly + 2 * grow).extrude(z1 - z0).edges("|Z").fillet(max(r + grow, 0.2)))


big = 200

# ============================================================
# 外形と内側
# ============================================================
def se_wire(A, B, z, n_pts=96):
    """超楕円の断面（スプライン）"""
    import math
    pts = []
    for i in range(n_pts):
        t = 2 * math.pi * i / n_pts
        c, si = math.cos(t), math.sin(t)
        pts.append((A * math.copysign(abs(c) ** (2 / SE_N), c), B * math.copysign(abs(si) ** (2 / SE_N), si)))
    e = cq.Edge.makeSpline([cq.Vector(x, y, z) for x, y in pts], periodic=True)
    return cq.Wire.assembleEdges([e])


outer = cq.Workplane("XY").add(cq.Solid.makeLoft([se_wire(SE_A * kx, SE_B * ky, z) for z, kx, ky in PROFILE], False))
X_END = OUT_X / 2
outer = outer.intersect(box(-X_END, X_END, -big, big, -big, big))
# 裏の台座（センサーの下）
PAD = (SENSOR["l"] + 2.6, SENSOR["w"] + 2.6)
pad = rrect(*PAD, 4.0, -PAD_H, 0.6, *SENS_C).faces("<Z").edges().chamfer(0.5)
outer = outer.union(pad)

inner = rrect(IN_X, IN_Y, IN_R, FLOOR, INNER_TOP_Z)
shell = outer.cut(inner)

# ============================================================
# 画面: ガラス全体の窓。基板の上面を天井に当てる
# ============================================================
DISP_PCB_BOT = INNER_TOP_Z - DISP_PCB[2]
g_top = H - DISP_RECESS
g_cx, g_cy = DISP_GLASS_OFS, DISP_Y
assert abs(DISP_PCB_BOT + DISP_PCB[2] + DISP_GLASS[2] - g_top) < 1e-6, "ガラスの高さが合わない"
disp_win = (box(g_cx - DISP_GLASS[0] / 2 - 0.2, g_cx + DISP_GLASS[0] / 2 + 0.2, g_cy - DISP_GLASS[1] / 2 - 0.2, g_cy + DISP_GLASS[1] / 2 + 0.2,
                INNER_TOP_Z - 0.1, H + 1).edges("|Z").fillet(0.5))
shell = shell.cut(disp_win)
# 押さえ枠の下穴（φ1.6、深さ 2.0。天板は 2.4 mm）
shell = shell.cut(cq.Workplane("XY").pushPoints(DH_SCREWS).circle(0.8).extrude(2.0 + 0.5).translate((0, 0, INNER_TOP_Z - 0.5)))
assert H - INNER_TOP_Z - 2.0 >= 0.39, "押さえ枠の下穴が天板を突き抜ける"

# ============================================================
# USB-C（+X の端面、バンドの溝の上）と電源スイッチ（-Y の側面）
# ============================================================
usb_zc = MB_TOP + 1.0 + 1.6
usb_hole = box(IN_X / 2 - 0.5, OUT_X / 2 + 1, XIAO_CY - USB_HOLE[0] / 2, XIAO_CY + USB_HOLE[0] / 2,
               usb_zc - USB_HOLE[1] / 2, usb_zc + USB_HOLE[1] / 2).edges("|X").fillet(1.5)
usb_cb = box(IN_X / 2 + 0.8, OUT_X / 2 + 3, XIAO_CY - USB_CB[0] / 2, XIAO_CY + USB_CB[0] / 2,   # 座ぐりはレセプタクルの手前まで
             usb_zc - USB_CB[1] / 2, usb_zc + USB_CB[1] / 2).edges("|X").fillet(2.5)
shell = shell.cut(usb_hole).cut(usb_cb)

SW_ZC = MB_TOP + SW_BODY[2] / 2
SW_Y1 = -(IN_Y / 2 - 0.85)                # 本体のレバー側の面（-Y 側。基板のパッドが基板の端から 0.3 mm 内側に入る位置）
sw_slot_w = SW_ACT[0] + SW_TRAVEL + 0.6
# レバーの通る溝は分割面まで開けておく（基板を上から入れられるように）。上はふたがふさぐ
shell = shell.cut(box(SW_X - sw_slot_w / 2, SW_X + sw_slot_w / 2, -OUT_Y / 2 - 1, -IN_Y / 2 + 0.5, SW_ZC - 0.65, SPLIT_Z))
shell = shell.cut(box(SW_X - SW_RECESS[0] / 2, SW_X + SW_RECESS[0] / 2, -OUT_Y / 2 - 3, -IN_Y / 2 - 0.5,
                      SW_ZC - SW_RECESS[1] / 2, SW_ZC + SW_RECESS[1] / 2).edges("|Y").fillet(1.5))

# ============================================================
# バンドの溝（両端）。-Y の側面に口があり、バンドを横から差し込むと y = +SLOT_LEN/2 の壁で止まって真ん中に収まる
# ============================================================
for sx in (1, -1):
    xo = sx * OUT_X / 2
    neck = box(*sorted([xo + sx * 1, xo - sx * SLOT_NECK[0]]), -big, SLOT_LEN / 2, SLOT_ZC - SLOT_NECK[1] / 2, SLOT_ZC + SLOT_NECK[1] / 2)
    xin0 = xo - sx * SLOT_NECK[0]
    xin1 = xin0 - sx * SLOT_IN[0]
    chamber = box(*sorted([xin0 + sx * 0.01, xin1]), -big, SLOT_LEN / 2, SLOT_ZC - SLOT_IN[1] / 2, SLOT_ZC + SLOT_IN[1] / 2)
    detent = (cq.Workplane("YZ").workplane(offset=xin1 - (SLOT_DETENT[1] if sx > 0 else 0))
              .center(0, SLOT_ZC).circle(SLOT_DETENT[0] / 2).extrude(SLOT_DETENT[1] + 0.01))
    shell = shell.cut(neck).cut(chamber).cut(detent)

# ============================================================
# 分割
# ============================================================
bottom = shell.intersect(box(-big, big, -big, big, -big, SPLIT_Z))
top = shell.cut(box(-big, big, -big, big, -big, SPLIT_Z))

# リップ: 壁の内側に立ち上げて、ふたの内壁に差し込む。下は壁につなげる。中の部品に当たるところは切り欠く
lip = (rrect(IN_X, IN_Y, IN_R, SPLIT_Z, SPLIT_Z + LIP_H, grow=-LIP_GAP)
       .union(rrect(IN_X, IN_Y, IN_R, SPLIT_Z - 1.0, SPLIT_Z, grow=0.6))
       .cut(rrect(IN_X, IN_Y, IN_R, SPLIT_Z - 2, SPLIT_Z + LIP_H + 1, grow=-LIP_GAP - LIP_T)))
xx0 = XIAO_X1 - XIAO["l"]
lip_keepout = [box(xx0 - 0.3, XIAO_X1 + 1.5, XIAO_CY - XIAO["w"] / 2 - 0.3, XIAO_CY + XIAO["w"] / 2 + 0.3, MB_TOP - 0.1, 30),
               box(UWB_X0 - 0.3, UWB_X1 + 1.5, UWB_Y0 - 0.3, UWB_Y1 + 0.3, MB_TOP - 0.1, 30),
               box(SW_X - SW_BODY[0] / 2 - 0.3, SW_X + SW_BODY[0] / 2 + 0.3, -50, SW_Y1 + SW_BODY[1] + 0.4, MB_TOP - 0.1, 30)]
for k in lip_keepout:
    lip = lip.cut(k)
lip = lip.cut(cq.Workplane("XY").pushPoints(POSTS).circle(2.2).extrude(30).translate((0, 0, MB_TOP - 0.1)))   # ねじの頭
bottom = bottom.union(lip)

# --- 下シェル: 心拍センサーのポケット（台座の中まで掘る）+ チップの窓
SENS_ZB = -PAD_H + PAD_FLOOR + SENS_PARTS_H         # センサー基板の下面
CHIP_FACE = SENS_ZB - SENS_CHIP[2]                  # チップの面（台座の面より 0.1 mm 出る）
sx0, sx1 = SENS_C[0] - SENSOR["l"] / 2, SENS_C[0] + SENSOR["l"] / 2
sy0, sy1 = SENS_C[1] - SENSOR["w"] / 2, SENS_C[1] + SENSOR["w"] / 2
bottom = bottom.cut(box(sx0 - 0.2, sx1 + 0.2, sy0 - 0.2, sy1 + 0.2, -PAD_H + PAD_FLOOR, FLOOR + 0.1))
bottom = bottom.cut(box(SENS_C[0] - SENS_CHIP[0] / 2 - 0.3, SENS_C[0] + SENS_CHIP[0] / 2 + 0.3,
                        SENS_C[1] - SENS_CHIP[1] / 2 - 0.3, SENS_C[1] + SENS_CHIP[1] / 2 + 0.3, -PAD_H - 1, 0.5)
                    .edges("|Z").fillet(0.5))
# --- LRA ポケット
bottom = bottom.cut(cq.Workplane("XY").workplane(offset=LRA_FLOOR).center(*LRA_C).circle(LRA_D / 2 + 0.2).extrude(FLOOR))
# --- メイン基板の支柱と、壁ぞいの受け（両端と +Y の壁。-Y 側は電池とフォームがあるので付けない）
for px, py in POSTS:
    bottom = bottom.union(cq.Workplane("XY").workplane(offset=FLOOR - 0.5).center(px, py).circle(POST_R).extrude(MB_Z0 - FLOOR + 0.5))
    bottom = bottom.cut(cq.Workplane("XY").workplane(offset=MB_Z0 - POST_PILOT_DEPTH).center(px, py)
                        .circle(POST_PILOT / 2).extrude(POST_PILOT_DEPTH + 0.1))
ledge = (box(-IN_X / 2 - 0.5, -IN_X / 2 + 1.0, -IN_Y / 2 + 1, IN_Y / 2 - 1, MB_Z0 - 1.0, MB_Z0)
         .union(box(IN_X / 2 - 1.0, IN_X / 2 + 0.5, -IN_Y / 2 + 1, IN_Y / 2 - 1, MB_Z0 - 1.0, MB_Z0))
         .union(box(-IN_X / 2 + 1, IN_X / 2 - 1, IN_Y / 2 - 1.0, IN_Y / 2 + 0.5, MB_Z0 - 1.0, MB_Z0)))
ledge = ledge.cut(box(-IN_X / 2 - 1, WIRE_NOTCH[0], WIRE_NOTCH[1], WIRE_NOTCH[2], 0, 20))   # 電池の線の通り道
sens_x0, sens_x1 = SENS_C[0] - 3 * 2.54 - 1.27, SENS_C[0] + 3 * 2.54 + 1.27        # センサーのピン列とソケットの範囲
ledge = ledge.cut(box(sens_x0 - 0.4, sens_x1 + 0.4, SENS_ROW_Y - 1.27 - 0.4, 50, 0, 20))            # ソケットの逃げ
bottom = bottom.union(ledge)

# ============================================================
# 画面の押さえ枠（別パーツ）: コの字（ピン側の +Y は開ける）、ねじ 3 本で天井へ
# ============================================================
dx, dy0, dy1 = DISP_PCB[0] / 2, DISP_Y - DISP_PCB[1] / 2, DISP_Y + DISP_PCB[1] / 2
DH_Z0 = DISP_PCB_BOT - DH_T
hdr_x = -DISP_PCB[0] / 2 + 1.4          # 液晶ボードのピン列の中心（-X 側）。要実測
hdr_h = (DISP_PINS - 1) * 2.54 / 2 + 1.27  # ピン列の半分の長さ
disp_holder = (box(-dx - 0.1, dx + 0.1, dy0 - 0.1, dy0 + DH_LIP, DH_Z0, DISP_PCB_BOT)          # -Y のふち
               .union(box(-dx - 0.1, dx + 0.1, dy1 - DH_LIP, dy1 + 0.1, DH_Z0, DISP_PCB_BOT))  # +Y のふち
               .union(box(dx - DH_LIP, dx + 0.1, dy0 - 0.1, dy1 + 0.1, DH_Z0, DISP_PCB_BOT)))   # +X のふち（ピンのある -X は開ける）
ears = []
for (ex0, ex1), (ey0, ey1), low, tall in [
        ((-10.0, -2.0), (-19.4, dy0 + DH_LIP), (dy0 - 0.1, dy0 + DH_LIP), (-19.4, dy0 - 0.2)),
        ((-10.0, -2.0), (dy1 - DH_LIP, 19.4), (dy1 - DH_LIP, dy1 + 0.1), (dy1 + 0.2, 19.4))]:
    ears.append(box(ex0, ex1, ey0, ey1, DH_Z0, DISP_PCB_BOT))   # 下の段: 基板の下から耳の先まで（枠と耳をつなぐ）
    ears.append(box(ex0, ex1, *tall, DH_Z0, INNER_TOP_Z))
ears.append(box(dx - DH_LIP, 17.6, -4.0, 4.0, DH_Z0, DISP_PCB_BOT))       # +X の耳: 基板の下
ears.append(box(dx + 0.2, 17.6, -4.0, 4.0, DH_Z0, INNER_TOP_Z))           # 基板の外で天井まで
for e in ears:
    disp_holder = disp_holder.union(e)
disp_holder = disp_holder.cut(cq.Workplane("XY").pushPoints(DH_SCREWS).circle(1.15).extrude(10).translate((0, 0, DH_Z0 - 1)))
disp_holder = disp_holder.cut(cq.Workplane("XY").pushPoints(DH_SCREWS).circle(DH_CB[0] / 2).extrude(DH_CB[1] + 1).translate((0, 0, DH_Z0 - 1)))

# ============================================================
# 部品のダミー
# ============================================================
xy0 = -IN_Y / 2 + 0.1
ant_x0 = UWB_X1 - UWB_ANT
uwb_conn = box(UWB_X0 + 0.4, UWB_X0 + 3.9, (UWB_Y0 + UWB_Y1) / 2 - 4.3, (UWB_Y0 + UWB_Y1) / 2 + 4.3, MB_TOP, UWB_Z0)   # 裏の FPC コネクタ（-X の辺。口は -X）
fpc_y = ((UWB_Y0 + UWB_Y1) / 2 - FPC_W / 2, (UWB_Y0 + UWB_Y1) / 2 + FPC_W / 2)
mainboard = (rrect(IN_X, IN_Y, IN_R, MB_Z0, MB_TOP, grow=-0.3)
             .cut(box(ANT_NOTCH[0], big, ANT_NOTCH[1], big, MB_Z0 - 1, MB_TOP + 1))   # アンテナの下は切り欠く（kicad/gen_pcb.py と同じ）
             .cut(box(-big, WIRE_NOTCH[0], WIRE_NOTCH[1], WIRE_NOTCH[2], MB_Z0 - 1, MB_TOP + 1))   # 電池の線を通す
             .cut(cq.Workplane("XY").pushPoints(POSTS).circle(1.1).extrude(5).translate((0, 0, MB_Z0 - 1))))
parts = {
    "mainboard": mainboard,
    "xiao": box(xx0, XIAO_X1, XIAO_CY - XIAO["w"] / 2, XIAO_CY + XIAO["w"] / 2, MB_TOP, MB_TOP + XIAO["h"])
            .union(box(XIAO_X1 - 7.5, XIAO_X1 + USB_OVERHANG, XIAO_CY - 4.5, XIAO_CY + 4.5, MB_TOP + 1.0, MB_TOP + 1.0 + 3.2)),
    "uwb": box(UWB_X0, ant_x0, UWB_Y0, UWB_Y1, UWB_Z0, UWB_Z0 + UWB["pcb"])
           .union(box(UWB_X0 + 0.6, ant_x0 - 0.3, UWB_Y0 + 0.8, UWB_Y1 - 0.8, UWB_Z0 + UWB["pcb"], UWB_Z0 + UWB["pcb"] + UWB["can"]))
           .union(uwb_conn),
    "uwb_antenna": box(ant_x0, UWB_X1, UWB_Y0, UWB_Y1, UWB_Z0, UWB_Z0 + UWB["pcb"]),
    # FPC ケーブル: J9 の口から基板の上を寝かせてモジュールの裏のコネクタへ。付属の 60 mm は長いので 2 回折って重ねる（見た目は 1 枚）
    "uwb_fpc": box(J9["x0"], J9["x1"], J9["y0"], J9["y1"], MB_TOP, MB_TOP + J9["h"])
               .union(box(J9["x1"], UWB_X0 + 0.4, fpc_y[0], fpc_y[1], MB_TOP + 0.6, MB_TOP + 0.9)),
    "oled_socket": box(hdr_x - 1.25, hdr_x + 1.25, DISP_Y - hdr_h, DISP_Y + hdr_h, MB_TOP, MB_TOP + J6_H),
    "batt_conn": box(J3["x"] - J3["l"] / 2, J3["x"] + J3["l"] / 2, J3["y"] - J3["w"] / 2, J3["y"] + J3["w"] / 2, MB_TOP, MB_TOP + J3["h"]),
    "switch": box(SW_X - SW_BODY[0] / 2, SW_X + SW_BODY[0] / 2, SW_Y1, SW_Y1 + SW_BODY[1], SW_ZC - SW_BODY[2] / 2, SW_ZC + SW_BODY[2] / 2)
              .union(box(SW_X - SW_ACT[0] / 2 - SW_TRAVEL / 2, SW_X + SW_ACT[0] / 2 - SW_TRAVEL / 2, SW_Y1 - SW_ACT[1], SW_Y1 + 0.01,
                         SW_ZC - 0.5, SW_ZC + 0.5)),
    "battery": box(-BATT["l"] / 2, BATT["l"] / 2, BATT_Y0, BATT_Y0 + BATT["w"], FLOOR, FLOOR + BATT["h"]),
    "foam": box(-BATT["l"] / 2 + 0.5, BATT["l"] / 2 - 0.5, BATT_Y0 + 0.5, BATT_Y0 + BATT["w"] - 0.5, FLOOR + BATT["h"], FLOOR + BATT["h"] + FOAM_T),
    "sensor": box(sx0, sx1, sy0, sy1, SENS_ZB, SENS_ZB + SENS_PCB_T)
              .union(box(sx0 + 0.5, sx1 - 0.5, sy0 + 0.5, sy1 - 0.5, SENS_ZB - SENS_PARTS_H, SENS_ZB)
                     .cut(box(SENS_C[0] - SENS_CHIP[0] / 2 - 1.0, SENS_C[0] + SENS_CHIP[0] / 2 + 1.0,
                              SENS_C[1] - SENS_CHIP[1] / 2 - 1.0, SENS_C[1] + SENS_CHIP[1] / 2 + 1.0, -5, 5)))
              .union(box(SENS_C[0] - SENS_CHIP[0] / 2, SENS_C[0] + SENS_CHIP[0] / 2, SENS_C[1] - SENS_CHIP[1] / 2,
                         SENS_C[1] + SENS_CHIP[1] / 2, CHIP_FACE, SENS_ZB)),
    "sens_socket": box(sens_x0, sens_x1, SENS_ROW_Y - 1.27, SENS_ROW_Y + 1.27, MB_Z0 - SENS_SOCK_H, MB_Z0),
    "sens_pins": cq.Workplane("XY").pushPoints([(SENS_C[0] + (i - 3) * 2.54, SENS_ROW_Y) for i in range(7)])
                 .rect(0.5, 0.5).extrude(MB_Z0 - 0.5 - SENS_ZB).translate((0, 0, SENS_ZB)),
    "lra": cq.Workplane("XY").workplane(offset=LRA_FLOOR).center(*LRA_C).circle(LRA_D / 2).extrude(LRA_H),
    "disp_board": box(-dx, dx, dy0, dy1, DISP_PCB_BOT, INNER_TOP_Z)                       # 変換基板（青）とピンヘッダ
                  .union(box(hdr_x + 2.0, dx - 1.6, dy0 + 1.6, dy1 - 1.6, DISP_PCB_BOT - DISP_BACK, DISP_PCB_BOT))
                  .union(box(hdr_x - 1.25, hdr_x + 1.25, DISP_Y - hdr_h, DISP_Y + hdr_h, DISP_PCB_BOT - DISP_HDR, DISP_PCB_BOT)),
    "display": box(g_cx - DISP_GLASS[0] / 2, g_cx + DISP_GLASS[0] / 2, g_cy - DISP_GLASS[1] / 2, g_cy + DISP_GLASS[1] / 2,
                   INNER_TOP_Z, g_top - 0.01),                                                # 液晶 AQM0802A
}
printed = {"shell_top": top, "shell_bottom": bottom, "disp_holder": disp_holder}

# ============================================================
# v2: リップに加えてスナップの爪（ガチャガチャのカプセルのように「カチッ」とはまる）
# 下シェルのリップの一部を切り離して、上へ伸びる薄い腕（片持ちばり）にする。腕の先の外側に出っ張り（爪）があり、
# 上シェルの内壁の浅いくぼみに落ちる。爪の下の面は 55° くらいの斜面なので、強く引けば外せる（はずし穴は要らない）。
# 腕は ±Y の長い壁に 2 本ずつ（-Y はスイッチ、+Y は押さえ枠の耳をよける位置）
# ============================================================
SNAP_X = (-2.5, 9.5)                       # 腕の中心の x（±Y の壁それぞれに）
SNAP_W, SNAP_T = 5.0, 0.9                  # 腕の幅・厚み
SNAP_ROOT, SNAP_TIP = SPLIT_Z - 1.0, 13.4  # 腕の根元（リップを壁につなぐ帯の下）と先の高さ
SNAP_FREE = SPLIT_Z - 0.5                  # ここから上は両脇を 0.5 mm 切り離して、腕だけでしなる
SNAP_BUMP = 0.7                            # 爪の出っ張り（腕の外面から）。壁とのすき間 0.2 を引いて 0.5 mm 引っかかる
SNAP_Z = (11.8, 12.3, 12.6, 13.4)          # 爪の断面: 下の斜面の始まり, 頂上の始まり, 頂上の終わり, 上の斜面の終わり（= 腕の先）
SNAP_SLIT = 0.5


def snap_arm(x, sy):
    """sy = +1 で +Y の壁、-1 で -Y の壁。腕と爪の立体"""
    yo = IN_Y / 2 - LIP_GAP                # 腕の外面（リップの外面と同じ）
    arm = box(x - SNAP_W / 2, x + SNAP_W / 2, yo - SNAP_T, yo, SNAP_ROOT, SNAP_TIP)
    z0, z1, z2, z3 = SNAP_Z
    prof = [(yo - 0.01, z0), (yo + SNAP_BUMP, z1), (yo + SNAP_BUMP, z2), (yo - 0.01, z3)]
    bump = cq.Workplane("YZ").workplane(offset=x - SNAP_W / 2).polyline(prof).close().extrude(SNAP_W)
    a = arm.union(bump)
    return a if sy > 0 else a.mirror("XZ")


def snap_slot(x, sy):
    """腕のまわりのすき間（リップと、リップを壁につなぐ帯を切る。外の壁は残す）"""
    yo = IN_Y / 2 - LIP_GAP
    c = box(x - SNAP_W / 2 - SNAP_SLIT, x + SNAP_W / 2 + SNAP_SLIT, yo - SNAP_T - LIP_T, IN_Y / 2, SNAP_FREE, 30)
    return c if sy > 0 else c.mirror("XZ")


def snap_pocket(x, sy):
    """上シェルの内壁のくぼみ（爪より 0.3 mm 広く・0.2 mm 深く。下のふちで爪を止める）"""
    yo = IN_Y / 2 - LIP_GAP
    z0, _, _, z3 = SNAP_Z
    c = box(x - SNAP_W / 2 - 0.3, x + SNAP_W / 2 + 0.3, IN_Y / 2 - 0.5, yo + SNAP_BUMP + 0.2, z0 - 0.05, z3 + 0.2)
    return c if sy > 0 else c.mirror("XZ")


bottom_v2, top_v2 = bottom, top
for sx_ in SNAP_X:
    for sy_ in (1, -1):
        bottom_v2 = bottom_v2.cut(snap_slot(sx_, sy_)).union(snap_arm(sx_, sy_))
        top_v2 = top_v2.cut(snap_pocket(sx_, sy_))
printed_v2 = {"shell_top_v2": top_v2, "shell_bottom_v2": bottom_v2}

# --- 見た目用: Apple Watch バンド（44/45/49 mm 用）を両端の溝に差して、手首に巻いた形
# 差し込み部は溝より 0.1 mm ずつ小さい。ベルトは厚さ 2.6 の帯で、手首（楕円 58×44 mm）に沿って下で一周する
# 幅は溝の長さ（SLOT_LEN）に合わせる
BAND_LUG_W = SLOT_LEN - 0.4               # 差し込み部は溝より 0.2 mm ずつ短い
BAND_W, BAND_T = BAND_LUG_W, 2.6
WRIST = (29.0, 22.0)                       # 手首の断面の半径（バンド方向, 上下）。上面が裏の台座に当たる


def band_half(sx):
    xo = OUT_X / 2
    x_root = xo - SLOT_NECK[0]                                         # 溝の首の奥から出る
    lug = (box(x_root - SLOT_IN[0] + 0.1, x_root + 0.01, -BAND_LUG_W / 2, BAND_LUG_W / 2,
               SLOT_ZC - SLOT_IN[1] / 2 + 0.1, SLOT_ZC + SLOT_IN[1] / 2 - 0.1))
    A, B = WRIST[0] + BAND_T / 2, WRIST[1] + BAND_T / 2              # 帯の中心線が通る楕円
    zc = -PAD_H - WRIST[1]
    R1 = 4.0                                                           # 溝から出てすぐ下へ曲がる半径
    x1 = xo + 0.6
    pts = [(x_root, SLOT_ZC), (x1, SLOT_ZC)]
    pts += [(x1 + R1 * math.sin(math.radians(t)), SLOT_ZC - R1 + R1 * math.cos(math.radians(t))) for t in range(10, 91, 10)]
    p0, p3 = (x1 + R1, SLOT_ZC - R1), (A, zc)                          # 真下向きどうしを 3 次ベジェでつなぐ
    k = (p0[1] - p3[1]) / 3
    p1, p2 = (p0[0], p0[1] - k), (p3[0], p3[1] + k)
    for i in range(1, 16):
        t = i / 16
        pts.append(tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t ** 2 * c + t ** 3 * d
                         for a, b, c, d in zip(p0, p1, p2, p3)))
    pts += [(A * math.cos(math.radians(t)), zc + B * math.sin(math.radians(t))) for t in range(0, -91, -6)]
    # 中心線を厚さの半分ずつ両側にずらした輪郭を、幅方向（Y）に押し出す
    def normal(i):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        dx, dz = b[0] - a[0], b[1] - a[1]
        l = math.hypot(dx, dz)
        return -dz / l, dx / l
    h = BAND_T / 2
    outer = [(x + nx * h, z + nz * h) for (x, z), (nx, nz) in ((p, normal(i)) for i, p in enumerate(pts))]
    inner = [(x - nx * h, z - nz * h) for (x, z), (nx, nz) in ((p, normal(i)) for i, p in enumerate(pts))]
    strap = cq.Workplane("XZ").polyline(outer + inner[::-1]).close().extrude(BAND_W / 2, both=True)
    half = strap.union(lug)
    return half if sx > 0 else half.mirror("YZ")


band = band_half(1).union(band_half(-1))
extras = {"band": band}

# バンドの溝の試し刷り片（端の壁だけを切り出したもの）
slot_test = bottom.intersect(box(-big, -OUT_X / 2 + END_WALL + 0.5, -SLOT_LEN / 2, SLOT_LEN / 2 + 2.0, -big, SPLIT_Z))   # USB-C のない -X 端。+Y 側の止まりの壁も入れる


def vol(a, b):
    r = a.intersect(b)
    return r.val().Volume() if r.solids().size() else 0.0


def check():
    print("== 干渉チェック (mm^3, 0 なら OK) ==")
    ok = True
    names = list(parts)
    for pn in names:
        for sn, s in printed.items():
            v = vol(parts[pn], s)
            if v > 0.01:
                ok = False
                print(f"  NG  {pn} x {sn}: {v:.2f}")
    allowed = {("sens_socket", "sens_pins"), ("sensor", "sens_pins")}     # ピンはセンサーの穴を通り、ソケットに刺さる
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if (a, b) in allowed or (b, a) in allowed:
                continue
            v = vol(parts[a], parts[b])
            if v > 0.01:
                ok = False
                print(f"  NG  {a} x {b}: {v:.2f}")
    print("  -- v2（爪あり）--")
    for pn in names:
        for sn, sh in printed_v2.items():
            v = vol(parts[pn], sh)
            if v > 0.01:
                ok = False
                print(f"  NG  {pn} x {sn}: {v:.2f}")
    for a_, b_ in (("shell_top_v2", "shell_bottom_v2"), ("shell_top_v2", "disp_holder"), ("shell_bottom_v2", "disp_holder")):
        v = vol({**printed, **printed_v2}[a_], {**printed, **printed_v2}[b_])
        if v > 0.01:
            ok = False
            print(f"  NG  {a_} x {b_}: {v:.2f}")
    # 爪が上シェルの内壁を通るとき、腕が内側へしなる量と、そのとき中の部品とのすき間
    yo = IN_Y / 2 - LIP_GAP
    defl = yo + SNAP_BUMP - IN_Y / 2
    L = SNAP_TIP - SNAP_FREE
    print(f"  爪: 引っかかり {defl:.2f} mm、腕の長さ {L:.1f} mm、しなるときのひずみ {1.5 * SNAP_T * defl / L ** 2 * 100:.1f} %（PETG は 4 % くらいまで）")
    for sx_ in SNAP_X:
        for sy_ in (1, -1):
            bent = snap_arm(sx_, sy_).translate((0, -sy_ * defl, 0))
            for pn in names:
                v = vol(bent, parts[pn])
                if v > 0.01:
                    ok = False
                    print(f"  NG  しなった腕 ({sx_}, {sy_:+d}) x {pn}: {v:.2f}")
    for en, e in extras.items():
        for sn, sh in printed.items():
            v = vol(e, sh)
            if v > 0.01:
                ok = False
                print(f"  NG  {en} x {sn}: {v:.2f}")
    d = lambda a, b: a.val().distance(b.val())
    print(f"  chip face z = {CHIP_FACE:.2f}（台座の面 {-PAD_H:.2f}）")
    print(f"  gap xiao - display: {d(parts['xiao'], parts['disp_board']):.2f} mm")
    print(f"  gap uwb_antenna - lra: {d(parts['uwb_antenna'], parts['lra']):.2f} mm")
    print(f"  gap uwb_antenna - xiao: {d(parts['uwb_antenna'], parts['xiao']):.2f} mm")
    print(f"  gap battery(5mm) - mainboard: {MB_Z0 - (FLOOR + 5.0):.2f} mm")
    # 溝の奥の壁の厚み
    print(f"  wall behind band slot: {END_WALL - SLOT_NECK[0] - SLOT_IN[0]:.2f} mm")
    print("  all clear" if ok else "  ↑ 要修正")
    return ok


COLORS = {"shell_top": (0.77, 0.78, 0.80), "shell_bottom": (0.60, 0.62, 0.65), "disp_holder": (0.70, 0.71, 0.76),
          "mainboard": (0.12, 0.42, 0.26), "xiao": (0.18, 0.37, 0.72), "uwb": (0.72, 0.74, 0.78), "uwb_antenna": (0.90, 0.35, 0.30),
          "uwb_fpc": (0.85, 0.55, 0.20),
          "oled_socket": (0.12, 0.12, 0.12), "batt_conn": (0.95, 0.95, 0.92), "switch": (0.20, 0.20, 0.22),
          "battery": (0.80, 0.80, 0.82), "foam": (0.96, 0.88, 0.45), "sensor": (0.45, 0.20, 0.55),
          "lra": (0.85, 0.65, 0.15), "sens_socket": (0.12, 0.12, 0.12), "sens_pins": (0.86, 0.70, 0.30), "display": (0.62, 0.70, 0.45), "disp_board": (0.15, 0.35, 0.75),
          "band": (0.22, 0.27, 0.36), "shell_top_v2": (0.77, 0.78, 0.80), "shell_bottom_v2": (0.60, 0.62, 0.65)}

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    check()
    asm = cq.Assembly()
    for name, obj in {**printed, **parts, **extras, **printed_v2}.items():
        asm.add(obj, name=name, color=cq.Color(*COLORS[name]))
    for name, obj in {**printed, **printed_v2, "band_slot_test": slot_test}.items():
        cq.exporters.export(obj, str(OUT / f"watch_{name}.stl"), tolerance=0.05, angularTolerance=0.15)
        if name != "band_slot_test":
            cq.exporters.export(obj, str(OUT / f"watch_{name}.step"))
    asm.save(str(OUT / "watch_assembly.step"))
    asm.save(str(OUT / "watch_assembly.glb"))
    for name, obj in {**printed, **printed_v2}.items():
        bb = obj.val().BoundingBox()
        print(f"{name:13s} {bb.xlen:5.1f} x {bb.ylen:5.1f} x {bb.zlen:5.1f} mm  vol {obj.val().Volume() / 1000:.1f} cm3")
    print("exported ->", OUT)
