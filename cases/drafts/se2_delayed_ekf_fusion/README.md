# 遅着SE(2) EKF融合（ALG-007候補）

`replay.run(data) -> dict` を実装する。編集可能は `starter/geometry.py`,
`starter/ekf.py`, `starter/replay.py` の3つ。他は読み取り専用。
位置はm、yawはrad、速度はm/s、角速度はrad/s、時刻は整数ns。
入力値の範囲制約はAPIへの外部入力に適用し、内部導出値には再適用しない。
独自合成仕様であり、実車・上流の実在バグを主張しない。draft / candidate。

## 型と検証

入力dictは必須キーを持つ。追加キーは無視する。配列はlistのみ。
整数はboolでないint、実数はboolでない有限int/float。名前は
`[a-z][a-z0-9_]{0,31}`。特記のない実数は絶対値10**6以下。
全必須フィールドを、遅過ぎる・低seqで無視されるイベントも含め、処理前に検証し、
欠落・型・範囲・構造違反をすべてValueErrorとする。入力を変更しない。
呼出し間で状態を共有しない。時刻は0〜10**20、seqは0〜10**9。

入力は `initial={t_ns,state:[x,y,theta],covariance:P,control:[v,omega]}`,
`lag_ns`（0〜10**12）, `process_noise:Q`, `events`（到着順、0〜10000個）。
各イベント時刻はinitial.t_ns以上、initial.t_ns+10**12以下。
P,Qは3x3、Rは観測次元の正方行列。行列要素も上記有限実数。
対称性は絶対誤差1e-10以下、対称化後のCholesky消去において
対角残差<-1e-12なら不正、[-1e-12,0]は0に丸める。
対角残差<=1e-12のpivotは0とし、その列の非対角残差の絶対値が
1e-10を超えれば不正。P,Qは半正定値を許す。Rは正定値を要求し、
Choleskyの全pivotの二乗が厳密に1e-12を超えること。

odomは `{kind:"odom",t_ns,sensor_id,seq,control:[v,omega]}`。
観測は `{kind:"pos2d"|"pose2d",t_ns,sensor_id,seq,z,R,extrinsic:[lx,ly,ltheta],gate}`。
zはそれぞれ長さ2/3、gateは0〜10**6（Mahalanobis距離二乗の上限）。
同じ(t_ns,sensor_id)の全版は同じkindでなければValueError。
同一時刻にodomはsensor_idを問わず高々1種類（版訂正は可）。

## geometry.py

公開APIは `wrap_angle(a)`, `compose(p,e)`, `observation(x,e,kind)`,
`symmetrize(M)`, `cholesky_psd(M)`, `joseph(P,K,H,R)`。
wrapは `(a+pi) mod (2*pi)-pi`。composeはbaseからsensorへのSE(2)合成で、
`[x+cos(theta)lx-sin(theta)ly, y+sin(theta)lx+cos(theta)ly,
wrap(theta+ltheta)]` を返す。
`h=[x+cos(theta)lx-sin(theta)ly, y+sin(theta)lx+cos(theta)ly]`、
pose2dでは末尾にwrap(theta+ltheta)を追加する。
Hの位置行は `[1,0,-sin(theta)lx-cos(theta)ly]`,
`[0,1,cos(theta)lx-sin(theta)ly]`、yaw行は `[0,0,1]`。
`observation`は(h,H)を返す。symmetrizeは3x3の有限実数行列Mを受け取り、(M+M^T)/2を返す。
それ以外の形状・型（boolや非有限値を含む）はValueErrorとする。
cholesky_psdは2x2/3x3に対応し、上記検査後の下三角因子を返す。
josephは3x3 P、3xm K、mx3 H、mxm正定値Rを受け取り、
`A=I-KH; Pnew=symmetrize(A P A^T+K R K^T)` を返す。
これらの関数も引数を全検証し、不正kindや形をValueErrorとする。

## ekf.py

