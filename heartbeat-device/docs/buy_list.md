# 心拍ペブル v1（腕時計型）— JLCPCB 以外で買う部品

数は **1 台分**。2 台で心拍を送り合うなら ×2 で買う。
JLCPCB には、基板と表面の小さい部品（DRV2605L・抵抗・コンデンサ・コネクタ J6/J9・L1・Q1・D1〜D3）を頼み済み。

URL の見方:
- **商品ページ** … その商品そのもののページ（スイッチサイエンスの 2 つは 2026-12-17 に値段と在庫を確認済み）
- **検索ページ** … その店で型番・品名を検索した結果。中から条件に合うものを選ぶ

## 本体の部品

| 部品 | 1 台 | 買う所 | URL | メモ |
|---|---|---|---|---|
| **XIAO ESP32S3 Plus**（U1） | 1 | スイッチサイエンス | [商品ページ](https://www.switch-science.com/products/10470) | ¥1,477、在庫 100+（12/17 時点）。手元にあるなら不要。アンテナは箱に入っている付属の FPC アンテナを使う（ロッドアンテナはケースに入らない） |
| **M5Stamp UWB モジュール F 版**（FPC コネクタ・ケーブル付き） | 1 | スイッチサイエンス | [商品ページ](https://www.switch-science.com/products/11375) | ¥4,631、在庫 100+（12/17 時点）。「FPC コネクタ、FPC ケーブル付き」のほうを選ぶ（ケーブルなしの 11374 ではない） |
| **電子ペーパー GDEY0154D67**（1.54 インチ、200×200） | 1 | AliExpress | 購入済みのもの（注文履歴から）／[検索ページ](https://ja.aliexpress.com/w/wholesale-GDEY0154D67.html) | 使うのはパネルだけ。アダプタ基板は使わない。パネルの FPC が 24 ピン・0.5 mm か確かめる |
| **MAX30102 モジュール（ピン 7 本が 1 列、緑の基板が多い）** | 1 | Amazon / AliExpress | [Amazon 検索](https://www.amazon.co.jp/s?k=MAX30102+%E5%BF%83%E6%8B%8D%E3%82%BB%E3%83%B3%E3%82%B5%E3%83%BC+%E3%83%A2%E3%82%B8%E3%83%A5%E3%83%BC%E3%83%AB+VIN+SCL+SDA+INT+IRD+RD+GND)／[AliExpress 検索](https://ja.aliexpress.com/w/wholesale-MAX30102%20module.html) | **ふちに穴が 1 列に 7 個並び、印刷が「VIN SCL SDA INT IRD RD GND」のもの**（緑の基板が多い。同じ形で黒もある。「472」の抵抗が 3 個載っている）。紫の 5 ピン（VIN・GND・SCL・SDA・INT）や、穴が 4 個＋3 個の 2 列に分かれた黒いものは J1 に差せない。目安の大きさ 21×16 mm 前後。安いので予備も。届いたら「472」の抵抗 3 個を外す |
| **LRA 振動子 Vybronics VG1040003D**（M1） | 1 | Digi-Key / Mouser | [Digi-Key 検索](https://www.digikey.jp/ja/products/result?keywords=VG1040003D)／[Mouser 検索](https://www.mouser.jp/c/?q=VG1040003D) | φ10×4 mm、170 Hz。スイッチサイエンスには置いていなかった |
| **LiPo 電池 402030**（保護回路付き、BT1） | 1 | Amazon / AliExpress | [Amazon 検索](https://www.amazon.co.jp/s?k=402030+%E3%83%AA%E3%83%9D+%E4%BF%9D%E8%AD%B7%E5%9B%9E%E8%B7%AF)／[AliExpress 検索](https://ja.aliexpress.com/w/wholesale-402030%20lipo.html) | 200〜220 mAh。保護回路込みで 5×20.5×31 mm 以内、線が 30 mm 以上。コネクタは切って基板の裏の J3 に直接はんだ付けする |
| **電源スイッチ C&K PCM12SMTR**（SW1） | 1 | Digi-Key / Mouser | [Digi-Key 検索](https://www.digikey.jp/ja/products/result?keywords=PCM12SMTR)／[Mouser 検索](https://www.mouser.jp/c/?q=PCM12SMTR) | 表面実装（SMT）の版 |

## 小物（ソケット・ねじ・テープ）

| 部品 | 1 台 | 買う所 | URL | メモ |
|---|---|---|---|---|
| **丸ピン IC ソケット（1 列、分割できるもの）**（J1） | 7 ピン分 | 秋月電子 | [検索ページ](https://akizukidenshi.com/catalog/goods/search.aspx?search=x&keyword=%E4%B8%B8%E3%83%94%E3%83%B3IC%E3%82%BD%E3%82%B1%E3%83%83%E3%83%88) | 「丸ピンICソケット 1×40 分割」などを 7 ピンに切る。高さ 3 mm 前後 |
| **丸ピンヘッダ（細ピン）** | 7 ピン分 | 秋月電子 | [検索ページ](https://akizukidenshi.com/catalog/goods/search.aspx?search=x&keyword=%E4%B8%B8%E3%83%94%E3%83%B3%E3%83%98%E3%83%83%E3%83%80) | MAX30102 に立てる。樹脂の部分は外す |
| **M2×5 タッピングねじ** | 1 本 | モノタロウ / ホームセンター | [検索ページ](https://www.monotaro.com/s/?q=M2+%E3%82%BF%E3%83%83%E3%83%94%E3%83%B3%E3%82%B0%E3%81%AD%E3%81%98+5mm) | 基板を止める（電池側） |
| **M2×5 ナイロン（樹脂）ねじ** | 1 本 | モノタロウ / ホームセンター | [検索ページ](https://www.monotaro.com/s/?q=M2+%E3%83%8A%E3%82%A4%E3%83%AD%E3%83%B3+%E3%82%BF%E3%83%83%E3%83%94%E3%83%B3%E3%82%B0%E3%81%AD%E3%81%98) | UWB のアンテナのそば（H2）。金属だと電波のじゃまになる |
| **厚さ 1 mm の発泡（独立気泡 PE）両面テープ** | 少し | Amazon / ホームセンター | [Amazon 検索](https://www.amazon.co.jp/s?k=%E4%B8%A1%E9%9D%A2%E3%83%86%E3%83%BC%E3%83%97+%E5%8E%9A%E3%81%951mm+%E7%99%BA%E6%B3%A1+%E3%83%9D%E3%83%AA%E3%82%A8%E3%83%81%E3%83%AC%E3%83%B3) | 電池と XIAO の間（熱よけ）。薄い両面テープでは代わりにならない |
| **薄い両面テープ** | 少し | 100 円ショップでも可 | — | 電子ペーパーと UWB モジュールを貼る |
| **Apple Watch のバンド** | 1 | 手持ち | — | ケースの溝は試し刷りでこのバンドに合わせる |

## はんだ付けの道具（持っていなければ）

| 道具 | URL | メモ |
|---|---|---|
| **フラックス** | [Amazon 検索](https://www.amazon.co.jp/s?k=%E3%83%95%E3%83%A9%E3%83%83%E3%82%AF%E3%82%B9+%E3%81%AF%E3%82%93%E3%81%A0%E4%BB%98%E3%81%91) | XIAO の裏の VBAT の穴にはんだを流すときに必須 |
| 細いこて先、はんだ（0.6 mm くらい）、はんだ吸い取り線 | — | |
| テスター | — | UWB のケーブルの向き（J9 の 1・2 番 = 3V3、7・11 番 = GND）と電池の極性を確かめる |

## メモ

- 秋月電子のサイトは 12/17 に見たときメンテナンス中で、中を確かめられなかった。検索ページで品名を確かめて選ぶ。
- Digi-Key / Mouser / Amazon / AliExpress / モノタロウは、こちらからはページを開けなかったので、検索ページのリンクにしてある。型番が合っているかを商品ページで確かめる。
- まとめ買いで送料を減らす: スイッチサイエンス（XIAO・UWB）、秋月電子（ソケット・ピン）、Digi-Key か Mouser（振動子・スイッチ）。
- ケースは 3D プリント（PETG）。自分のプリンタか、JLCPCB の 3D プリントでも頼める。
