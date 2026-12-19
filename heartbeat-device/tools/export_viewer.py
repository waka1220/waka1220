"""viewer/ のページが読むファイルを作りなおす（基板の表・裏の SVG、3D の JSON、回路図の SVG）。

先に cad/watch.py と cad/watch_pcb3d.py を走らせて cad/out/*.glb を新しくしておく。
    python tools/export_viewer.py
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from glb2json import glb_to_json  # noqa: E402

PCB = ROOT / "kicad" / "watch" / "watch.kicad_pcb"
OUT = ROOT / "kicad" / "out"
VIEW = ROOT / "viewer"
COMMON = ["--exclude-drawing-sheet", "--page-size-mode", "2"]


def svg(layers, dst, mirror=False):
    cmd = ["kicad-cli", "pcb", "export", "svg", "--layers", layers, *COMMON, "-o", str(dst), str(PCB)]
    if mirror:
        cmd.insert(4, "--mirror")
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return dst.read_text()


OUT.mkdir(exist_ok=True)
top = svg("F.Cu,F.SilkS,F.Fab,Dwgs.User,Edge.Cuts", OUT / "watch_top.svg")
(VIEW / "pcb_main.svg").write_text(top[top.index("<svg"):])

# 裏は鏡に映した向き（裏から見た向き）。シルク（色 E8B2A7）を銅の上に描くため、最後へ移す
bot = svg("B.Cu,B.SilkS,B.Fab,Edge.Cuts", OUT / "watch_bottom.svg", mirror=True)
pat = re.compile(r'<g style="[^"]*E8B2A7[^"]*"[^>]*>.*?</g>\s*', re.S)
silk = pat.findall(bot)
bot = pat.sub("", bot)
i = bot.rindex("</svg>")
bot = bot[:i] + "".join(silk) + bot[i:]
(OUT / "watch_bottom.svg").write_text(bot)
(VIEW / "pcb_back.svg").write_text(bot[bot.index("<svg"):])

for glb, js in (("watch_assembly.glb", "assembly.json"), ("watch_pcb_assembly.glb", "pcb_assembly.json")):
    print(js, glb_to_json(ROOT / "cad" / "out" / glb, VIEW / js))
# 回路図: KiCad の回路図（kicad/watch/watch.kicad_sch）を SVG にして kicad/watch/watch.svg に置き、viewer にも写す
subprocess.run(["kicad-cli", "sch", "export", "svg", "-o", str(PCB.parent), str(PCB.with_suffix(".kicad_sch"))],
               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
sch = (PCB.parent / "watch.svg").read_text()
(VIEW / "schematic.svg").write_text(sch[sch.index("<svg"):])
print("viewer/ を更新した。見るには: cd viewer && python -m http.server 8000 → http://localhost:8000/")
