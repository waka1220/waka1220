"""GLB（バイナリの glTF）を、1 ファイルの glTF JSON（バッファを base64 で中に埋めこむ）に変える。

viewer/ のページは three.js の GLTFLoader でこの JSON を読む。
    python tools/glb2json.py cad/out/watch_assembly.glb viewer/assembly.json
"""
import base64
import json
import struct
import sys


def glb_to_json(src, dst):
    b = open(src, "rb").read()
    jl = struct.unpack_from("<I", b, 12)[0]
    j = json.loads(b[20:20 + jl])
    o = 20 + jl
    bl = struct.unpack_from("<I", b, o)[0]
    j["buffers"][0]["uri"] = "data:application/octet-stream;base64," + base64.b64encode(b[o + 8:o + 8 + bl]).decode()
    json.dump(j, open(dst, "w"), separators=(",", ":"))
    return [n.get("name") for n in j["nodes"] if n.get("name")]


if __name__ == "__main__":
    print(sys.argv[2], glb_to_json(sys.argv[1], sys.argv[2]))