`predict(x,P,[v,w],dt,Q) -> (xnew,Pnew,F)`、dtは秒で0〜1000。
zeta=w*dt、|w|<1e-7なら
`a=dt*(1-zeta**2/6+zeta**4/120)`,
`b=dt*(zeta/2-zeta**3/24+zeta**5/720)`、それ以外は
`a=sin(zeta)/w`, `b=(1-cos(zeta))/w`。
`dx=v*(cos(theta)*a-sin(theta)*b)`,
`dy=v*(sin(theta)*a+cos(theta)*b)`。
xnew=[x+dx,y+dy,wrap(theta+zeta)]。
Fは単位行列のF[0][2]=-dy,F[1][2]=dx。
Pnew=symmetrize(F P F^T+dt Q)。dt=0でもyawをwrapする。

`update(x,P,event) -> (xnew,Pnew,accepted,d2)` は完全な観測イベントを検証。
y=z-h（yaw成分だけwrap）、S=H P H^T+R、d2=y^T inverse(S)y。
`d2<=gate+1e-12`なら採用し、K=P H^T inverse(S)、
xnew=x+Ky（yawだけwrap）、Pnewはjoseph。
不採用時は入力x/Pのコピー（yawはwrap）を返す。
数値解は小行列の直接解法でよい。戻り値のacceptedはbool。

## replay.py

初期checkpointはinitialのコピー（yaw正規化）、初期committed watermarkは
initial.t_ns-1、max_seen_tはinitial.t_ns。checkpointに現在有効なcontrolも保存。
全イベントを検証した後、到着ごとに次を行う。

1. `t_ns<=committed watermark`ならdropped_lateを1増やし無視。
2. window内で同じ(t_ns,sensor_id)があれば、seqが厳密に高い場合だけ置換。
   等しいseqは値が違っても先着優先。無視時にmax_seen_tは変えない。
3. 採用イベントを含めmax_seen_tを更新する。watermarkは
   `max(以前のwatermark, max_seen_t-lag_ns)`。
4. checkpointからwindowを `(t_ns,kind_order,sensor_id,seq)` 順に再生。
   kind_orderはodom=0,pos2d=1,pose2d=2。各時刻へ直前controlでpredictし、
   odomならその時刻以降のcontrolを置換、観測ならupdate。
5. 新watermark以下のイベントだけを確定checkpointに折り畳んでwindowから除く。
   checkpointの時刻は最後に確定したイベント時刻（イベントがなければ不変）。
   watermarkそのものへの追加予測はしない。確定済み状態は以後の遅着で変更しない。
   最終状態は残るwindowを再生した後max_seen_tまで予測したもの。

戻り値は `{t_ns:max_seen_t,state,covariance,checkpoint,watermark_ns,
dropped_late,retained,accepted,rejected}`。
checkpointは `{t_ns,state,covariance,control}`。
retainedは未確定イベントの `{t_ns,sensor_id,seq,kind}` を再生順に並べたlist。
accepted/rejectedは最終採用版だけを全履歴で一度ずつ採点した観測数
（確定済み+最終window、途中で置換された版や遅過ぎた入力を数えない）。
ラグ内の到着順の並べ替えは、同seq競合がなく、どの到着もwatermarkで落ちない場合、
最終状態・共分散・観測採否に影響しない。retained/checkpointの分割は最終watermarkに従う。
保持状態は確定checkpointと未確定windowに限定する。

## 実行と許容誤差

CPython 3.10+、標準ライブラリのみ。ネットワーク・スレッド・実時刻の利用は禁止。
ケースディレクトリで実行:

```text
python3 -B starter/test_smoke.py
python3 -B generator/generate.py --seed 7 --output samples/practice_seed_7.json
python3 -B generator/generate.py --seed 19 --output samples/practice_seed_19.json
```

smokeは未実装でも成功するimport/interface確認のみ。samplesのscenarios各要素をrunへ渡す。
生成器VERSION=1.0.0、32bit LCGでseedの下位32bitを使用。正解出力は含まない。
実数比較は Python の `math.isclose(actual, expected, abs_tol=1e-8, rel_tol=1e-10)` と同じ判定、すなわち `|actual-expected| <= max(1e-8, 1e-10*max(|actual|,|expected|))`。時刻・採否・順序・構造・None・理由などの離散値は厳密一致。
性能の参考値は400イベント・window最大20イベントの大規模入力で、
単発実行の実経過時間1.0秒未満。
この値は現在は合否に使わない（非採点）。基準CPUと時間予算をownerが定めるまで参考値とする。
実行予算・pass line・ready昇格はowner判断待ち。合成モデルでセンサ関連付けは扱わない。
