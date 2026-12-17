"""自動配線で残った EPD_PREVGL の 1 本（D1 の 2 番 → C18・J6.23 の線）を手で足し、GND ベタを流しなおす。

U2・C7–C9 を上面の左下へ移したあと、route_watch.py を 3 回まわしてもこの 1 本だけが残った。
D1 の 2 番は上面で GND の線に囲まれているので、すぐ上でビアを打って裏へ下り、
裏の EPD_VCOM と EPD_VSL の線の間を通して、C18 の 1 番のそばのビアで上面の線に戻す。

    python3 fix_prevgl.py      # route_watch.py のあと、gen_jlc.py の前
"""
import pcbnew

from route_watch import PCB, drop, gnd_pour, unrouted

NET = "EPD_PREVGL"
D1_PAD2 = (-6.55, -8.1)
VIA_A = (-6.4, -7.15)        # D1 の 2 番のすぐ上（GND の線と C19 の間）
VIA_B = (-10.325, -5.7)      # C18 の 1 番から J6.23 へ行く上面の線の真ん中
BACK = [VIA_A, (-6.95, -6.6), (-9.425, -6.6), VIA_B]   # 裏: EPD_VCOM（y -7.55）と EPD_VSL（y -4.94）の間
W = 0.15


def P(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(100 + x), pcbnew.FromMM(100 - y))


def main():
    board = pcbnew.LoadBoard(str(PCB))
    net = board.FindNet(NET)
    for z in [board.GetArea(i) for i in range(board.GetAreaCount())]:
        drop(board, z)

    def track(a, b, layer):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(*a))
        t.SetEnd(P(*b))
        t.SetWidth(pcbnew.FromMM(W))
        t.SetLayer(layer)
        t.SetNet(net)
        board.Add(t)

    for at in (VIA_A, VIA_B):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(P(*at))
        v.SetWidth(pcbnew.FromMM(0.6))
        v.SetDrill(pcbnew.FromMM(0.3))
        v.SetNet(net)
        board.Add(v)
    track(D1_PAD2, VIA_A, pcbnew.F_Cu)
    for a, b in zip(BACK, BACK[1:]):
        track(a, b, pcbnew.B_Cu)
    track(VIA_B, (-10.775, -5.25), pcbnew.F_Cu)     # 上面の線（-10.775, -5.25）〜（-9.875, -6.15）の上に重ねてつなぐ
    gnd_pour(board)
    pcbnew.SaveBoard(str(PCB), board)
    left = unrouted(board)
    print("unrouted", left)
    assert not left


if __name__ == "__main__":
    main()
