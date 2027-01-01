# callback再入と購読世代の配送取消

ROS 2風busを、実threadを使わずシミュレートする。`executor.run(data) -> dict`。
編集可能は `starter/executor.py` と `starter/subscriptions.py`。
配送queue・再入制御と購読順・世代の整合を修正する。その他は読み取り専用。

入力: `callbacks`（0〜20個）各 `{id,topic,actions}`、`active`（初期購読idを順に列挙）、
`commands`（0〜100個）。idは一意、activeは重複不可、定義済みidのみ。
actionsは各callbackの毎回の呼出しで上から実行する0〜10個の操作。
commands/actionsの操作schemaは共通:

- `{op:"subscribe",id}` / `{op:"unsubscribe",id}`: 定義済みidのみ。
- `{op:"publish",topic,value}`: valueは整数-10**6〜10**6、topicとidは共通の名前形式。
- `{op:"drain",limit}`: limitは整数0〜1000。

publish時に、その時点でactiveな同topicのcallbackを購読開始順でsnapshotし、
各配送 `(id,購読世代,value)` をFIFO末尾へ追加。購読先がなければ何もしない。
unsubscribeはそのidの未実行配送を取り消す。再subscribeは新世代として末尾に追加し、
旧世代の配送は復活させない。activeなidのsubscribeとinactiveなidのunsubscribeはno-op。
publish後の新しい購読者には過去messageを配らない。

drainはFIFOから有効な配送を最大limit個実行。取り消し済み配送のskipはlimitに数えない。
各実行の開始で `[id,value]` をdeliveredへ記録してから全actionsを実行。
callback中のpublishも末尾へ追加する。callback中のdrainは即座にno-opで戻り、
外側drainだけが配送を進める（再入で外側limitを超えない）。
自分自身のunsubscribeも現在のactionsを中断しない。
自己publishやcycleは有効入力であり、drainのlimitで必ず停止させる。
最後に `{delivered:[[id,value],...],pending:有効な未実行配送数}` を返す。
pendingは次のdrainに残るもので、取り消し済み配送は含めない。

例: a,bを同topicに購読、publish(4)、aのactionでbをunsubscribeし再subscribeした場合、
drain後のdeliveredは `[["a",4]]`。bの古い配送は取り消されたまま。
仮想stepだけを扱い、時間単位・幾何frameはない。実DDSの全順序性を主張しない。
練習generatorは再購読とnested drain中心。cycleやlimit=0も契約に含まれる。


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
