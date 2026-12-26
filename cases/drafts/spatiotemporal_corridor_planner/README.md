# 時空間corridor最適計画（FEAT-004候補）

`planner.run(data)`を実装する。編集可能は `starter/collision.py`,
`starter/kinematics.py`, `starter/planner.py` の3つ。他は読み取り専用。
独自合成仕様、draft/candidate。位置m、速度m/s、加速度m/s²、時刻秒。

## 全入力の検証

dictは必須キーを持ち、追加キーは無視。配列はlistのみ。整数はboolでないint、
実数はboolでない有限int/float。全必須フィールドを探索前に検証し、
到達不能状態・使われない障害物・horizon=0の場合も違反はValueError。
入力不変・呼出し間の状態共有禁止。以下の区間は両端を含む。

必須config:
- lanes: boolでない整数1〜5、lane_width: 0より大きく10以下、dt: 0.1〜5、
  horizon H: boolでない整数0〜20。
- speed_grid: 長さ1〜8、各0〜30、厳密な昇順。
- s_resolution: 0より大きく10以下、s_max: 整数0〜500。
  s_idxは0〜s_max、実位置s=s_idx*s_resolution。
- a_min: -30〜0、a_max: 0〜30、v_min_lc: 0〜30、
  cooldown_steps: 整数0〜20、a_lat_max: 0〜1000。
- goal_s: 0〜s_max*s_resolution、target_lane: 0〜lanes-1。
- ego_radius,margin: 各0〜10。
- start: {s_idx,lane,v_idx,lc_cooldown}。各格子の有効index、
  lc_cooldownは0〜cooldown_steps。
- obstacles: 0〜100個。各{id,radius,priority,trajectory}。
  idは`[a-z][a-z0-9_]{0,31}`で一意、radiusは0〜10、priorityはboolのみ。
  trajectoryは2〜64個の{t,x,y}。tは0〜1000で厳密昇順、
  x,yは絶対値10**6以下。先頭t<=0、末尾t>=H*dt。
  各区間を線形補間し、範囲外への外挿はしない。
- zones: 0〜20個。各{s_min,s_max,headway,obstacle_ids}。
  0<=s_min<=s_max<=s_max(config)*s_resolution、headwayは0〜100。
  obstacle_idsは重複のない既存障害物idのlist（0〜100個）。

## kinematics.py

`transition(config,state,lane,v_idx)` は次状態dictまたはNone。
configの運動制約部分とstate・候補lane/v_idxの型・範囲を毎回検証する。
configの運動制約部分とはlanes,lane_width,dt,speed_grid,s_resolution,s_max,
a_min,a_max,v_min_lc,cooldown_steps,a_lat_maxの11キー。
stateはstartと同じ4キー。

v0,v1は現在/次のspeed_grid値。a=(v1-v0)/dtが[a_min,a_max]内（1e-12 slack）、
移動距離d=(v0+v1)*dt/2、d/s_resolutionが最近整数から1e-9以内であること。
s_idxをその整数だけ進め、s_maxを超えればNone。車線差は最大1。
車線変更なら現在cooldown=0、min(v0,v1)>=v_min_lc（1e-12 slack）、
max(v0,v1)*lane_width/dt²<=a_lat_max+1e-12を要求する。
変更後cooldown=cooldown_steps、非変更後はmax(0,現在cooldown-1)。
不可能な遷移はNone、型・範囲の違反はValueError。

## collision.py

`swept_disc(p0,p1,q0,q1,radius,dt,eps=1e-12) -> bool`。
p/qは長さ2、各有限実数で絶対値10**6以下、radiusは0〜30、dtは0〜1000、
epsは0〜1e-6。dt>0なら相対開始位置r=p0-q0、
v=((p1-p0)-(q1-q0))/dtを用いて[0,dt]の最短距離を求める。
v·v=0なら開始距離、そうでなければtau=clamp(-r·v/(v·v),0,dt)。
距離二乗<=radius²+epsなら衝突（接線接触も衝突）。
dt=0はp0=p1かつq0=q1が必須で、点の接触を判定する。

