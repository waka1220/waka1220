# 環境の作り方（同じことをほかの PC・ほかの人・ほかの AI でやるために）

このプロジェクトは、ほぼ全部を **Python のスクリプト**で作っている。手で KiCad や CAD を操作して作った部分はない。
なので、下の道具をそろえてスクリプトを走らせれば、だれがやっても同じファイルができる（Freerouting の自動配線だけは毎回少し変わる）。

## 使っている道具とバージョン

これまでの作業は Claude Code のクラウド環境（Ubuntu 24.04）で、次のバージョンで動かした。

| 道具 | バージョン | 何に使う | 必要なスクリプト |
|---|---|---|---|
| Python | 3.13（3.10〜3.13 なら動くはず） | 全部 | |
| **KiCad** | **7.0.11**（Python の `pcbnew` と `kicad-cli` も） | 基板の配置・配線・DRC・ガーバー・SVG | `kicad/*.py`、`tools/drc.py`、`tools/export_viewer.py` |
| **CadQuery** | **2.8.0**（pip、OCP 7.9） | ケースと基板の 3D、干渉チェック | `cad/*.py` |
| schemdraw | 0.23 | 説明用の回路図 | `circuit/schematic.py` |
| openpyxl | 3.1 | 買う部品のリスト（Excel） | なし（xlsx を開いて直すだけなら Excel でよい） |
| Java | 21 | Freerouting（自動配線）を動かす | `kicad/route_watch.py`（配線をやり直すときだけ） |
| Freerouting | 2.1.0（jar） | 自動配線 | 同上 |

- KiCad は **7 系**を使う。8 / 9 でもファイルは開ける（自動で変換される）が、スクリプトの `pcbnew` の書き方が 7 用なので、
  8 / 9 でスクリプトを走らせると動かないところが出るかもしれない（確かめていない）。
- `pcbnew` と `cadquery` を同じスクリプトで使うことはない。なので、KiCad 付属の Python と、CadQuery を入れた Python が別々でもよい。
- 基板の 3D（`cad/watch_pcb3d.py`）は KiCad を使わず、`kicad/out/watch_pcb_geometry.json` を読む。この JSON は `kicad/gen_pcb.py` が書く。

## Ubuntu 24.04（いちばん簡単）

```
git clone https://github.com/waka1220/waka1220.git
cd waka1220/heartbeat-device
git checkout claude/sleepy-rubin-esxd75      # 作業中のブランチ（main にまだ入っていない）
bash tools/setup_ubuntu.sh                   # apt で KiCad 7・Java 21、.venv に CadQuery など、Freerouting の jar
PY=.venv/bin/python bash tools/check_all.sh  # 「ぜんぶ OK」が出れば同じ環境になっている
```

Ubuntu 24.04 の apt の KiCad はちょうど 7.0.11。`.venv` は `--system-site-packages` で作るので、apt の `pcbnew` も `cadquery` も同じ Python から使える。
（`setup_ubuntu.sh` は、このクラウド環境で中の手順を 1 つずつ確かめたが、まっさらな Ubuntu で通しては走らせていない。）

## Windows / macOS

1. **KiCad 7.0.x** を公式サイト（kicad.org の「Download」→ 古い版）から入れる。
2. **KiCad 用の Python**（`pcbnew` が入っている）で `kicad/` と `tools/drc.py` を走らせる。
   - Windows: スタートメニューの「KiCad 7.0 Command Prompt」を開くと、`python` が KiCad 付属のものになる。
   - macOS: `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3`
   - （場所は KiCad の版や入れ方で違うことがある）
   - `kicad-cli` も同じところに入っている（Windows はそのコマンドプロンプトから、macOS は `/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`）。
3. **ふつうの Python**（3.10〜3.13）に CadQuery を入れて `cad/` を走らせる:
   ```
   python -m venv .venv
   .venv\Scripts\activate            # macOS は source .venv/bin/activate
   pip install cadquery==2.8.0 schemdraw==0.23 openpyxl
   ```
4. 自動配線をやり直すなら Java 21 と Freerouting の jar（下）。
5. まとめて確かめる（Git Bash や macOS のターミナルで）:
   `PY=.venv/bin/python KPY=<KiCad の python> bash tools/check_all.sh`

## Freerouting（自動配線をやり直すときだけ）

