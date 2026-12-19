# 心拍ペブル v1（腕時計型）

2 台 1 組の腕時計。お互いの心拍を送り合い、相手の鼓動を振動（LRA）で感じる。画面は電子ペーパー、相手との距離は UWB で測る。

- マイコン: Seeed **XIAO ESP32S3 Plus**（ESP-NOW で 2 台が直接通信。ルーターもスマホも使わない）
- 心拍: **MAX30102** モジュール（緑、ピン 7 本が 1 列）
- 振動: **DRV2605L** ＋ LRA **Vybronics VG1040003D**
- 画面: 1.54 インチ電子ペーパー **GDEY0154D67**（200×200 白黒、SSD1681、24 ピン FPC）
- 距離: **M5Stamp UWB F**（QM33120W、FPC ケーブルでつなぐ）
- 電池: LiPo **402030**（3.7 V 220 mAh、保護回路付き。線を基板の裏に直接はんだ付け）
- ケース: 3D プリント（PETG）、Apple Watch のバンドが付く

ほかの人（や AI）が続きをやるときは、まずこのファイルと [`docs/setup.md`](docs/setup.md) を読む。
AI 向けの決まりごとは [`AGENTS.md`](AGENTS.md)（Claude Code は `CLAUDE.md` から同じものを読む）。

## いまの状態（2026-12-19）

| 項目 | 状態 |
|---|---|
| 回路・基板の設計 | 終わり。DRC は分かっている注意だけ（`python tools/drc.py`） |
| JLCPCB への注文 | **注文済み**。基板 5 枚＋上面の部品の実装、DHL、合計 $58.45 |
| ほかの部品 | 買っている途中。[`docs/buy_list.xlsx`](docs/buy_list.xlsx)（md 版は [`docs/buy_list.md`](docs/buy_list.md)） |
| 電子ペーパー | buy-lcd.com（Good Display の通販）で 3 枚買う予定。大学の予算で買うなら事務に確かめる |
| ケース | 設計は終わり。バンドの溝は試し刷りで合わせた。v1（はめ合いだけ）と v2（爪あり）を刷って比べる |
| ファームウェア | **まだ**（`firmware/` はない） |

## 次にやること

1. 部品が届いたら測る: MAX30102 モジュールの大きさとピンの位置、LiPo の厚さと線の長さ、電子ペーパーの FPC が 24 ピンか。
   違っていたら `cad/watch.py` の `SENSOR`・`SENS_ROW_Y`・`BATT` などを直してケースを作り直す。
2. 基板が届いたら手ではんだ付け: XIAO（U1）、SW1、J1 のソケット、電池の線（裏の J3）、LRA の線（裏の J5）、XIAO の VBAT の穴（裏から）。
   手順と注意は [`kicad/README.md`](kicad/README.md) の「基板を発注する前に確認すること」。
3. ファームウェア（Arduino / PlatformIO、ESP32-S3）: 電子ペーパー（GxEPD2、BUSY なし）→ 心拍（MAX30102）→ 振動（DRV2605L）→ ESP-NOW → UWB の順に 1 つずつ動かす。
   ピン割り当ては [`circuit/README.md`](circuit/README.md)。
4. 組み立てて、電池の持ちと心拍のノイズを見る。

## フォルダ

| フォルダ | 中身 | 読むもの |
|---|---|---|
| `circuit/` | 回路の説明（ピン割り当て・部品表・注意点）と、説明用の回路図（schemdraw） | `circuit/README.md` |
| `kicad/` | KiCad 7 のプロジェクトを作る Python。`watch/` がいまの基板。`jlc/` が JLCPCB に出したファイル | `kicad/README.md` |
| `cad/` | ケースと基板の 3D を作る Python（CadQuery）。`out/` に STL・STEP・GLB | `cad/README.md` |
| `docs/` | 買う部品のリスト、説明用の画像、[決めたことと理由](docs/decisions.md)、[環境の作り方](docs/setup.md) | |
| `tools/` | 確認用のスクリプト（DRC、3D ビューのファイル作り、全部まとめて確かめる `check_all.sh`、Ubuntu の準備 `setup_ubuntu.sh`） | このファイルの下 |
| `viewer/` | 回して見られる 3D と基板の図の Web ページ（three.js） | このファイルの下 |

石型（`pebble`、v0）と UWB 子基板（`kicad/uwb/`）のファイルは前の版で、いまは使っていない。

## すぐ試す

```
bash tools/setup_ubuntu.sh      # Ubuntu 24.04 なら道具を全部入れる（ほかの OS は docs/setup.md）
bash tools/check_all.sh         # ケースの干渉チェック・基板の干渉チェック・DRC をまとめて走らせる（2 分くらい）
cd viewer && python3 -m http.server 8000   # → ブラウザで http://localhost:8000/
```

`viewer/` のページは `fetch` で JSON を読むので、ファイルをダブルクリックで開くと 3D が出ない。必ず上のようにサーバーを立てて開く。
three.js は cdn.jsdelivr.net から読むので、ネットにつながっている必要がある。
