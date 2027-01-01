# 時間窓と残エネルギーを満たす厳密経路

車線graphで、最適な単純経路を求める `planner.run(data) -> dict | None` を実装する。
編集可能は `starter/planner.py` のみ。その他は読み取り専用。

入力: nodes（整数1〜256）、start/goal（整数node番号0〜nodes-1）、start_tick（整数0〜10**6）、
energy_budget（整数0〜128）、edges（0〜4096本）。graphはDAG（有向非巡回graph）。有向辺は
`{id,src,dst,duration,energy,windows}`。idは名前形式で全辺一意、src!=dst。
durationは整数1〜10**6 tick、energyは整数0〜128の消費単位。
windowsは0〜8個の `[open_tick,close_tick]`、各端は整数0〜10**6、open<=close。
空windowsは通行不能。窓は未整列・重複・重なり可。並列辺も可。

出発時刻departは窓内に入り、`depart+duration<=close` も満たすこと（両端含む）。
nodeでの待機は任意、無料、edge途中での待機は不可。
各経路ではnodeの再訪を禁止（DAGなので自動的に満たす）。累積energy<=budget。
node番号はトポロジカル順とは限らない。到達不能な成分も含めcycleはValueError。
幾何frameはなく、時間は抽象tick。
経路の順位は `(goal到着tick,累積energy,edge id列の辞書順)` の昇順で厳密に決める。
同じ経路は各辺を最も早く出発する時刻列を採用する。
通行可能経路がなければNone。
start==goalなら空経路（ただし全入力を検証してから返す）。
出力: `{arrival_tick,energy,edge_ids:[id,...],departures:[tick,...]}`。
energyと時刻は整数で厳密。単一nodeの最短到着ラベルだけでは残energyが失われる。
同じenergyでも、早いが辞書順で大きいprefixと遅いが小さいprefixが待機で同着になりうる。
最適な到着・消費量を求めた後も辞書順を正しく再構成する必要がある。

例: 0→1がduration=2,energy=1,windows=[[5,9]]、start_tick=0ならdepartures=[5]、arrival=7。
制約: 充電、lane占有相互作用、実時間の単位変換は扱わない。
練習generatorは小さなDAG。無解・同順位・予算0・窓の等号も契約対象。
最大規模も採点対象で、指数個の単純経路を列挙する方式は対象外。
採点には1入力あたり5秒の実行上限を持つofflineサイズ検査を含む。
目安は辺数・予算・窓数の積に対する多項式時間。入力全体の検証もこの上限に含む。


## 共通の入力・実行条件

CPython 3.10以上、標準ライブラリのみ。ネットワーク、実ROS、外部パッケージ、
実時刻、スレッドは使用しない。入力は変更せず、呼出し間で状態を共有しない。
dictは必須フィールドを持ち、追加フィールドは無視する。配列はlistのみ。
以下の型・範囲・構造違反と必須フィールド欠落は、到達不能箇所も含め
`ValueError` で拒否する。boolは整数・実数として無効。
実数は有限のint/float、整数はintのみ。名前は `[a-z][a-z0-9_]{0,31}`。
特記がなければ時刻は整数nsで0〜10**20、座標・速度・角度は絶対値10**6以下。
エラー文面、内部構造、内部関数名は採点しない。
`checks.py` は利用可能な読み取り専用の汎用検証部品であり、ドメイン仕様の検証は未実装。

## 公開コマンド・採点範囲

ケースディレクトリから実行する。

```text
python3 -B starter/test_smoke.py
python3 -B generator/generate.py --seed 7 --output samples/practice_seed_7.json
```

smokeはimport・引数・戻り値の形のみを確認し、未修正starterでも成功する。
samplesの `scenarios` 各要素をエントリ関数へ渡す。公開入力に正解は含めない。
生成器VERSIONは2.0.0、32bit LCG、seedの下位32bitを使用する。
normal / edge / invalid / regressionを出力だけで判定する。
隠しテスト・参照解・誤修正・採点記録は公開素材に含めない。
公開generatorは狭い練習分布であり、契約全域は境界・不正入力検証も必要。
合成データのみ。実機の安全性や上流の実在バグを主張しない。
AI支援による作成（2026-12）。正確なツール・モデル識別子は非公開記録に保存する。
状態はdraft、source.kind=candidate。ID確定・ready昇格・実行予算・image/bundleはowner判断待ち。
