# AI（Claude Code など）が続きをやるときの決まりごと

心拍ペブル v1（腕時計型、2 台 1 組で心拍を送り合う）の設計リポジトリ。最初に次を読む:
1. `README.md`（いまの状態・次にやること・フォルダ）
2. `docs/decisions.md`（決めたことと理由。決め直す前に読む）
3. 触る部分の README（`circuit/README.md`、`kicad/README.md`、`cad/README.md`）
4. 環境が整っているかは `bash tools/check_all.sh`（`docs/setup.md`）

## 話し方

- 持ち主は日本語で話す。**返事も文書も日本語**。専門用語はなるべく使わず、使うときは一言で説明する。短く、結論から。
- 持ち主はスマホと PC の両方で読む。表は列を少なめに。
- 人を指すときは名前から性別を決めつけない（「その人」「they」）。
- 持ち主のメールアドレス・名前・住所などの個人情報は、ファイルにも外のサービスへのリクエストにも入れない（スクショに写っていても書き写さない）。

## 確かめていないことを書かない

- **部品の型番・LCSC の番号・値段・在庫・寸法を作らない。** 見たページ・データシート・持ち主のスクショにあったものだけ書く。
  確かめられなかったら「未確認」「要実測」と書いて、どう確かめるかを添える。
- 部品の向き・ピン順・大きさは、実物で測るまでは仮。仮の値は変数のコメントに「要実測」と書いてある。
- 「動いた」「OK」は、スクリプトを走らせて確かめたときだけ言う。走らせていないなら走らせていないと書く。

## 座標と単位

- 単位は mm。**X = バンドの方向（+X が USB-C の端）、Y = 腕に沿う方向（+Y がセンサー・LRA の列、-Y が電池の列）**、Z = 裏ぶたの面（手首側）が 0。
- KiCad の上では (100 + x, 100 − y)。`cad/watch.py` と `kicad/gen_pcb.py` は同じ座標を使う（`W_*` の定数と `watch.py` の部品の箱）。
- 部品を動かすときは両方を合わせる。`cad/watch_pcb3d.py` が「watch.py の部品の箱と KiCad のずれ」を出すので、0.6 mm 未満にする。

## スクリプトの流れと落とし穴

```
circuit/schematic.py           説明用の回路図（schemdraw）→ circuit/schematic.svg/png
kicad/gen_kicad.py             KiCad の回路図・シンボル・フットプリント（watch / pebble / uwb）
kicad/gen_pcb.py --watch       基板の配置（配線なし）→ watch/watch.kicad_pcb、out/watch_pcb_geometry.json
kicad/route_watch.py <jar>     Freerouting で自動配線＋GND ベタ
kicad/patch_xiao_s3p.py <old>  前の配線を写して XIAO S3 Plus のまわりだけ直す（いまの基板はこれで作った）
kicad/gen_jlc.py               JLCPCB に出すガーバー zip・BOM・CPL → jlc/
cad/watch.py                   ケース＋干渉チェック → cad/out/watch_*.stl/step/glb
cad/watch_pcb3d.py             基板の 3D とケースの干渉チェック → cad/out/watch_pcb_assembly.*
tools/drc.py                   DRC（分かっている注意以外が出たら失敗）
tools/export_viewer.py         viewer/ の SVG・JSON・回路図を作り直す
tools/check_all.sh             ケース・基板・DRC をまとめて確かめる
```

- **`gen_pcb.py --watch` は配線を消す。** 配線済みの `kicad/watch/watch.kicad_pcb` は git にしかない。配置を変えるとき以外は走らせない。
  走らせたら `kicad/README.md` の手順（`patch_xiao_s3p.py` で前の配線を写す、または `route_watch.py`）で配線を戻し、`tools/drc.py` で 0 件を確かめる。
- **`gen_kicad.py` は `kicad/watch/watch.kicad_pro` を上書きして配線のルールを消す。** 走らせたら `git checkout kicad/watch/watch.kicad_pro` で戻す（回路図 `.kicad_sch` の変更だけ残す）。UUID は決まった値なので、回路図の差分は中身の変更だけになる。
- Freerouting は毎回結果が違う。できた基板を git に入れて固定している。
- `cad/` を走らせると STEP・GLB は日付だけ変わる。形を変えていなければ `git checkout cad/out` で戻してからコミットする。
- 生成したファイル（`kicad/jlc/`、`kicad/out/*.svg`、`kicad/watch/watch.svg`、`cad/out/`、`viewer/`）も git に入れている。もとのスクリプトを直したら作り直して一緒にコミットする。
- `kicad/README.md` の「ネット」「フットプリント」の表と「基板を発注する前に確認すること」の 2・5 番には、石型 v0 のころの内容（OLED の J6、JST の J3 など）が残っている。いまの基板の本当の姿は `kicad/watch/` と `circuit/README.md`。
- `pebble` の名前が付いたファイル（`cad/pebble.py`、`cad/pcb3d.py`、`kicad/pebble.*`、`kicad/uwb/`）は前の版。直さない、消さない（ライブラリ `pebble.kicad_sym` / `pebble.pretty` は腕時計型でも使っている）。

## 基板はもう注文してある

- JLCPCB に**注文済み**（$58.45）。`kicad/watch/` と `kicad/jlc/` を変えると、届く基板と合わなくなる。
- 基板を変える提案は、作り直しの費用（もう一度 $50〜60 くらい）と、届く基板でできる代わりの方法（ジャンパー線、部品を付けない など）も一緒に出す。
- ケース（`cad/watch.py`）は刷り直せばよいので、実物に合わせて自由に直してよい。

## 変えるときの手順

1. 直す（寸法はスクリプトの定数を変える。KiCad や CAD を手で開いて直したら、そのファイルにスクリプトを使うのをやめる、と README に書く）。
2. `bash tools/check_all.sh` が「ぜんぶ OK」になるまで直す。
3. 見た目が変わるなら `python tools/export_viewer.py`。
4. README・`docs/decisions.md`・`docs/buy_list.*` のうち関係するものを直す。
5. コミットメッセージは日本語で 1 行（何をなぜ）。例: 「電池の線のパッドを 0.5 mm 下へ（ケースの壁に当たるため）」

## ファームウェア（まだない）

作るなら `firmware/`（Arduino か PlatformIO、ボードは XIAO ESP32S3）。ピン割り当ては `circuit/README.md` の表がすべて。
- 電子ペーパー: GxEPD2 の `GxEPD2_154_GDEY0154D67`（`src/gdey/` にある。旧型 GDEH0154D67 なら `GxEPD2_154_D67`）。BUSY は -1（つないでいない）なので、書き換えのあとは決まった時間待つ。
- 心拍: MAX30102（I²C 0x57）、INT はつないでいないので FIFO を一定の間隔で読む。
- 振動: DRV2605L（I²C 0x5A）、LRA モードで自動キャリブレーションしてから RTP で拍を出す。
- 通信: ESP-NOW。距離は M5Stamp UWB F（SPI、SCK・MOSI は電子ペーパーと共用、CS で切り替え）。
- 電池電圧: A1（GPIO2）、220k/220k の分圧で ÷2。