いまの基板は配線が終わっていて git に入っている。部品の配置を変えたときだけ要る。

```
curl -L -o tools/freerouting-2.1.0.jar https://github.com/freerouting/freerouting/releases/download/v2.1.0/freerouting-2.1.0.jar
cd kicad && python route_watch.py ../tools/freerouting-2.1.0.jar
```

jar は 67 MB あるので git には入れない（`.gitignore` 済み）。手順の続きと注意は `kicad/README.md`。

## Claude Code のクラウド環境（claude.ai/code）で続けるとき

これまでの作業はこれでやった。別の人が自分のアカウントで同じようにやるときは:

1. claude.ai/code で新しい環境を作り、このリポジトリ（`waka1220/waka1220`）を付ける。ブランチは `claude/sleepy-rubin-esxd75`。
2. **ネットワーク**は「制限あり」にして、パッケージのサイト（PyPI など）を許可する。加えて、使ったホストは次のとおり（要るものだけでよい）:

   | ホスト | 何のため |
   |---|---|
   | `cdn.jsdelivr.net`、`cdnjs.cloudflare.com` | viewer の three.js を試すとき |
   | `www.switch-science.com`、`doc.switch-science.com` | 部品の値段・在庫・資料 |
   | `docs.m5stack.com`、`static-cdn.m5stack.com`、`m5stack-doc.oss-cn-shenzhen.aliyuncs.com` | M5Stamp UWB の資料 |
   | `akizukidenshi.com` | 秋月電子（12/17 はメンテナンス中の画面しか返さなかった） |
   | `www.laskakit.cz` | 電子ペーパーの資料 |
   | `www.naist.jp` | 大学の規則の PDF |

   github.com は最初から使える。Amazon・Digi-Key・Mouser・AliExpress・JLCPCB・LCSC・Seeed の files サーバーはこの環境からは開けなかった
   （値段や型番は、人がスクショや URL を貼って AI に渡した）。
3. **セットアップスクリプト**（環境の設定に入れる。root で動くので sudo は要らない）。KiCad 7 と Java 21 が最初から入っていない環境なら:
   ```
   apt-get update && apt-get install -y kicad openjdk-21-jre-headless poppler-utils
   pip install cadquery==2.8.0 schemdraw==0.23 openpyxl
   ```
   これまでの環境では KiCad 7.0.11・Java 21・LibreOffice が最初から入っていて、CadQuery などは pip で足した。
4. 最初に AI に「`heartbeat-device/README.md` と `AGENTS.md` を読んで、`tools/check_all.sh` を走らせて」と頼む。

## 3D と基板の図を見る（viewer）

```
cd viewer && python3 -m http.server 8000
```
ブラウザで http://localhost:8000/ （ケースの 3D と回路図）と http://localhost:8000/pcb.html （基板の表・裏の図と、部品を載せた 3D）。
設計を変えたら `python tools/export_viewer.py` で作り直す（先に `cad/watch.py` と `cad/watch_pcb3d.py` を走らせる）。

同じページは claude.ai のアーティファクト（持ち主だけが見られる）にも上げてある。人に見せるときは、持ち主がアーティファクトの共有を開くか、`viewer/` をそのまま渡す。

## うまくいかないとき

| 症状 | 原因と直し方 |
|---|---|
| `import pcbnew` でエラー | KiCad 付属の Python で走らせていない。上の「KiCad 用の Python」を使う |
| `gen_kicad.py` のあと `kicad/watch/watch.kicad_pro` が git で変更ありになる | `gen_kicad.py` がこのファイルを最小のものに上書きし、配線のルール（線幅・すき間・ネットクラス）が消える。`git checkout kicad/watch/watch.kicad_pro` で戻す |
| `gen_pcb.py --watch` のあと配線が全部消えた | そういうもの（配置だけを作る）。`kicad/README.md` の手順で配線を写しなおすか、`git checkout kicad/watch/watch.kicad_pcb` で戻す |
| `cad/` を走らせると STEP・GLB が git で変更ありになる | 中の日付が変わるだけ。形を変えていなければ `git checkout cad/out` |
| viewer の 3D が出ない | ファイルをダブルクリックで開いている。`python3 -m http.server` で開く。ネットにつながっていないと three.js が読めない |
