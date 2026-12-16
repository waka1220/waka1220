"""
腕時計の基板（watch/watch.kicad_pcb）を自動配線する。

    python gen_pcb.py --watch                    # 部品の配置（配線なし）
    python route_watch.py path/to/freerouting.jar # 配線 + GND ベタ
    python gen_jlc.py                            # ガーバー・ドリル・BOM・CPL

1. 配線ルールを決める（JLCPCB の 2 層の標準で余裕をもって作れる値）
   - 信号 0.2 mm、電源と GND 0.3 mm、すき間 0.15 mm、ビア 0.6 / 0.3 mm
2. Specctra DSN に書き出し、Freerouting（https://github.com/freerouting/freerouting）で配線する
3. 結果（.ses）を読んで基板に線とビアを入れ、表と裏に GND のベタを敷く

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

TRACK, POWER_TRACK, CLEAR, VIA_D, VIA_DRILL = 0.2, 0.3, 0.15, 0.6, 0.3
POWER = ["GND", "+3V3", "VBAT_RAW", "VBAT_SW", "EPD_SW", "LRA+", "LRA-"]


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
    assert pcbnew.ExportSpecctraDSN(board, str(dsn))
    t = dsn.read_text()
    # KiCad の DSN は全部のネットを 1 つのクラスにまとめるので、電源のクラスを足す
    m = re.search(r'\(class kicad_default ""(.*?)\(circuit', t, re.S)
    nets = m.group(1).split()
    quoted = {n.strip('"'): n for n in nets}
    power = [quoted[n] for n in POWER if n in quoted]
    rest = [n for n in nets if n not in power]
    um = lambda v: f"{v * 1000:g}"
    rule = lambda w: f"(rule (width {um(w)}) (clearance {um(CLEAR)}))"
    via = f'(circuit (use_via "Via[0-1]_{um(VIA_D)}:{um(VIA_DRILL)}_um"))'
    start = t.index("(class kicad_default")
    end = t.index("\n", t.index("))", t.index("(rule", start)) + 2)
    block = (f'    (class kicad_default "" {" ".join(rest)}\n      {via}\n      {rule(TRACK)}\n    )\n'
             f'    (class Power {" ".join(power)}\n      {via}\n      {rule(POWER_TRACK)}\n    )\n')
    t = t[:start] + block.lstrip() + t[end:]
    # ルール全体のすき間もそろえる
    t = re.sub(r"\(clearance \d+(\.\d+)?\)", f"(clearance {um(CLEAR)})", t)
    dsn.write_text(t)


def run_freerouting(jar, dsn, ses):
    cmd = ["java", "-jar", str(jar), "-de", str(dsn), "-do", str(ses), "-mp", "200",
           "--gui.enabled=false", "--api_server.enabled=false",
           "--usage_and_diagnostic_data.disable_analytics=true"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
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
    for t in list(board.GetTracks()):           # やり直しのときは前の配線を消す
        board.Remove(t)
    for z in list(board.Zones()):
        board.Remove(z)
    dsn, ses = WORK / "watch.dsn", WORK / "watch.ses"
    ses.unlink(missing_ok=True)
    export_dsn(board, dsn)
    run_freerouting(jar, dsn, ses)
    n_seg, n_via = import_ses(board, ses)
    gnd_pour(board)
    pcbnew.SaveBoard(str(PCB), board)
    print(f"segments {n_seg}, vias {n_via}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
