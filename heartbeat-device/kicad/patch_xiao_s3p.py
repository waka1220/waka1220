"""配線済みの基板の線をそのまま使い、XIAO を ESP32S3 Plus のフットプリントに替えた基板に載せかえる。

XIAO ESP32C3 の仮のフットプリントから XIAO ESP32S3 Plus（Seeed 公式の寸法）に替えたとき、Freerouting で
全部を配線し直すと 4〜5 本つながらなかった。ふちのパッドは位置がほぼ同じ（列が 0.255 mm 外へ、幅 0.95 mm）なので、
DRC が通っていた配線（C3 のときの watch.kicad_pcb）の線とビアをそのまま写し、電池の穴のまわりだけ手で直す:

  - 電池の穴（U1.15 = XIAO の裏の VBAT パッドの下）が (11.4, -12.1) から (1.0, -9.106) へ動いた
  - VBAT_SW: 裏の横の線（y = -13.565）を x = 0.7 で止め、ビアで表へ上がって新しい穴へ
  - EPD_SW: 新しい穴のすぐ右を縦に通っていた表の線を、x = 1.455 から 1.85 へずらす。穴の裏の大きいパッド
    （2.4 x 1.4、こて先を当てる所）をよけて、ビアと裏の横の線を 0.25 mm 下（y = -10.455）へ
  - GND: 裏の GND パッドには穴を開けない（XIAO の中でふちの GND とつながっている）。旧パッドへの線は行き止まりとして消える

使い方（kicad/ で）:
    python3 gen_pcb.py --watch
    git show 4d8c690:heartbeat-device/kicad/watch/watch.kicad_pcb > /tmp/routed.kicad_pcb
    python3 patch_xiao_s3p.py /tmp/routed.kicad_pcb
"""
import sys
from pathlib import Path

import pcbnew

from route_watch import PCB, cleanup, drop, gnd_pour, set_rules, unrouted


def P(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(100 + x), pcbnew.FromMM(100 - y))


def xy(v):
    return round(pcbnew.ToMM(v.x) - 100, 3), round(100 - pcbnew.ToMM(v.y), 3)


def near(p, q, tol=0.01):
    return abs(p[0] - q[0]) < tol and abs(p[1] - q[1]) < tol


HOLE = (1.0, -9.106)                  # 新しい U1.15（VBAT）
OLD_HOLE = (11.4, -12.1)              # C3 のときの U1.15
VBAT_Y = -13.565                      # 裏の VBAT_SW の横の線
VBAT_X = 0.7                          # ここで表へ上がる
EPD_VIA_OLD = (1.455, -10.205)        # EPD_SW のビア（C3 のとき）
EPD_VIA = (1.455, -10.455)            # 下へずらしたビア
EPD_B_OLD = (-4.292, -10.205)         # 裏の横の線の左の端（C3 のとき）
EPD_B_END = (-5.166, -11.08)          # そこから 45° で下りた先（そのまま）
EPD_BEND_OLD = (1.455, -7.814)
EPD_END = (-2.8, -3.56)
EPD_X = 1.85                          # ずらした縦の線
W = 0.3


def track(board, a, b, layer, net, w=W):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(P(*a))
    t.SetEnd(P(*b))
    t.SetWidth(pcbnew.FromMM(w))
    t.SetLayer(layer)
    t.SetNet(net)
    board.Add(t)


