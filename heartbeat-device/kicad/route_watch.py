"""
腕時計の基板（watch/watch.kicad_pcb）を自動配線する。

    python gen_pcb.py --watch                    # 部品の配置（配線なし）
    python route_watch.py path/to/freerouting.jar # 配線 + GND ベタ
    python gen_jlc.py                            # ガーバー・ドリル・BOM・CPL

1. 配線ルールを決める（JLCPCB の 2 層の標準で余裕をもって作れる値）
   - 信号 0.15 mm、電源と GND 0.3 mm、すき間 0.15 mm、ビア 0.6 / 0.3 mm（JLCPCB の 2 層の最小は 0.127 mm）
   - J6（0.5 mm ピッチの 24 ピン）のまわりが混むので、信号を細くし、ファンアウト（先にパッドからビアへ逃がす）を使う
2. Specctra DSN に書き出し、Freerouting（https://github.com/freerouting/freerouting）で配線する
3. 結果（.ses）を読んで基板に線とビアを入れる。Freerouting 2.1 は途中の段階の結果を書き出すことがあるので、
   つながっていない線が残っていれば、いまの線を入れたままもう一度 Freerouting にかける（最大 3 回）
4. 行き止まりの線・ビアを消して、表と裏に GND のベタを敷く

基板のふちから 0.3 mm（JLCPCB の標準）に線が寄らないよう、配線の間だけ外形に沿って細い禁止帯を置く。

Freerouting は Java 21 で動く jar。結果は毎回少し変わるので、出来上がった基板を
git に入れておき、作り直すのは配置を変えたときだけにする。
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import pcbnew

HERE = Path(__file__).parent
PCB = HERE / "watch" / "watch.kicad_pcb"
PRO = HERE / "watch" / "watch.kicad_pro"
WORK = HERE / "out" / "route"

TRACK, POWER_TRACK, CLEAR, VIA_D, VIA_DRILL = 0.15, 0.3, 0.15, 0.6, 0.3
POWER = ["GND", "+3V3", "VBAT_RAW", "VBAT_SW", "EPD_SW", "LRA+", "LRA-"]
_removed = []   # 消したものを持っておく（Python に解放させると pcbnew の中の参照が壊れる）


def drop(board, item):
    board.Remove(item)
    _removed.append(item)


def set_rules():
    """配線ルールをプロジェクトファイル（ネットクラス）に書く"""
    d = json.loads(PRO.read_text())
    ns = d["net_settings"]
    default = next(c for c in ns["classes"] if c["name"] == "Default")
    default.update(track_width=TRACK, clearance=CLEAR, via_diameter=VIA_D, via_drill=VIA_DRILL)
    power = dict(default, name="Power", track_width=POWER_TRACK)
    ns["classes"] = [default, power]
    ns["netclass_patterns"] = [{"netclass": "Power", "pattern": n} for n in POWER]
    PRO.write_text(json.dumps(d, indent=2) + "\n")


def export_dsn(board, dsn):
    # ネットクラス（set_rules でプロジェクトに書いたもの）は KiCad がそのまま DSN のクラスにする
    assert pcbnew.ExportSpecctraDSN(board, str(dsn))
    t = dsn.read_text()
    assert "(class Power" in t, "電源のネットクラスが DSN に入っていない"


def run_freerouting(jar, dsn, ses):
    # 回数を決めないと終わらないことがある。最適化を 1 スレッドにするのは、複数スレッドだと
    # 書き出す結果が途中の段階のものになることがあったため
    cmd = ["java", "-jar", str(jar), "-de", str(dsn), "-do", str(ses),
           "--router.max_passes=100", "--router.job_timeout=00:04:00", "--router.optimizer.max_threads=1",
           "--router.fanout.enabled=true",
           "--gui.enabled=false", "--api_server.enabled=false",
           "--usage_and_diagnostic_data.disable_analytics=true"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    log = r.stdout + r.stderr
    (WORK / "freerouting.log").write_text(log)
    assert ses.exists(), log[-3000:]


def tokens(s):
    return re.findall(r'\(|\)|"[^"]*"|[^\s()]+', s)


def parse(tok, i=0):
    out = []
    while i < len(tok):
        t = tok[i]
        if t == "(":
            sub, i = parse(tok, i + 1)
            out.append(sub)
        elif t == ")":
            return out, i + 1
        else:
            out.append(t.strip('"'))
            i += 1
    return out, i


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def import_ses(board, ses):
    """Freerouting の結果の線とビアを基板に入れる（pcbnew の取り込みは GUI 専用なので自前で読む）"""
    root = parse(tokens(ses.read_text()))[0][0]
    routes = find(root, "routes")[0]
    res = find(routes, "resolution")[0]
    scale = {"um": 1e-3, "mm": 1.0, "mil": 0.0254}[res[1]] / float(res[2])   # 1 単位の mm
    layers = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu}
    nets = {n.GetNetname(): n for n in board.GetNetsByName().values()}
    pt = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(float(x) * scale), pcbnew.FromMM(-float(y) * scale))
    n_seg = n_via = 0
    for net in find(find(routes, "network_out")[0], "net"):
        ni = nets[net[1]]
        for w in find(net, "wire"):
            path = find(w, "path")[0]
            layer, width, xy = path[1], float(path[2]) * scale, path[3:]
            pts = [pt(xy[k], xy[k + 1]) for k in range(0, len(xy), 2)]
            for a, b in zip(pts, pts[1:]):
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(a)
                t.SetEnd(b)
                t.SetWidth(pcbnew.FromMM(width))
                t.SetLayer(layers[layer])
                t.SetNet(ni)
                board.Add(t)
                n_seg += 1
        for v in find(net, "via"):
            d, drill = [float(x) / 1000 for x in re.findall(r"_(\d+):(\d+)_um", v[1])[0]]
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(pt(v[2], v[3]))
            via.SetWidth(pcbnew.FromMM(d))
            via.SetDrill(pcbnew.FromMM(drill))
            via.SetNet(ni)
            board.Add(via)
            n_via += 1
    return n_seg, n_via


EDGE_KEEPOUT = 0.15    # 外形の線の両側にこの幅の禁止帯。線とのすき間 0.15 と足して、ふちから 0.3 mm 以上


def edge_keepouts(board):
    zones = []
    for d in board.GetDrawings():
        if d.GetLayer() != pcbnew.Edge_Cuts or d.GetShape() != pcbnew.SHAPE_T_SEGMENT:
            continue
        a, b = d.GetStart(), d.GetEnd()
        dx, dy = b.x - a.x, b.y - a.y
        n = (dx * dx + dy * dy) ** 0.5
        if n == 0:
            continue
        h = pcbnew.FromMM(EDGE_KEEPOUT)
        ux, uy = dx / n * h, dy / n * h                  # 線の向き（端も h だけのばす）
        px, py = -uy, ux                                 # 直角の向き
        pts = [(a.x - ux + px, a.y - uy + py), (b.x + ux + px, b.y + uy + py),
               (b.x + ux - px, b.y + uy - py), (a.x - ux - px, a.y - uy - py)]
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowCopperPour(False)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET()
        ls.AddLayer(pcbnew.F_Cu)
        ls.AddLayer(pcbnew.B_Cu)
        z.SetLayerSet(ls)
        o = z.Outline()
        o.NewOutline()
        for x, y in pts:
            o.Append(int(x), int(y))
        board.Add(z)
        zones.append(z)
    return zones


def unrouted(board):
    board.BuildConnectivity()
    return board.GetConnectivity().GetUnconnectedCount(False)


def report_unrouted(board, path):
    """つながっていない所を DRC の報告から抜き出してファイルに書く"""
    rpt = path.with_suffix(".rpt")
    pcbnew.WriteDRCReport(board, str(rpt), pcbnew.EDA_UNITS_MILLIMETRES, False)
    lines = []
    for item in re.split(r"\n(?=\[)", rpt.read_text()):
        if item.startswith("[unconnected_items]"):
            lines.append(" / ".join(l.strip() for l in item.splitlines()[2:4]))
    path.write_text("\n".join(lines) + "\n")
    return lines


def cleanup(board):
    """長さ 0 の線、行き止まりの線、片側の層にしかつながっていないビアを消す（なくなるまでくり返す）"""
    before = unrouted(board)
    removed = 0
    while True:
        board.BuildConnectivity()
        c = board.GetConnectivity()
        tracks = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
        dead = [t for t in tracks if t.GetLength() == 0 or c.TestTrackEndpointDangling(t, False)]
        for v in [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]:
            pos, net = v.GetPosition(), v.GetNetCode()
            layers = {t.GetLayer() for t in tracks if t not in dead and t.GetNetCode() == net
                      and (t.GetStart() == pos or t.GetEnd() == pos)}
            if len(layers) < 2:
                dead.append(v)
        if not dead:
            break
        for t in dead:
            drop(board, t)
        removed += len(dead)
    assert unrouted(board) <= before, "掃除で配線が切れた"
    return removed


def gnd_pour(board):
    """表と裏の全面に GND のベタ（基板の外形に沿って、ふちから 0.3 mm 下げる）"""
    outline = pcbnew.SHAPE_POLY_SET()
    assert board.GetBoardPolygonOutlines(outline)
    gnd = board.GetNetsByName()["GND"]
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(gnd)
        z.Outline().AddOutline(outline.Outline(0))
        z.SetLocalClearance(pcbnew.FromMM(0.25))
        z.SetMinThickness(pcbnew.FromMM(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(pcbnew.FromMM(0.25))
        z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.3))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetAssignedPriority(0)
        board.Add(z)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())


def main(jar):
    WORK.mkdir(parents=True, exist_ok=True)
    set_rules()
    board = pcbnew.LoadBoard(str(PCB))
    # やり直しのときは前のベタと配線を消す（ベタが先。線を先に消すと pcbnew の Python からベタを扱えなくなる）
    for z in [board.GetArea(i) for i in range(board.GetAreaCount())]:
        drop(board, z)
    for t in list(board.GetTracks()):
        drop(board, t)
    keepouts = edge_keepouts(board)
    dsn, ses = WORK / "watch.dsn", WORK / "watch.ses"
    for k in range(3):
        ses.unlink(missing_ok=True)
        export_dsn(board, dsn)                  # いまの線も DSN に入るので、2 回目からは残りだけを配線する
        run_freerouting(jar, dsn, ses)
        for t in list(board.GetTracks()):
            drop(board, t)
        n_seg, n_via = import_ses(board, ses)
        left = unrouted(board)
        print(f"run {k + 1}: segments {n_seg}, vias {n_via}, unrouted {left}", flush=True)
        for line in report_unrouted(board, WORK / f"unrouted_{k + 1}.txt"):
            print("   ", line, flush=True)
        if not left:
            break
    for z in keepouts:
        drop(board, z)
    print("removed dangling", cleanup(board))
    gnd_pour(board)
    pcbnew.SaveBoard(str(PCB), board)
    left = unrouted(board)
    print("unrouted after pour", left)
    assert not left


if __name__ == "__main__":
    main(Path(sys.argv[1]))
