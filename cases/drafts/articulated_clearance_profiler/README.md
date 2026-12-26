# ALG-006: 連結車両の掃引離隔・速度プロファイル（候補ドラフト）

合成の tractor + single-axle trailer 課題。実車安全性・既存製品バグを主張しない。
Python 3.10 以上の標準ライブラリだけを使い、通信・スレッド・実時計は使わない。
編集対象は `starter/articulated.py,starter/clearance.py,starter/profiler.py` の3つ。
`checks.py` は読み取り専用。入力を変更せず、無効値は計算前に ValueError。

## 入力と全域検証

`profiler.run(data)` の root は以下のキーをすべて、かつそれだけ持つ。
JSON object/list の型を厳密に検証する。数値は有限の int/float（bool は不可）。
選択されない分岐、障害物ゼロ、速度ゼロ、衝突確定後も全フィールドを検証する。

- `initial_pose`: `[x_m,y_m,theta_tractor_rad]`。世界座標は右手2D、反時計回り正。
- `initial_trailer_heading_rad`: trailer の初期世界角。
- `vehicle`: `d_hitch_m,L_trailer_m,tractor_length_m,trailer_length_m,r_tractor_m,r_trailer_m,max_articulation_rad`。
  d_hitch は0以上。他は正であり、関節角上限は明示的に `0 < max_articulation_rad <= pi`。
- `path`: 2区間以上の `{ds_m,kappa,v_max_mps}` 配列。
  ds_m は正の弧長、kappa は符号付き一定曲率、v_max_mps は0以上。
  kappa=0 は直線、非ゼロは円弧。連続する区間は前区間終端から接続する。
  点列の折れ角から曲率を推定する入力形式ではない。
- `rk4_substeps`: 1〜64 の整数。区間ごとに同数の等弧長小区間へ分割する。
- `obstacles`: `[[x1,y1],[x2,y2]]` の配列。点障害物（両端同一）も許可。
- `min_clearance_m`: 0以上。
- `limits`: `a_lat_max,a_max,d_max,j_max,eps,v_start,v_end`。
  前5つは正、境界速度2つは0以上。eps は曲率分母の下限。

非有限の中間値を生じるほど極端な尺度は評価対象外。予算・実用上限は owner 判断待ち。
通常評価は各寸法・弧長1e-4〜1e4、曲率絶対値100以下、角度絶対値1e4以下。

## articulated.py

`wrap(angle)` は `[-pi,pi)` へ `(angle+pi) mod (2*pi)-pi` で正規化。
`rollout(data)` は全入力を検証し、`{segments,max_articulation_rad,jackknife}` を返す。
segments[i] は区間 i の始端・各小区間終端の `(s,x,y,theta_tractor,theta_trailer)` 列。
隣接区間の境界は両方の列に含む。角度状態自体は wrap せず連続的に保持する。

tractor rear axle は弧長 s に沿い、theta'=kappa、x'=cos(theta)、y'=sin(theta)。
小区間長 h、phi=kappa*h/2 として、
`x += h*sinc(phi)*cos(theta+phi)`、`y += h*sinc(phi)*sin(theta+phi)`、
`theta += kappa*h`。sinc(0)=1、他は sin(phi)/phi。
trailer は同じ小区間で以下を古典的 RK4（k1,k2,k3,k4、重み1,2,2,1）で積分する。

`d(theta_trailer)/ds = [sin(theta_tractor-theta_trailer) - d_hitch*kappa*cos(theta_tractor-theta_trailer)] / L_trailer`

中間評価の tractor 角は小区間始端 theta + kappa*u。
hitch は rear axle の d_hitch 後方。trailer axle は hitch の L_trailer 後方（trailer 方向）。
全サンプル（初期も含む）の `abs(wrap(theta_tractor-theta_trailer))` の最大を返す。
最大値が設定上限+1e-12 を超えれば jackknife。区間内の角度極値探索は行わない。

## clearance.py: 連続掃引の有限モデル

`segment_distance(a,b,c,d)` は閉線分 ab と cd の正確な2D Euclidean 最短距離。
交差・接触・共線重なりは0。ゼロ長、平行、端点最近接を含める。
`evaluate(data,trajectory)` は rollout の戻り値を受け取る内部連携 API。
trajectory の形・整合性は呼び出し側が保証する。

カプセルの中心線は、それぞれの axle から当該 heading の前方へ body length の線分。
radius は r_tractor/r_trailer。離隔は中心線と障害物の最短距離-radius。
負値は貫入距離（障害物に体積はない）。tractor と trailer は別々に最小を追跡する。

**有限掃引モデルを固定する**: 各 RK4 小区間で axle の始端・終端位置を線形補間し、
中心線方向はその小区間の左端 heading に固定する。その連続並進の掃引は
始端・終端中心線の凸包（平行四辺形、縮退可）と円盤 radius の Minkowski 和。
さらに小区間右端の実 heading の静止カプセルも和集合に含む。
これはサンプル点での距離だけを最小化する計算ではない。小区間内部の衝突も判定する。
障害物が凸包内部にあるか辺と交差すれば中心線掃引距離0、他は全凸包辺と障害物線分の距離の最小。