def main(old_path):
    old = pcbnew.LoadBoard(str(old_path))   # 先に読む（あとで読むと、保存のときにプロジェクトの配線ルールが既定値に戻る）
    set_rules()
    board = pcbnew.LoadBoard(str(PCB))
    for z in [board.GetArea(i) for i in range(board.GetAreaCount())]:
        drop(board, z)
    for t in list(board.GetTracks()):
        drop(board, t)
    u1 = board.FindFootprintByReference("U1")
    pads = {p.GetNumber(): xy(p.GetPosition()) for p in u1.Pads()}
    assert near(pads["15"], HOLE), pads["15"]
    assert "16" not in pads

    n, hit = 0, set()
    for t in old.GetTracks():
        net = board.FindNet(t.GetNetname())
        assert net is not None, t.GetNetname()
        if t.GetClass() == "PCB_VIA" and t.GetNetname() == "EPD_SW" and near(xy(t.GetPosition()), EPD_VIA_OLD):
            hit.add("epd_via")
            continue
        if t.GetClass() == "PCB_VIA":
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(t.GetPosition())
            v.SetWidth(t.GetWidth())
            v.SetDrill(t.GetDrillValue())
            v.SetNet(net)
            board.Add(v)
            n += 1
            continue
        s, e = xy(t.GetStart()), xy(t.GetEnd())
        nm, lay = t.GetNetname(), t.GetLayer()
        if nm == "VBAT_SW" and (near(s, OLD_HOLE) or near(e, OLD_HOLE)):
            hit.add("vbat_old")
            continue                                    # 旧い穴へ上がる最後の 1 本
        if nm == "VBAT_SW" and lay == pcbnew.B_Cu and abs(s[1] - VBAT_Y) < 0.01 and abs(e[1] - VBAT_Y) < 0.01:
            a, b = (s, e) if s[0] < e[0] else (e, s)
            assert a[0] < VBAT_X < b[0]
            track(board, a, (VBAT_X, VBAT_Y), lay, net)    # 新しい穴の真下で止める
            hit.add("vbat_line")
            n += 1
            continue
        if nm == "EPD_SW" and lay == pcbnew.F_Cu and (near(s, EPD_BEND_OLD) or near(e, EPD_BEND_OLD)):
            hit.add("epd")
            continue                                    # 下で引き直す 2 本
        if nm == "EPD_SW" and lay == pcbnew.B_Cu and (near(s, EPD_B_OLD) or near(e, EPD_B_OLD)):
            hit.add("epd_back")
            continue                                    # 裏の横の線と 45° の線も引き直す
        c = pcbnew.PCB_TRACK(board)
        c.SetStart(t.GetStart())
        c.SetEnd(t.GetEnd())
        c.SetWidth(t.GetWidth())
        c.SetLayer(lay)
        c.SetNet(net)
        board.Add(c)
        n += 1
    assert hit == {"vbat_old", "vbat_line", "epd", "epd_via", "epd_back"}, hit
    print("copied", n)

    # VBAT_SW: 穴から表を下りて、ビアで裏の横の線へ
    vbat = board.FindNet("VBAT_SW")
    bend = (VBAT_X, HOLE[1] - (HOLE[0] - VBAT_X))
    track(board, HOLE, bend, pcbnew.F_Cu, vbat)
    track(board, bend, (VBAT_X, VBAT_Y), pcbnew.F_Cu, vbat)
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(P(VBAT_X, VBAT_Y))
    via.SetWidth(pcbnew.FromMM(0.6))
    via.SetDrill(pcbnew.FromMM(0.3))
    via.SetNet(vbat)
    board.Add(via)

    # EPD_SW: ビアから 45° で右上へ出て x = 1.85 を上がり、元の斜めの線（x + y = -6.359）に乗る
    epd = board.FindNet("EPD_SW")
    c = EPD_END[0] + EPD_END[1]
    p1 = (EPD_X, EPD_VIA[1] + (EPD_X - EPD_VIA[0]))
    p2 = (EPD_X, c - EPD_X)
    for a, b in [(EPD_VIA, p1), (p1, p2), (p2, EPD_END)]:
        track(board, a, b, pcbnew.F_Cu, epd)
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(P(*EPD_VIA))
    v.SetWidth(pcbnew.FromMM(0.6))
    v.SetDrill(pcbnew.FromMM(0.3))
    v.SetNet(epd)
    board.Add(v)
    q = (EPD_B_END[0] + (EPD_VIA[1] - EPD_B_END[1]), EPD_VIA[1])     # 45° の線の上の端
    track(board, EPD_VIA, q, pcbnew.B_Cu, epd)
    track(board, q, EPD_B_END, pcbnew.B_Cu, epd)

    gnd_pour(board)
    print("removed dangling", cleanup(board))
    for z in [board.GetArea(i) for i in range(board.GetAreaCount())]:
        drop(board, z)
    gnd_pour(board)
    pcbnew.SaveBoard(str(PCB), board)
    left = unrouted(board)
    print("unrouted after pour", left)
    assert not left


if __name__ == "__main__":
    main(Path(sys.argv[1]))
