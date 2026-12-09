# 心拍ペブル — KiCad プロジェクト

## 腕時計型 v1: `watch/watch.kicad_pro`（いまの版）

メイン基板 1 枚。DWM3000 を直付けにして UWB 子基板をやめた。ライブラリは親フォルダの `pebble.kicad_sym` / `pebble.pretty` を共有する。

```
python gen_kicad.py         # 回路図（watch/watch.kicad_sch と、前の版の pebble / uwb）
python gen_pcb.py --watch   # 基板（watch/watch.kicad_pcb）→ out/watch_pcb_geometry.json
cd ../cad && python watch_pcb3d.py   # 基板の 3D と、ケース（watch.py）との干渉チェック
```

- 外形 35.4×41.4 mm（ケースの内側より 0.3 mm 小さい角 R2.2 の四角）、板厚 1.0 mm。座標は `cad/watch.py` と同じ（KiCad 上では (100 + x, 100 − y) mm）。
  X = バンドの方向（USB-C は +X の端面）、Y = 腕に沿う方向。
- **UWB アンテナの下は基板なし**: DWM3000 のアンテナ側 10 mm（+X）の下と、その先の角（x ≥ 8.2, y ≥ 3.6）を切り欠いた。
- **電池の上（-Y 側の列）は裏に何も出さない**: 基板と断熱フォームの間は 0.2 mm。画面用ソケット J6 は SMD（`PinSocket_1x04_P2.54mm_Vertical_SMD_Pin1Left`、低背 5 mm 品）にした。
  XIAO の BAT+ / BAT−（U1 15/16）のスルーホールのはんだだけは裏に来るので、平らに仕上げる。
- 裏（センサー・LRA の上）: DRV2605L（U2）と C7–C9、LRA のパッド J5、センサーの線のパッド J1（5 本: VIN SCL SDA INT GND、2.0 mm ピッチ）。
- 上面: XIAO（U1）、DWM3000（U3）と R6・C5・C6、J6、電源スイッチ SW1（レバーを +Y の側面へ）、電池のパッド J3、R1–R5・C4。
- **電池はコネクタなし**: プラグを切って、線を -X の辺の切り欠きから上げ、J3 の +（赤）/ −（黒）にはんだ付けする。
- ねじ穴 H1 (-7.6, 1.5)、H2 (13.0, 1.2)。H2 は UWB アンテナのそばなので樹脂ねじにする。
- 配線はまだ（ラッツネストだけ）。

DRC（KiCad 7 の pcbnew で確認）で残るのは次だけ。どれも分かっていて置いている:
- H1・H2 のコートヤードが J6 / DWM3000 / XIAO のコートヤードに重なる（ねじ頭 φ3.8 と実際のパッドの間は 0.5 mm ある）
- H2 が DWM3000 のフットプリントのキープアウトの中（穴は銅なし・樹脂ねじ）
- シルクのはみ出し・重なり、R/C の記号の文字が 0.6 mm（見た目だけ）

## 石型 v0（前の版）: `pebble.kicad_pro` + `uwb/`

`pebble.kicad_pro` を KiCad で開く（KiCad 7 形式。8 / 9 で開くと自動で変換される）。

| ファイル | 中身 |
|---|---|
| `pebble.kicad_sch` | 回路図 |
| `pebble.kicad_sym` | XIAO ESP32C3 のシンボル（プロジェクト専用） |
| `pebble.pretty/XIAO_ESP32C3_THT.kicad_mod` | XIAO のフットプリント（**仮**） |
| `sym-lib-table` / `fp-lib-table` | 上の 2 つをプロジェクトライブラリ `pebble` として登録 |
| `pebble_schematic.pdf` / `.svg` | 回路図の書き出し |
| `uwb/` | UWB 子基板（2 段目）の KiCad プロジェクト `uwb.kicad_pro` と PDF / SVG |
| `gen_kicad.py` | 上のファイルを生成するスクリプト（`python gen_kicad.py`） |
| `pebble.kicad_pcb` / `uwb/uwb.kicad_pcb` | 基板レイアウト（部品の配置・外形・穴まで。**配線はまだ**） |
| `gen_pcb.py` | 基板レイアウトを生成するスクリプト（`python gen_pcb.py`、先に `gen_kicad.py`） |
| `out/pcb_geometry.json` | 基板の外形・パッド・部品位置。`../cad/pcb3d.py` が読んで 3D にする |

