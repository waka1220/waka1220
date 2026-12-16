"""配線済みの基板の線をそのまま使い、電池のパッド J3 を裏へ移した基板に載せかえる。

J3（電池の線のパッド）を上面から裏へ移したとき、Freerouting で全部を配線し直すと
電池と関係のない 1〜2 本（EPD_VSL など）が毎回つながらなくなった。そこで、DRC が通っていた
配線（コミット 6288150 の watch.kicad_pcb）の線とビアをそのまま写し、J3 のまわりだけ手で直す:

  - VBAT_RAW: 旧パッド（上面 -13.8, -10.6）へ下りていた線の端を切り、(-13.8, -11.7) にビアを打って、
    裏の線で新しいパッド（裏 -16.2, -13.6）へ
  - GND: 新しいパッド（裏 -16.2, -10.6）は裏の GND ベタでつながる。旧パッドへの線は行き止まりとして消える

使い方（kicad/ で）:
    python3 gen_pcb.py --watch                       # 部品の配置（J3 は裏）と外形（電池の線の切り欠きなし）
    git show 6288150:heartbeat-device/kicad/watch/watch.kicad_pcb > /tmp/routed.kicad_pcb
    python3 patch_bat_back.py /tmp/routed.kicad_pcb  # 線を写して J3 のまわりを直し、GND ベタを流す
"""
import sys
from pathlib import Path

import pcbnew

from route_watch import PCB, cleanup, drop, gnd_pour, set_rules, unrouted


def P(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(100 + x), pcbnew.FromMM(100 - y))


def xy(v):
    return round(pcbnew.ToMM(v.x) - 100, 3), round(100 - pcbnew.ToMM(v.y), 3)


OLD_PAD_VBAT = (-13.8, -10.6)       # 上面にあったころの J3.1
VIA_VBAT = (-13.8, -11.7)            # 旧パッドの下の曲がり角（だいたいの位置。実際は古い線の端にそろえる）。ここで裏へ下りる
NEW_PAD_VBAT = (-16.2, -13.6)        # 裏の J3.1
TRACK_W = 0.3


def main(old_path):
    old = pcbnew.LoadBoard(str(old_path))   # 先に読む（あとで読むと、保存のときにプロジェクトの配線ルールが既定値に戻る）
    set_rules()
    board = pcbnew.LoadBoard(str(PCB))
    for z in [board.GetArea(i) for i in range(board.GetAreaCount())]:
        drop(board, z)
    for t in list(board.GetTracks()):
        drop(board, t)
    j3 = board.FindFootprintByReference("J3")
    assert j3.GetLayer() == pcbnew.B_Cu
    pads = {p.GetNumber(): xy(p.GetPosition()) for p in j3.Pads()}
    assert pads["1"] == NEW_PAD_VBAT, pads

    near = lambda p, q: abs(p[0] - q[0]) < 0.01 and abs(p[1] - q[1]) < 0.01
    corner = None
    n = 0
    for t in old.GetTracks():
        net = board.FindNet(t.GetNetname())
        assert net is not None, t.GetNetname()
        if t.GetClass() == "PCB_VIA":
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(t.GetPosition())
            v.SetWidth(t.GetWidth())
            v.SetDrill(t.GetDrillValue())
            v.SetNet(net)
            board.Add(v)
        else:
            s, e = xy(t.GetStart()), xy(t.GetEnd())
            if t.GetNetname() == "VBAT_RAW" and (near(s, OLD_PAD_VBAT) or near(e, OLD_PAD_VBAT)):
                corner = t.GetEnd() if near(s, OLD_PAD_VBAT) else t.GetStart()
                assert near(xy(corner), VIA_VBAT), xy(corner)
                continue                    # 旧パッドへ下りる最後の 1 本
            c = pcbnew.PCB_TRACK(board)
            c.SetStart(t.GetStart())
            c.SetEnd(t.GetEnd())
            c.SetWidth(t.GetWidth())
            c.SetLayer(t.GetLayer())
            c.SetNet(net)
            board.Add(c)
        n += 1
    print("copied", n)

    vbat = board.FindNet("VBAT_RAW")
    via = pcbnew.PCB_VIA(board)
    assert corner is not None
    via.SetPosition(corner)
    via.SetWidth(pcbnew.FromMM(0.6))
    via.SetDrill(pcbnew.FromMM(0.3))
    via.SetNet(vbat)
    board.Add(via)
    bend = (NEW_PAD_VBAT[0] + 0.5, VIA_VBAT[1] - (VIA_VBAT[0] - NEW_PAD_VBAT[0] - 0.5))   # 45° で下りて、パッドへ横に入る
    for a, b in [(corner, P(*bend)), (P(*bend), P(*NEW_PAD_VBAT))]:
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(a)
        t.SetEnd(b)
        t.SetWidth(pcbnew.FromMM(TRACK_W))
        t.SetLayer(pcbnew.B_Cu)
        t.SetNet(vbat)
        board.Add(t)

    # 旧パッドへの GND の線は、ベタを流してから行き止まりとして消す（ベタなしで消すと GND のつながりの数え方が変わる）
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
