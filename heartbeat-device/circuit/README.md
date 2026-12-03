# 心拍ペブル v0 回路

![schematic](schematic.svg)

`python schematic.py` で `schematic.svg` / `schematic.png` を再生成できる（`pip install schemdraw`）。
同じ名前のネットラベル（SDA, SCL, 3V3 …）同士がつながっている。

## ピン割り当て（XIAO ESP32C3）

| XIAO ピン | GPIO | ネット | つながる先 |
|---|---|---|---|
| D4 | GPIO6 | SDA | MAX30102 SDA, Adafruit DRV2605L SDA, OLED SDA, R1 4.7k → 3V3 |
| D5 | GPIO7 | SCL | MAX30102 SCL, Adafruit DRV2605L SCL, OLED SCL, R2 4.7k → 3V3 |
| D2 | GPIO4 | PPG_INT | MAX30102 INT（オープンドレイン）, R3 4.7k → 3V3 |
| D3 | GPIO5 | – | 空き（Adafruit 基板は EN が常に High。待機は I²C の MODE レジスタで） |
| A1 | GPIO3 | VBAT_SENSE | 電池電圧 ÷2（R4/R5 220k, C4 100nF） |
| 3V3 | – | 3V3 | MAX30102 VIN, Adafruit DRV2605L VIN, OLED VCC, プルアップ |
| BAT+ / BAT- | 裏面パッド | VBAT_SW / GND | SW1 経由で LiPo |
| U.FL | – | – | 2.4 GHz 外付けアンテナ |

I²C アドレス: MAX30102 = 0x57, DRV2605L = 0x5A, OLED = 0x3C（かぶらない）。

使わない・避けるピン: D0(GPIO2), D8(GPIO8), D9(GPIO9) は起動モードを決めるストラッピングピンなので、
起動時にレベルが決まってしまう回路はつながない。D9 は XIAO の BOOT ボタンでもあるので、起動後はユーザーボタン（ペアリング等）に使える。

## 部品表

| 記号 | 部品 | 値・型番 | メモ |
|---|---|---|---|
| U1 | マイコン | Seeed XIAO ESP32C3 | 充電回路内蔵（USB-C） |
| J5 | ハプティクドライバ | Adafruit DRV2605L Haptic Motor Controller (#2305) | 25.8×17.8×4.6 mm。ピン VIN GND SCL SDA IN |
| J6 | 表示 | 0.96" OLED SSD1306 128×64 I²C（4 ピン） | 上シェル天面の奥、表示窓の下。おばちゃん AI の質問を表示 |
| J1 | 心拍センサー | MAX30102 モジュール（黒基板） | ピンヘッダは付けず線を直付け |
| M1 | LRA | Vybronics VG1040003D | 170 Hz, 2.5 Vrms, φ10×4 mm |
| BT1 | LiPo | 402030 (約250 mAh) | 保護回路付きを選ぶ |
| SW1 | スライドスイッチ | 小型 SPDT | ケース側面に出す |
| R1–R3 | 抵抗 | 4.7 kΩ | I²C / INT プルアップ |
| R4, R5 | 抵抗 | 220 kΩ | 電池電圧の分圧 |
| C4 | コンデンサ | 100 nF | ADC 入力の安定化 |

## 注意点

1. **MAX30102 モジュールのプルアップを外す**: 黒基板には SDA/SCL/INT のプルアップ（「472」と書かれた 3 個の 4.7k）が載っていて、
   1.8 V 側につながっていることが多い。外して、こちらの R1–R3 で 3.3 V に引き上げる。まず外さずに動くか試してもいい。
2. **SW1 が OFF だと充電できない**: XIAO の充電回路は BAT パッドにつながっているため。充電中はスイッチを ON にする。
3. **DRV2605L の設定**: LRA モード（FEEDBACK の N_ERM_LRA=1）、定格 2.5 Vrms / 170 Hz で自動キャリブレーションを実行してから使う。
   心拍は RTP（リアルタイム再生）モードで「強いパルス → 約 0.2 秒 → 弱いパルス」を拍ごとに出す。
4. **LRA は Adafruit 基板のモーター端子（+ / −）に直接つなぐ**。メイン基板は経由しない。IN ピンは使わない。
5. **MAX30102 の VIN**: 3V3 から給電。モジュール上のレギュレータで LED 用電圧が少し下がるので、波形が弱ければ LED 電流設定を上げる。
6. **OLED のピン順**: 0.96" I²C OLED は「GND VCC SCL SDA」が多いが「VCC GND SCL SDA」の基板もある。シルクを見て配線する。
   アドレスは 0x3C（裏のジャンパで 0x3D の基板もある）。OLED 基板にもプルアップが載っていることがあるが、3.3 V 側なら外さなくてよい。