> `gen_kicad.py` を再実行すると回路図は上書きされる。KiCad 上で手で編集し始めたら、スクリプトは使わない。

## ネット

| ネット | つながる部品 |
|---|---|
| +3V3 | U1.12(3V3), U2.10/6(VDD), U2.5(EN), C8, C9, J1.1(VIN), J6.2(VCC), J7.1, R1–R3 |
| GND | U1.13, U1.16(BAT−), U2.8, U2.4(IN/TRIG), C4, C7–C9, J1.7, J6.1, J7.2, J8.4, J3.2, R5 |
| SDA | U1.5(D4), U2.3, J1.3, J6.4, R1 |
| SCL | U1.6(D5), U2.2, J1.2, J6.3, R2 |
| PPG_INT | U1.3(D2), J1.4(INT), R3 |
| VBAT_SENSE | U1.2(D1/A1), R4, R5, C4 |
| UWB_SCK | U1.9(D8), J7.3 |
| UWB_MISO | U1.10(D9), J7.4 |
| UWB_MOSI | U1.11(D10), J8.1 |
| UWB_CS | U1.4(D3), J8.2 |
| UWB_IRQ | U1.8(D7), J8.3 |
| VBAT_RAW | J3.1(電池+), SW1.2(コモン) |
| VBAT_SW | SW1.1, U1.15(BAT+), R4 |
| DRV_REG | U2.1(REG), C7 |
| LRA+ / LRA− | U2.7(OUT+) / U2.9(OUT−), J5.1 / J5.2（裏の LRA パッド） |

`kicad-cli sch export netlist` で確認済み（意図しない未接続なし）。

## フットプリント

| 記号 | フットプリント |
|---|---|
| U1 | `pebble:XIAO_ESP32C3_SMD`（ふちのパッドで直接はんだ付け。15/16 = 裏の BAT+ / BAT− の真下のスルーホール φ1.2）|
| U2 | `Package_SO:VSSOP-10_3x3mm_P0.5mm`（DRV2605L、上面。OUT+/OUT− 側を LRA に向ける）|
| J5 | `pebble:LRA_Pads_SMD`（**裏**。2.0×1.6 mm のパッド 2 つ、3 mm 間隔。LRA の線をはんだ付け）|
| C7, C8 / C9 | 0603 / 0805（U2 のすぐそば）|
| R1–R5 / C4 | 0603 (1608 Metric) |
| J1 | `PinHeader_1x07_P2.54mm`（MAX30102 モジュールを基板の真下にピンヘッダで吊る。樹脂スペーサー 2.5 mm）|
| J6 | `PinSocket_1x04_P2.54mm`（高さ 8.5 mm の標準ソケット。OLED のピン列の真下、ピン順も OLED と同じ GND VCC SCL SDA。OLED に下向きのロングピンヘッダを付け、上シェルを閉じると刺さる）|
| J7, J8 | `PinSocket_1x04_P2.54mm`（UWB 子基板用。実物は低背ソケットを使う。2 列は y 方向に 23 mm 離す）|
| J3 | `JST_PH_B2B-PH-K`（LiPo のコネクタに合わせて変更）|
| SW1 | `SW_SPDT_PCM12`（基板の**裏**、平らな端。レバーは USB-C の下から端面へ）|

## 基板を発注する前に確認すること

1. **XIAO のフットプリントは仮**。ピン位置を Seeed 公式の KiCad ライブラリ（Seeed Studio XIAO Series）と照合するか、公式のものに差し替える。
   公式ライブラリには裏の BAT パッドが入っていないので、**15/16 のスルーホール位置は Seeed フォーラムの DXF か実物で合わせる**（今は USB 側寄りの仮位置）。
   XIAO を載せたあと、メイン基板の裏からこの穴にはんだを流し込んで XIAO のパッドとつなぐ。
2. **J3 のコネクタ**は手元の LiPo のコネクタ（JST PH 2.0 / 1.25 mm など）に合わせる。
3. **U2 の向き**: 1 ピンの印（VSSOP の丸いくぼみ）を確かめてから載せる。OUT+/OUT−（7・9 ピン）が LRA 側（+x）。
4. **MAX30102 モジュールのプルアップ 3 個（472）を外す**。R1–R3 が 3.3 V へのプルアップを担当する。
5. **OLED のピン順**（GND VCC SCL SDA）は OLED 基板のシルクで確認する。VCC と GND が逆の基板なら J6 のネットを入れ替える。
   OLED のピンヘッダは**ロングピン**に付け替え、樹脂部（2.5 mm）から下を約 9.5 mm にする。ソケットに 3〜4 mm 入る長さ。ピンの位置（x = -4.4）も実物で確かめる。
