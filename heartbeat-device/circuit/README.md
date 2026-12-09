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
| D3 | GPIO5 | UWB_CS | UWB 子基板 DWM3000 SPICSn（子基板上で 10k → 3V3） |
| D7 | GPIO20 | UWB_IRQ | DWM3000 IRQ/GPIO8 |
| D8 | GPIO8 | UWB_SCK | DWM3000 SPICLK |
| D9 | GPIO9 | UWB_MISO | DWM3000 SPIMISO |
| D10 | GPIO10 | UWB_MOSI | DWM3000 SPIMOSI |
| A1 | GPIO3 | VBAT_SENSE | 電池電圧 ÷2（R4/R5 220k, C4 100nF） |
| 3V3 | – | 3V3 | MAX30102 VIN, Adafruit DRV2605L VIN, OLED VCC, UWB 子基板, プルアップ |
| BAT+ / BAT- | 裏面パッド | VBAT_SW / GND | SW1 経由で LiPo |
| U.FL | – | – | 2.4 GHz 外付けアンテナ |

I²C アドレス: MAX30102 = 0x57, DRV2605L = 0x5A, OLED = 0x3C（かぶらない）。

ストラッピングピン: D0(GPIO2), D8(GPIO8), D9(GPIO9) は起動モードを決めるピン。D8/D9 は UWB の SPI に使うが、
UWB_CS を 10k で High にしておくと起動中は DWM3000 が MISO(D9) を出力しないので、普通に起動できる。
D9 は XIAO の BOOT ボタンでもあるので、**動作中に BOOT ボタンを押さない**（SPI が乱れる）。空きは D0 と D6。

Adafruit DRV2605L は EN が基板上で常に High。待機は I²C の MODE レジスタで。

## 部品表

| 記号 | 部品 | 値・型番 | メモ |
|---|---|---|---|
| U1 | マイコン | Seeed XIAO ESP32C3 | 充電回路内蔵（USB-C） |
| J5 | ハプティクドライバ | Adafruit DRV2605L Haptic Motor Controller (#2305) | 25.8×17.8×4.6 mm。ピン VIN GND SCL SDA IN |
| J6 | 表示 | 0.96" OLED SSD1306 128×64 I²C（4 ピン） | 上シェル天面の奥、表示窓の下（押さえ枠で固定）。OLED のピン（ロングピン）がメイン基板の J6 ピンソケットに真上から刺さる。線はない。おばちゃん AI の質問を表示 |
| J7, J8 | UWB 用ソケット | 低背ピンソケット 1×4 ×2 | 2 段目の UWB 子基板を挿す。挿さなくても他は全部動く |
| J1 | 心拍センサー | MAX30102 モジュール（黒基板） | 底面の窓に部品面を下にして置く。メイン基板の真下にピンヘッダで吊る |
| M1 | LRA | Vybronics VG1040003D | 170 Hz, 2.5 Vrms, φ10×4 mm |
| BT1 | LiPo | 402030 (約250 mAh) | 保護回路付きを選ぶ |
| SW1 | スライドスイッチ | C&K PCM12（SMD） | メイン基板の裏に直付け。USB-C の下から端面に出す |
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

## UWB 子基板（2 段目）

`../kicad/uwb/` に回路図。メイン基板の J7/J8 に裏のピンヘッダ P1/P2 で挿す。

| 子基板の部品 | 中身 |
|---|---|
| U3 | Qorvo DWM3000（DWM1000 とピン互換・同じランドパターン）。23×13×2.9 mm |
| P1 / P2 | ピンヘッダ 1×4 ×2（裏面）。P1: 3V3 GND SCK MISO, P2: MOSI CS IRQ GND |
| R6 | 10 kΩ。CS のプルアップ |
| C5, C6 | 10 µF + 100 nF。DWM3000 の電源ピンのすぐ近く |

- WAKEUP は GND（使わない）。RSTn はつながず、SPI のソフトリセットを使う。
- **アンテナ側の約 10 mm は子基板の外に張り出させ**、その下と周りには銅箔・配線・部品を置かない。ペブルの先端（画面側）に向ける。
- **チャンネルは ch9（約 8 GHz）**。日本では ch5 は使えない。屋内のみ。
- 子基板は 2 本の支柱に M2 ねじで留める（LRA の振動でソケットが抜けないように）。
