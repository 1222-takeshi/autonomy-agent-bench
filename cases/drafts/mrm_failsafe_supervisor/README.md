# MRM failsafe supervisor（INT-006候補）

`supervisor.run(data)`を実装する。編集可能は `starter/watchdog.py`,
`starter/latch.py`, `starter/supervisor.py` の3つ。他は読み取り専用。
独自合成の離散eventモデル。実車や実在バグを主張しないdraft/candidate。
時刻は整数ns、速度m/s。実時刻ではなく入力時刻だけを使う。

## 入力と検証

入力は `{config,events,initial_snapshot?}`。dictの追加キーは無視、必須キー欠落は不正。
配列はlistのみ。整数はboolでないint、実数はboolでない有限int/float。
全event・config・snapshotを処理前に検証し、到達不能フィールドも違反はValueError。
入力を変更せず、呼出し間で状態を共有しない。
時刻・durationは特記なければ整数0〜10**20、速度/capは0〜100。

configの必須キー:
- start_ns, initial_speed。
- channels: 1〜32個の{id,timeout_ns,weight,critical,last_heartbeat_ns,degraded,speed_cap}。
  idは`[a-z][a-z0-9_]{0,31}`、一意。weightは整数1〜100。
  critical,degradedはboolのみ。last_heartbeat_nsはnullか0〜start_ns。
- quorum_weight: 整数1〜3200。fault_confirm_ns,recover_confirm_ns,
  emergency_after_ns,stop_hold_nsはduration。v_stop_epsは0〜1。
- nominal_cap,degraded_cap,comfort_cap,emergency_cap:
  nominal_cap>=degraded_cap>=comfort_cap>=emergency_cap>=0。
- clear_token_mode: "plain"または"sha256"。clear_tokenはplainなら
  長さ1〜128の印字可能ASCII（0x20〜0x7e）、sha256なら小文字16進64文字。
  公開入力は合成の練習tokenのみを含む。

eventsは0〜10000個。各{kind,t_ns,...}、t_nsはstart_ns以上かつ非減少。
同時刻は入力順を保持し、逆順時刻はValueError。kindと追加必須キー:
- heartbeat: channel（既存id）。last_heartbeat_nsをt_nsにする。degradedは変えない。
- fault_report: channel（既存id）, degraded（bool）。物理故障フラグだけを変更。
- ego_speed: speed（0〜100）。最後の速度を保持。
- clear_request: token（長さ1〜128の印字可能ASCII）。
- snapshot_checkpoint, tick: 追加必須キーなし。

## watchdog.py

`evaluate(config,channels,now_ns,last_t_ns) -> (new_channels,active,level)`。
config全体を検証、now>=last_t>=start_nsを検証する。
channels={}ならconfigから初期化する。それ以外は全channelのsnapshot形式を検証。
返す辞書のidは全config channelと一致する。
各channel記憶は `{last_heartbeat_ns,degraded,raw_fault,confirmed,
fault_elapsed_ns,recover_elapsed_ns}`。初期raw_fault/confirmed=False、elapsed=0。
heartbeat/fault_reportによる物理フィールド変更後に評価する。

raw_faultは `degraded or last_heartbeat_ns is null or
now_ns-last_heartbeat_ns>timeout_ns`。等号はfresh。
delta=now-last_t。今回rawと前回rawが同じなら、そのrawに対応するelapsedにdeltaを加算。
rawが切り替わった場合は両elapsed=0。raw=Trueではrecover_elapsed=0、
raw=Falseではfault_elapsed=0。
raw=Trueかつfault_elapsed>=fault_confirmならconfirmed=True。
raw=Falseかつrecover_elapsed>=recover_confirmならconfirmed=False。
その間confirmedは保持する。confirm=0なら切替と同時に確定する。
タイマ加算は10**20で飽和する。**eventで標本化する監視器**であり、
heartbeat timeoutの実際の横切り時刻へ遡って加算しない。
無関係eventでも最後のrawが同じならelapsedは継続する。
activeはconfirmedのidを辞書順で並べる。
criticalのactiveがある、またはactive weight合計>=quorum_weightならlevel="fault"、
それ以外のactiveがあれば"degraded"、なければ"nominal"。

## latch.py

`advance(config,memory,channels,active,level,now_ns,speed,token=None)`
は新memoryとclear_accepted(bool)を返す。
`speed_cap(config,memory,active)`は速度上限を返す。
両APIはconfigと自分の全引数を検証する。channelsは全channel記憶辞書、
activeは重複なし既存idの昇順list、levelは3 enum。
advanceではactiveとlevelがchannels.confirmedから導かれる値と一致すること。

memoryは `{state,critical,mrm_since_ns,stop_since_ns,consumed_tokens}`。
stateはNOMINAL/DEGRADED/MRM_COMFORT/MRM_EMERGENCY/SAFE_STOP。
criticalはlatched critical idの重複なし昇順list。consumed_tokensは
受理済みtokenのsha256小文字16進digestの重複なし昇順list。
mrm_since_nsはMRMに入った時刻、stop_since_nsは停止確認開始時刻。
状態別のnull許容性は次の通り（intはboolを除く）。