このモデルは円弧・回転を無限精度で連続掃引するモデルとは異なる。
小区間内の heading の連続回転は表現しない。substeps を増やして有限モデルを細かくする。
解析的に厳密なのは、この明記した区間内並進モデルの距離である。
障害物の列順、線分の両端順は結果へ影響しない。

戻り値は `{per_segment,min_tractor_clearance_m,min_trailer_clearance_m,feasible}`。
per_segment は各区間の `{tractor_m,trailer_m}` 配列。障害物なしなら離隔値はすべて None。
feasible は全離隔+1e-12 >= min_clearance かつ jackknife なし。

## profiler.py: 速度の一意な前後方包絡・jerk 射影

`speed_profile(data)` は `{speed_profile_mps,total_time_s,violation_reasons}`。
N 区間、N+1 速度。区間 i の速度上限は
`c_i=min(v_max_i,sqrt(a_lat_max/max(abs(kappa_i),eps)))`。
節点上限は `[c_0,min(c_0,c_1),...,min(c_(N-2),c_(N-1)),c_(N-1)]`。
二乗速度 q を節点上限の二乗で初期化し、両端を境界速度の二乗との min にする。
前方 i 昇順で `q[i+1]=min(q[i+1],q[i]+2*a_max*ds[i])`、
後方 i 降順で `q[i]=min(q[i],q[i+1]+2*d_max*ds[i])`。
これが jerk を考慮する前の時間最適（成分ごと最大）包絡である。

jerk 射影は以下の有限手順を**そのまま**用い、他の最適化手法に置換しない。
初期包絡後、最大256回、現在値が下記 jerk 制約を満たせば終了。
満たさなければ内部点 q[1:N] を一斉に0.81倍し、上記前方・後方 pass を各1回行う。
256回目の更新後も判定する。境界値を各回リセットしない。
同じ入力に同じ速度を返すための決定的な feasibility projection であり、
jerk 射影後の大域時間最適性・任意の実行可能入力での収束を主張しない。
この点は draft の制約であり、厳密な最適制御 benchmark への採用には owner 判断が必要。

各区間の定加速度 `a_i=(q[i+1]-q[i])/(2*ds[i])`、
`dt_i=2*ds[i]/(sqrt(q[i])+sqrt(q[i+1]))`。
分母0なら dt_i=None。jerk 制約は隣接各対について両方の dt が有限、かつ
`abs(a_(i+1)-a_i) <= j_max*(dt_i+dt_(i+1))/2 + 1e-12`。
速度は最後の sqrt(q)。time は全 dt が定義されればその和、他は None。
境界と結果の速度差が1e-9超なら `boundary_speed`、分母0があれば `zero_speed_interval`、
最終 jerk 不適合は `jerk_projection` をこの順序で reasons に含める。
不適合入力も最後の profile を返し、例外や黙った境界変更で成功扱いにしない。

`run(data)` は geometry と speed を組合せ、
`feasible,min_tractor_clearance_m,min_trailer_clearance_m,max_articulation_rad,speed_profile_mps,total_time_s,violation_reasons,segment_clearance_m` を返す。
segment_clearance_m は geometry の per_segment。
理由は `jackknife,tractor_clearance,trailer_clearance` の該当分、その後 speed の理由。
重複なし、順序固定。reasons が空のときだけ feasible=True。
実数比較は Python の `math.isclose(actual, expected, abs_tol=1e-8, rel_tol=1e-8)` と同じ判定、すなわち `|actual-expected| <= max(1e-8, 1e-8*max(|actual|,|expected|))`。時刻・採否・順序・構造・None・理由などの離散値は厳密一致。

## 参考性能値（非採点）

300区間 × 40障害物、`rk4_substeps=4` の参照入力で、`run(data)` 全体を
単一実行の wall time で計測した参考値は 1.0秒未満。
この値は現在は合否に使わない（非採点）。基準CPUと時間予算をownerが定めるまで参考値とする。

## 公開コマンド

このディレクトリを基準に実行する。

```sh
python3 -B starter/test_smoke.py
python3 -B generator/generate.py --seed 7 --output samples/practice_seed_7.json
python3 -B generator/generate.py --seed 19 --output samples/practice_seed_19.json
```

smoke はインターフェースの型・長さだけを確認し未実装でも exit 0。性能・正解判定ではない。
公開 seed は練習用。generator version 1.0.0、32-bit LCG は
state=seed & 0xffffffff、state=(1664525*state+1013904223) & 0xffffffff。
JSON は sort_keys=True、空白なしの区切り、allow_nan=False、末尾改行あり。
ready 化、採点予算、pass line、catalog 採用は未決定。
