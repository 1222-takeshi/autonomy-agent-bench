# INT-007: 決定的 DAG ランタイム（候補ドラフト）

実在製品の不具合を主張しない合成課題。Python 3.10 以上の標準ライブラリのみ。
スレッド、通信、実時計は使わない。未実装スターターの smoke 成功は正解を意味しない。

## 編集範囲と API

編集するのは `starter/ringbuf.py`、`starter/scheduler.py`、`starter/runtime.py` の3つ。
`checks.py` は読み取り専用の汎用検証補助。入力は変更しない。
`runtime.run(data)` は以下の有限イベント系を最初から最後まで検証・実行する。
無効値は、空配列・未発火イベント・無購読 topic に含まれる場合も実行前に `ValueError`。
すべての object は列挙したキーのみを必須とする。リストは JSON 配列、整数に bool は含まない。
識別子は空でない ASCII 英数字・アンダースコア列。重複 ID・重複辺・重複入力は禁止。
上限予算は owner 判断待ち。巨大な入力を実運用へ直接適用しない。

## 入力

ルートのキーは `topics,nodes,edges,publishers,timers`（すべて配列）。

- topic: `{id,capacity,overflow_policy}`。capacity は1以上の整数、policy は
  `drop_oldest` または `drop_newest`。
- node: `{id,base_priority,execution_cost_ns,deadline_ns,inputs,sync_mode,sync_slop_ns,barrier_start_ns,barrier_step_ns}`。
  base_priority は任意の整数。他の数値は0以上の整数、ただし barrier_step_ns は1以上。
  inputs は既知 topic ID の配列。sync_mode は `watermark` または `window`。
  選択されない mode のパラメータも検証する。
- edge: `[upstream_id,downstream_id]`。両端は既知 node。自己辺・サイクルは禁止。
  辺は優先度依存のみを表し、メッセージや実行トークンを生成しない。
- publisher: `{id,topic,arrival_ns,t_ns,actions}`。arrival_ns は到着時刻、t_ns はデータ時刻。
  いずれも0以上の整数で互いの大小制約なし。actions は
  `{kind,node_id}` の配列。kind は `unsubscribe` / `resubscribe`、対象は既知 node。
  publisher は1回の発行イベントであり、ID は全 publisher 間で一意。
- timer: `{node_id,start_ns,period_ns,count}`。入力 topic のない既知 node のみ。
  node ごとに timer は高々1個。start_ns,count は0以上、period_ns は1以上の整数。
  count=0 でも全フィールドを検証。イベント時刻は start_ns+i*period_ns（0<=i<count）。

## ringbuf.py

`RingBuffer(capacity,overflow_policy)` は購読 node/topic ごとの独立 FIFO。
`enqueue(item)` の item は `{seq,t_ns,generation,actions}`。
数値3つは0以上の整数、actions はリスト（内容は runtime が検証）。seq は投入試行ごとに厳密増加。
単調性検査は破棄した試行も含む。満杯なら oldest は先頭を破棄して新規を格納、newest は新規を破棄。
戻り値は破棄 item、破棄なしは None。外部から item を後で変更しないこと。
`peek()` は先頭の浅いコピー、`pop()` は先頭を配送して返す。空ならどちらも None。
`cancel()` は未配送全件を取り消し、件数を返す。取消は破棄・配送ではない。
`snapshot()` は `last_enqueued_seq,last_delivered_seq,dropped_count,queued_seqs`。
ring の初期 last_enqueued_seq・last_delivered_seq は -1。enqueued は実際に格納した最後、delivered は pop した最後。
drop/cancel は delivered を更新しない。newest 破棄は enqueued も更新しない。

## scheduler.py

`Scheduler(nodes,edges)` の nodes は `{id,base_priority}` の配列。
`priorities(active)` は全 node の実効優先度辞書。active は既知 ID の list/tuple/set。
各 node の値は、自身の base と、1辺以上下流にある active な全子孫の base の最大値。
非活性の中継点は伝播を止めないが、その base 自体は他 node へ寄与しない。
多段・diamond でも同じ定義。初期化で閉路を ValueError にする。
`select(jobs,active)` は job の浅いコピー、空なら None。
job は `{node_id,ready_time_ns,generation,seq}`、ID は既知、数値は0以上の整数。
全 job を検証後、`(-effective_priority,ready_time_ns,node_id,generation,seq)` の辞書式最小を選ぶ。

