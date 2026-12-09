# 心拍ペブル v0 — KiCad プロジェクト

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
| +3V3 | U1.12(3V3), J5.1(VIN), J1.1(VIN), J6.2(VCC), J7.1, R1–R3 |
| GND | U1.13, U1.16(BAT−), J5.2, J1.7, J6.1, J7.2, J8.4, J3.2, R5, C4 |
| SDA | U1.5(D4), J5.4, J1.3, J6.3, R1 |
| SCL | U1.6(D5), J5.3, J1.2, J6.4, R2 |
| PPG_INT | U1.3(D2), J1.4(INT), R3 |
| VBAT_SENSE | U1.2(D1/A1), R4, R5, C4 |
| UWB_SCK | U1.9(D8), J7.3 |
| UWB_MISO | U1.10(D9), J7.4 |
| UWB_MOSI | U1.11(D10), J8.1 |
| UWB_CS | U1.4(D3), J8.2 |
| UWB_IRQ | U1.8(D7), J8.3 |
| VBAT_RAW | J3.1(電池+), SW1.2(コモン) |
| VBAT_SW | SW1.1, U1.15(BAT+), R4 |

`kicad-cli sch export netlist` で確認済み（意図しない未接続なし）。

## フットプリント

| 記号 | フットプリント |
|---|---|
| U1 | `pebble:XIAO_ESP32C3_SMD`（ふちのパッドで直接はんだ付け。15/16 = 裏の BAT+ / BAT− の真下のスルーホール φ1.2）|
| J5 | `PinHeader_1x05_P2.54mm`（Adafruit DRV2605L モジュールへ線を出すパッド。LRA はモジュールのモーター端子へ直接）|
| R1–R5 / C4 | 0603 (1608 Metric) |
| J1 | `PinHeader_1x07_P2.54mm`（MAX30102 モジュールを基板の真下にピンヘッダで吊る。樹脂スペーサー 2.5 mm）|
| J6 | `JST_SH_BM04B-SRSS-TB`（Qwiic / STEMMA QT 縦型。GND 3V3 SDA SCL。OLED 側は Qwiic ケーブルの片側をピンにはんだ付け）|
| J7, J8 | `PinSocket_1x04_P2.54mm`（UWB 子基板用。実物は低背ソケットを使う。2 列は y 方向に 23 mm 離す）|
| J3 | `JST_PH_B2B-PH-K`（LiPo のコネクタに合わせて変更）|
| SW1 | `SW_SPDT_PCM12`（基板の**裏**、平らな端。レバーは USB-C の下から端面へ）|

## 基板を発注する前に確認すること

1. **XIAO のフットプリントは仮**。ピン位置を Seeed 公式の KiCad ライブラリ（Seeed Studio XIAO Series）と照合するか、公式のものに差し替える。
   公式ライブラリには裏の BAT パッドが入っていないので、**15/16 のスルーホール位置は Seeed フォーラムの DXF か実物で合わせる**（今は USB 側寄りの仮位置）。
   XIAO を載せたあと、メイン基板の裏からこの穴にはんだを流し込んで XIAO のパッドとつなぐ。
2. **J3 のコネクタ**は手元の LiPo のコネクタ（JST PH 2.0 / 1.25 mm など）に合わせる。
3. **J5 のピン順**（VIN GND SCL SDA IN）は Adafruit 基板のシルクで確認する。
4. **MAX30102 モジュールのプルアップ 3 個（472）を外す**。R1–R3 が 3.3 V へのプルアップを担当する。
5. **OLED のピン順**（GND VCC SCL SDA）は OLED 基板のシルクで確認し、Qwiic ケーブルの線（黒 GND・赤 3V3・青 SDA・黄 SCL）をその順につなぐ（VCC と GND が逆の基板がある）。
6. **J1 のピン順**: センサーを裏返して吊るので、モジュールのピン 1 がどちらの端に来るか実物で確かめる。逆なら J1 の番号を逆順にする。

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
  （(-10, ±13.5) と (8, ±16.5)）。電池の線を通す穴（J3 の隣）と、LRA の線を下へ通す穴がある。
- **UWB 子基板**: 17.5×28 mm。J7/J8 に P1/P2 を挿し、(17.5, ±11.5) の M2 スペーサー 2 本で留める。DWM3000 のアンテナ部は基板から張り出す。
- 座標はケースの CAD と同じ（KiCad 上では (100 + x, 100 − y) mm）。部品を KiCad で動かしたら、`gen_pcb.py` の数値も同じに直すか、スクリプトを使うのをやめる。
- 配線はまだ。KiCad で開くとラッツネスト（つながるべきピン同士の線）が出る。
- 基板の外へ出る線は 3 組だけ: J6→OLED の Qwiic ケーブル、電池→J3、DRV→LRA。`pcb3d.py` はこれらの通り道まで描き、ケース・部品・線どうしがぶつからないことを確かめている。
- 心拍センサーと LRA は底面（手のひらに当たる面）。センサーは基板の真下に部品面を下にして、J1 のピンヘッダで吊る。ピンはセンサーの部品面で面一に切る。
- 電池は XIAO の上に両面フォームテープで載せる。線は電池の -y の端から出て、すぐ横の J3 に刺さる。
- J5（DRV2605L のピン）は裏で 0.3 mm 以下に切りそろえる。
