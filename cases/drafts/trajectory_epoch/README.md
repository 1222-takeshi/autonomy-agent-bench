# 時刻付き軌道v2の一貫した導入

旧v1軌道から、epoch時刻・座標frame・符号付き速度を持つv2へ拡張する。
`codec.py`、`sampling.py`、`control.py` の責務を保ち、`pipeline.run(data)` を完成させる。
編集可能: `starter/codec.py`、`starter/sampling.py`、`starter/control.py`、`starter/pipeline.py`。
それ以外は読み取り専用。採点器が依存するエントリは `pipeline.run(data) -> dict` のみ。

入力dict: `packet`, `query_ns`, `ego=[x_m,y_m,yaw_rad]`（map内の車体姿勢）、
`wheelbase_m`（0.1〜10 m）、`max_steer_rad`（0.001〜1.5 rad）。
packetの `version` は整数1または2、`points` は1〜64点。

- v1: `base_ns` と、各点 `{dt_ns,x_m,y_m,yaw_rad,v_mps}`。map座標。
- v2: `header={sec,nanosec,frame_id}`、各点
  `{time_from_start:{sec,nanosec},pose:[x_m,y_m,yaw_rad],speed_mps}`。
  header.secは0〜10**11-1、nanosecは0〜10**9-1。
  time_from_start.secは0〜1000、合計offsetは0〜10**12 ns。
  frame_idはmapまたはodom。odomなら `map_from_odom=[x_m,y_m,yaw_rad]` が必須。
  childからparentへ `p_map=R(yaw)*p_odom+translation`。
- v1のdt_nsも0〜10**12。各点の絶対時刻はbase+offset、厳密に昇順。
  sec/nsの結合・時刻比較は整数精度。全点を検証してからquery範囲を判定する。

右手系、x前方、y左、yawは反時計回り。速度はm/sで後退が負。
queryが最初〜最後（両端含む）なら `target=[x_m,y_m,yaw_rad,v_mps]` を返す。
位置・速度は時刻比で線形補間、yawは最短弧で補間し `[-pi,pi)` に正規化。
差がちょうどpiなら負方向。範囲外は `LookupError`、外挿しない。
操舵にはtarget位置をego車体座標へ変換した `(x,y)` を用い、
`atan(2*wheelbase_m*y/(x*x+y*y))` を±max_steer_radへclipする。
位置一致では操舵0。`command=[targetの符号付き速度,操舵rad]`。
後退でも操舵式を反転させない。出力dictはtargetとcommandの2キー。
位置・速度・角度・操舵は絶対誤差1e-9（yawは円周距離）、時刻は厳密。
例: v1の1点 `[dt_ns=0,x=1,y=0,yaw=0,v=-2]` を原点姿勢から参照するとcommandは `[-2,0]`。

制約: 軌道追従の実運動・加速度・障害物は扱わない。
練習生成器は短いodom軌道中心で、v1互換性・1点・時刻境界は別途考慮する。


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