`blocked(config,p0,p1,t0,t1) -> bool`。
全config（runと同じ必須キー）・端点・0<=t0<=t1<=H*dtを検証する。
ゼロ時間ではp0=p1を要求。egoは端点間を線形移動する。
各障害物の折れ点で[t0,t1]を分割し、それぞれswept_discで判定。
radiusはego_radius+obs.radius+margin、epsは1e-12。
1つでも衝突すればTrue。衝突がなくても次の優先通行規則を適用する。

zoneは車線に無関係な共有縦位置区間[s_min,s_max]。
ego中心xがzone内にある閉時間区間と、obstacle_ids中のpriority=Trueの
障害物中心xがzone内にある各閉時間区間を求める（全trajectoryを対象）。
障害物区間を前後headway秒拡張したものとego区間が交われば違反。
時刻等号も違反（区間交差の比較のみ1e-12 slack）。
priority=Falseの障害物はzone規則から除外するが物理衝突は判定する。
zone占有には半径を加えず中心xのみ使用する。egoが停止中でも同じ規則。

## planner.pyと最適性

初期点のblocked判定を含め、全遷移が合法かつ安全なHステップの軌道を求める。
各点のy=lane*lane_width。ステップ内はsとyを直線補間する
（加速度は離散速度の制約であり、ステップ内衝突幾何はこの線形補間を使う）。

Hまでの経路について次のtupleを辞書式最小化する。
`(max(0,goal_s-final_s), lane_change_count, sum_abs_accel_cost,
sum_lane_deviation, action_sequence)`。
第1項は最終到達不足距離で、到達時間の早さは評価しない。
加速度costは各ステップabs(v1-v0)/dtの和を、入力値（binary floatはその厳密な値）から
丸めなしの有理数（`fractions.Fraction`）で計算する。加算順序で最適解は変わらない。
採点側も同じ定義で、公開の`starter/checks.py`の`accel_cost(speeds, dt)`を使える。
metricsのsum_abs_accel_costは、この厳密値を最後に一度だけfloatへ変換した値。
lane_deviationは各次状態abs(lane-target_lane)の和（初期点を含めない）。
action_sequenceは各ステップの(lane,v_idx)を時系列に並べたtuple。
目的関数の比較にepsilonは加えない。加速度costは上記の有理数のまま比較し、
他の項は整数と、整数final_sから一意に定まる到達不足距離を直接比較する。
同じ(step,s_idx,lane,v_idx,cooldown)へ至る経路は後半4項で最良のprefixのみ保持できる。
有限DP等を用い、全経路の列挙は避ける。

戻り値は `{feasible:bool, trajectory:list, metrics:dict|None}`。
不可能ならFalse,[],None。
可能ならtrajectoryは初期点を含むH+1個の
`{step,t,s_idx,s,lane,v_idx,v,lc_cooldown}`。
metricsは `{progress_deficit,lane_change_count,sum_abs_accel_cost,sum_lane_deviation,actions}`。
actionsはJSON表現の[[lane,v_idx],...]。
H=0でも初期点の安全性が必要。辞書の追加キーは返さない。

## 実行条件

CPython 3.10+、標準ライブラリのみ。ネットワーク・スレッド・実時刻は禁止。
実数比較は Python の `math.isclose(actual, expected, abs_tol=1e-8, rel_tol=1e-10)` と同じ判定、すなわち `|actual-expected| <= max(1e-8, 1e-10*max(|actual|,|expected|))`。時刻・採否・順序・構造・None・理由などの離散値は厳密一致。
性能の参考値はH=10、3車線、速度4種、s_max=80の大規模入力で、
単発実行の実経過時間1.0秒未満。
この値は現在は合否に使わない（非採点）。基準CPUと時間予算をownerが定めるまで参考値とする。

```text
python3 -B starter/test_smoke.py
python3 -B generator/generate.py --seed 7 --output samples/practice_seed_7.json
python3 -B generator/generate.py --seed 19 --output samples/practice_seed_19.json
```

ケースディレクトリから実行。smokeは未実装でも成功する形だけの確認。
samplesのscenarios各要素をrunへ渡す。VERSION=1.0.0、32bit LCG、seed下位32bit。
公開生成分布は練習用で全契約を網羅しない。正解・採点用素材は公開しない。
合成の縮約モデルで実車の安全性を保証しない。予算・ready・IDはowner判断待ち。