6. **J1 のピン順**: センサーを裏返して吊るので、モジュールのピン 1 がどちらの端に来るか実物で確かめる。逆なら J1 の番号を逆順にする。
7. **XIAO の充電電流**（基板ではなく XIAO 側の改造）: 電流設定抵抗 2.7 kΩ を付け替えるかどうかは、電池の容量と最大充電電流がわかってから決める（200 mAh なら 10 kΩ で約 100 mA）。詳しくは `../circuit/README.md` の注意点 7。

## UWB 子基板（`uwb/`）

| ネット | つながる部品 |
|---|---|
| +3V3 | P1.1, U3.5/6/7 (VDDAON, VDD3V3), R6, C5, C6 |
| GND | P1.2, P2.4, U3.8/16/21/23/24 (VSS), U3.2 (WAKEUP), C5, C6 |
| UWB_SCK | P1.3, U3.20 |
| UWB_MISO | P1.4, U3.19 |
| UWB_MOSI | P2.1, U3.18 |
| UWB_CS | P2.2, U3.17, R6 |
| UWB_IRQ | P2.3, U3.22 |

- シンボルは KiCad 公式の `RF_Module:DWM3000`（中身は DWM1000 と同じピン配置）、フットプリントは `RF_Module:DWM1000`。
  KiCad のライブラリでは DWM3000 は DWM1000 とピン互換として扱われているが、**発注前に Qorvo の DWM3000 データシートでピン表を確認する**。
- フットプリントには、アンテナ側に「銅箔禁止」のキープアウトが入っている。子基板はアンテナ部分の手前で終わる形にする。

## 基板レイアウト（配置まで）

```
python gen_kicad.py      # 回路図
python gen_pcb.py        # 基板（配置・外形・穴）→ out/pcb_geometry.json
cd ../cad && python pcb3d.py   # 基板の 3D（out/pcb_assembly.glb / .step）と、ケースとの干渉チェック
```

- **メイン基板**: 中板と同じ楕円（64×50 mm、USB-C 側を平らにカット）、板厚 1.0 mm。下シェルのボス 4 本に M2 で留める
  （(-10, ±13.5) と (8, ±16.5)）。穴はねじ用だけ（LRA の線は裏の J5 に直接つなぐので、線を通す穴は要らなくなった）。
- **UWB 子基板**: 17.5×28 mm。J7/J8 に P1/P2 を挿し、(17.5, ±11.5) の M2 スペーサー 2 本で留める。DWM3000 のアンテナ部は基板から張り出す。
- 座標はケースの CAD と同じ（KiCad 上では (100 + x, 100 − y) mm）。部品を KiCad で動かしたら、`gen_pcb.py` の数値も同じに直すか、スクリプトを使うのをやめる。
- 配線はまだ。KiCad で開くとラッツネスト（つながるべきピン同士の線）が出る。
- 画面は線を使わない: OLED のロングピンが真下の J6 に刺さる。上シェルを外せば抜ける。
- 部品に付いている線は 2 組だけ: 電池→J3（上面）、LRA→J5（裏、LRA のすぐ横）。`pcb3d.py` はこれらの通り道まで描き、ケース・部品・線どうしがぶつからないことを確かめている。
- ハプティクドライバ DRV2605L（U2）は基板に直接実装。(19, 0) の上面、UWB 子基板の下で LRA の真上あたり。OUT+/OUT− から裏の J5 まではビアで数 mm。
- 電池は x = -26.2〜-6.2 で、-x 側の角の分だけ下シェルのリップを逃がしてある。
- 心拍センサーと LRA は底面（手のひらに当たる面）。センサーは基板の真下に部品面を下にして、J1 のピンヘッダで吊る。ピンはセンサーの部品面で面一に切る。
- 電池は XIAO の上に厚さ 1 mm の断熱フォーム（独立気泡 PE、両面粘着）で載せる。線は電池の -y の端から出て、すぐ横の J3 に刺さる。
- LRA の線は J5 に届く長さ（5 mm くらい）に切ってからはんだ付けする。