## runtime.py の離散イベント意味論

単一 CPU、非プリエンプティブ、開始時刻0。全 node は enabled、generation=0。
各 topic の seq は0から。発行を `(arrival_ns,id)` 順に処理して割り当てる。
同時刻は全 publisher を ID 順、その後 timer を node_id・timer連番順に取り込む。
到着が callback 完了と同時刻なら到着を先に処理する。
入力配列の並べ替えは出力に影響しない（actions 配列の順序は意味を持つ）。

発行時点で enabled の購読だけへ、同じ topic seq・現世代で enqueue。
無効 node 宛の到着は未受理であり、4分類・pending に含めない。
入力のない node は timer でのみ発火する。timer 待機列には容量制限なし。
入力のある node は各 ring の FIFO head を確認し、以下の場合にだけ実行候補となる。

- watermark: 全 head の t_ns >= 現 watermark。初期値 barrier_start_ns。
  発火で全 head を1個ずつ pop し、watermark += barrier_step_ns。
- window: 全 head が存在し `max(t_ns)-min(t_ns) <= sync_slop_ns`（等号を含む）。
  発火で全 head を1個ずつ pop。watermark は変更しない。

head を飛ばさない。不適合 head は残り、overflow・取消以外では消えない。
これは近似時刻同期の探索・最近傍結合ではない。破棄をバリア達成として数えない。
全入力を pop した時点でのみ delivered watermark が進む。
候補の ready_time_ns は使用 head の到着時刻の最大、seq はその seq の最小。
timer は発生時刻が ready_time、timer連番が seq。候補の generation は現世代。
ring または timer待機列に1件以上ある node は、バリア待ちでも active として優先度を継承させる。
各選択時に priorities を再評価する。

開始 now、完了 now+execution_cost_ns。実行中にも到着は蓄積され overflow する。
完了時、実行した入力を topic ID 順、その中の actions は記載順で適用する。
action ごとに対象 generation を1増やし、unsubscribe は disabled、resubscribe は enabled にする。
既存の待機 ring 全件・timer待機全件を直ちに取消。実行中の callback 自身は取消対象外。
同一状態への action も世代を増やす。取消は delivered・drop を進めない。
以後の到着は新世代。これにより既に待機していた旧世代 callback は発火しない。

候補がなければ次の到着時刻へ進む。外部イベントが尽きてバリア待ちのみなら停止。
未発火分を勝手に失敗・配送扱いにしない。cost=0 でも有限入力なので終了する。

## 出力と採点精度

`{trace,counts,finish_ns,pending_count,subscriptions}`。
trace は選択順の job キーに `start_ns,finish_ns,inputs,late` を追加。
inputs は topic ID -> seq（timer は空辞書）。
counts は `executed_on_time,executed_late,dropped_overflow,canceled_stale`。
実行の単位は消費入力数（timer は1）、overflow と取消の単位は配送予定 item 数。
多入力 callback 1回なら k 入力分を同じ分類へ加算する。
`finish <= ready_time+deadline_ns` は on_time、超過だけ late。
破棄・取消・pending を deadline miss に重ねて数えない。
finish_ns は最終シミュレーション時刻（空なら0）。
subscriptions は node ID -> `{generation,enabled,barrier_watermark_ns,topics}`、topics は各 snapshot。
すべて整数・bool・構造を厳密一致で比較する。

## 公開コマンド

このディレクトリを基準に実行する。

```sh
python3 -B starter/test_smoke.py
python3 -B generator/generate.py --seed 7 --output samples/practice_seed_7.json
python3 -B generator/generate.py --seed 19 --output samples/practice_seed_19.json
```

smoke は空実行と API 型のみを確認し、未実装でも exit 0。正しさの基準には使わない。
公開 seed は練習用。generator は version 1.0.0、32-bit LCG、seed 下位32bitを状態とし、
state=(1664525*state+1013904223) mod 2^32。
JSON はキー整列、区切り文字空白なし、非有限値禁止、末尾改行あり。
ready 化・予算・pass line・catalog 採用は owner の別判断が必要。
