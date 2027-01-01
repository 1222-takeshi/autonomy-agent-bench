# 固定lagの遅着観測・訂正再生器

遅着・同時刻訂正・checkpointを扱う固定lag再生器を仕様から実装する。
`tracker.run(data) -> list[dict]` は戻り値の形だけを持つひな形。編集可能は `starter/tracker.py` のみ。
その他は読み取り専用。

入力: `initial={t_ns,x_m,v_mps}`、`lag_ns`（0〜10**12）、
`alpha,beta`（各0〜1）、`measurements`（到着順0〜256個）。
観測は `{t_ns,seq,x_m}`、seqは整数0〜10**9、観測時刻はinitial.t_ns〜その10**12 ns後。
1次元mapのx軸、位置m、速度m/s、時刻は整数ns。alpha,betaは無次元。

初期watermarkはinitial.t_ns。各到着で次を行う:

1. `stamp < 到着前watermark-lag_ns` は古過ぎるため無視（等号は採用対象）。
2. 同stampの観測が保持されていればseqが厳密に大きいときのみ置換。
   seqが同じなら座標が違っても既存を優先。seqはstamp間では比較しない。
3. 採用した場合watermarkを最大観測時刻に更新。
4. 採用済み観測を時刻順で評価した状態を求める。各観測では
   `dt=(stamp-前状態時刻)/10**9`, `prediction=x+v*dt`, `r=観測x-prediction`,
   `x=prediction+alpha*r`, `v=v+beta*r/dt`。dt=0では速度を変えない。
   遅着・置換はその時刻以降の全状態に影響する。
5. watermark-lag_nsより厳密に古い観測は保持対象から外すが、
   その累積状態をcheckpointとして残す。以後の再計算で過去の影響を消さない。

各到着後に `{t_ns:watermark,x_m:最新状態位置,v_mps:最新状態速度,
retained_ns:保持対象のstamp昇順list}` を返す。無視した到着にも1行。
初期時刻と同じ観測も採用可能。入力を保持した参照で汚染しない。
位置・速度は絶対1e-8 + 相対1e-10、時刻と保持対象は厳密に比較する。
例: initial=(0,0,0),alpha=beta=1、1秒でx=1、2秒でx=3なら最新はx=3,v=2。
その後1秒の高seq訂正でx=2が来ると再計算後はx=3,v=1となる。
制約: 単一track・固定gain。Kalman共分散・関連付け・座標変換は扱わない。
練習generatorは近接stampの遅着中心。lag端や初期同時刻も契約対象。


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
生成器VERSIONは1.0.0、32bit LCG、seedの下位32bitを使用する。
normal / edge / invalid / regressionを出力だけで判定する。
隠しテスト・参照解・誤修正・採点記録は公開素材に含めない。
公開generatorは狭い練習分布であり、契約全域は境界・不正入力検証も必要。
合成データのみ。実機の安全性や上流の実在バグを主張しない。
AI支援による作成（2026-12）。正確なツール・モデル識別子は非公開記録に保存する。
状態はdraft、source.kind=candidate。ID確定・ready昇格・実行予算・image/bundleはowner判断待ち。
