# 心拍ペブル v0 — KiCad プロジェクト

`pebble.kicad_pro` を KiCad で開く（KiCad 7 形式。8 / 9 で開くと自動で変換される）。

| ファイル | 中身 |
|---|---|
| `pebble.kicad_sch` | 回路図 |
| `pebble.kicad_sym` | XIAO ESP32C3 のシンボル（プロジェクト専用） |
| `pebble.pretty/XIAO_ESP32C3_THT.kicad_mod` | XIAO のフットプリント（**仮**） |
| `sym-lib-table` / `fp-lib-table` | 上の 2 つをプロジェクトライブラリ `pebble` として登録 |
| `pebble_schematic.pdf` / `.svg` | 回路図の書き出し |
| `gen_kicad.py` | 上のファイルを生成するスクリプト（`python gen_kicad.py`） |

> `gen_kicad.py` を再実行すると回路図は上書きされる。KiCad 上で手で編集し始めたら、スクリプトは使わない。

## ネット

| ネット | つながる部品 |
|---|---|
| +3V3 | U1.12(3V3), J5.1(VIN), J1.1(VIN), J6.2(VCC), R1–R3 |
| GND | U1.13, J5.2, J1.7, J6.1, J3.2, J4.2, R5, C4 |
| SDA | U1.5(D4), J5.4, J1.3, J6.4, R1 |
| SCL | U1.6(D5), J5.3, J1.2, J6.3, R2 |
| PPG_INT | U1.3(D2), J1.4(INT), R3 |
| VBAT_SENSE | U1.2(D1/A1), R4, R5, C4 |
| VBAT_RAW | J3.1(電池+), SW1.2(コモン) |
| VBAT_SW | SW1.1, J4.1(→XIAO BAT+), R4 |

`kicad-cli sch export netlist` で確認済み（意図しない未接続なし）。

## フットプリント

| 記号 | フットプリント |
|---|---|
| U1 | `pebble:XIAO_ESP32C3_THT`（2×7 ピン、2.54 mm ピッチ、列間 15.24 mm）|
| J5 | `PinHeader_1x05_P2.54mm`（Adafruit DRV2605L モジュールへ線を出すパッド。LRA はモジュールのモーター端子へ直接）|
| R1–R5 / C4 | 0603 (1608 Metric) |
| J1 | `PinHeader_1x07_P2.54mm`（MAX30102 モジュールへ線を出すパッド）|
| J6 | `PinHeader_1x04_P2.54mm`（0.96" OLED へ線を出すパッド。GND VCC SCL SDA）|
| J4 | `PinHeader_1x02_P1.27mm`（XIAO 電池パッドへ線を出すパッド）|
| J3 | `JST_PH_B2B-PH-K`（LiPo のコネクタに合わせて変更）|
| SW1 | `PinHeader_1x03_P1.27mm`（線を出すパッド。スイッチ本体 C&K PCM12 は上シェルの USB-C の上に固定）|

## 基板を発注する前に確認すること

1. **XIAO のフットプリントは仮**。ピン位置を Seeed 公式の KiCad ライブラリ（Seeed Studio XIAO Series）と照合するか、公式のものに差し替える。
2. **J3 のコネクタ**は手元の LiPo のコネクタ（JST PH 2.0 / 1.25 mm など）に合わせる。
3. **J5 のピン順**（VIN GND SCL SDA IN）は Adafruit 基板のシルクで確認する。
4. **MAX30102 モジュールのプルアップ 3 個（472）を外す**。R1–R3 が 3.3 V へのプルアップを担当する。
5. **J6 のピン順**（GND VCC SCL SDA）は OLED 基板のシルクで確認する（VCC と GND が逆の基板がある）。