- NOMINAL / DEGRADED: mrm_since_ns、stop_since_nsはともにnull。
- MRM_COMFORT / MRM_EMERGENCY: mrm_since_nsは非nullのint。
  stop_since_nsはnull、またはmrm_since_ns以上のint。
- SAFE_STOP: 両方とも非nullのintで、stop_since_ns>=mrm_since_ns。

時刻はstart_ns〜now_ns。criticalが空でない場合stateはMRMかSAFE_STOP。
初期memoryはNOMINAL,[],null,null,[]。

各eventではwatchdog評価の後、次を順に行う。
1. activeなcriticalをmemory.criticalに和集合する。回復しても消さない。
2. clear_requestのtokenが与えられた場合、現在stateがSAFE_STOP、
   全critical channelの今回raw_faultがFalse、tokenが設定に一致し、
   sha256(token)が未使用の全条件を満たすときだけ受理。
   plainは文字列一致、sha256はdigest一致。受理時digestを記録し、
   state=NOMINAL,critical=[],mrm_since_ns=stop_since_ns=nullにする。
   非受理tokenは消費しない。停止後の解除判定はこのeventのstate遷移より前。
3. stateがNOMINAL/DEGRADEDなら、level=faultまたはcritical latch非空で
   MRM_COMFORTに入りmrm_since_ns=nowとする。
   それ以外はlevel=degradedならDEGRADED、nominalならNOMINAL。
4. MRM_COMFORT/MRM_EMERGENCYは、watchdogが回復してもMRMを維持する。
   speed<=v_stop_epsならstop_since_nsがnullのときnowで開始。
   speed>v_stop_epsならnullへ戻す。
   停止がstop_hold_ns以上持続したらSAFE_STOP。
   停止確定しないMRM_COMFORTはnow-mrm_since_ns>=emergency_after_nsで
   MRM_EMERGENCYへ昇格。hold=0は停止eventで即確定。
   SAFE_STOPは明示解除以外で変わらず、stop_since_nsを保持する。

速度上限は状態対応cap（SAFE_STOPは0）とactive channel.speed_capの最小。
ラッチのみ残る回復済みchannelのcapは適用しない。
通常状態への復帰は解除以外にMRMから行わない。

## supervisor.py / snapshot

初回はlast_t_ns=start_ns、speed=initial_speed、channel記憶は上記初期値。
初期化だけではwatchdog/latchを評価せず、各eventで物理入力を更新してから
watchdogとlatchを1回ずつ評価する。空event列も有効。
戻り値は `{trace,snapshot}`。各trace行は
`{t_ns,kind,state,speed_cap,active_channels,latched_critical,clear_accepted}`。
clear_acceptedは解除受理eventのみTrue。他はFalse。
snapshot_checkpoint行だけ追加キーcheckpointにそのevent処理後snapshotを入れる。

snapshotは `{version:1,config_sha256,last_t_ns,speed,channels,latch}`。
config_sha256はconfigの**必須キーのみ**（channelsの必須キーのみを含む）を
`json.dumps(sort_keys=True,separators=(",",":"),allow_nan=False)`でUTF-8化したsha256。
configのchannels順序はこの指紋に含む。数値表現1と1.0も指紋では区別する。
channelsはid辞書、latchはmemoryそのもの。aliasを共有せずコピーして返す。

initial_snapshotを渡した場合、version型/値、指紋、全channelの型と範囲、
latchの型・状態整合性、last_t_ns>=start_ns、speedを検証して復元する。
last_heartbeat_nsはnullかstart以前も含む0〜last_t_ns、
elapsedは整数0〜10**20、raw_fault/confirmedはbool。
raw=Trueならrecover_elapsed=0、raw=Falseならfault_elapsed=0。
channel辞書のid集合はconfigと厳密一致。
全イベントt_ns>=snapshot.last_t_nsを要求する。
復元時にwatchdog/latchを追加評価しない。
全logのtraceのsuffixと、途中snapshot+残りeventのtraceは完全一致し、
最終snapshotもJSON値として完全一致する。consumed token・timerを失わないこと。

## 実行条件

CPython 3.10+、標準ライブラリのみ。ネットワーク・スレッド・実時刻は禁止。
実数比較は Python の `math.isclose(actual, expected, abs_tol=1e-8, rel_tol=1e-10)` と同じ判定、すなわち `|actual-expected| <= max(1e-8, 1e-10*max(|actual|,|expected|))`。trace・snapshot 内の speed cap などの実数値にもこの判定を適用し、整数・構造・trace の順序などの離散値は厳密一致。
性能の参考値は32channel・2000eventの大規模入力で、
単発実行の実経過時間1.0秒未満。
この値は現在は合否に使わない（非採点）。基準CPUと時間予算をownerが定めるまで参考値とする。

```text
python3 -B starter/test_smoke.py
python3 -B generator/generate.py --seed 7 --output samples/practice_seed_7.json
python3 -B generator/generate.py --seed 19 --output samples/practice_seed_19.json
```

ケースディレクトリから実行。smokeは形だけを検証し未修正でも成功。
samplesのscenarios各要素をrunへ渡す。生成器VERSION=1.0.0、32bit LCG、seed下位32bit。
合成入力のみ。実機の安全保証ではない。pass line・予算・ready・ID確定はowner判断。
