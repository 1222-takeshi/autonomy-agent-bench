# 停止解除gateと古い経路イベント

`gate.run(data) -> list[dict]` を修正する。編集可能は `starter/gate.py`、`starter/events.py`、`starter/state.py`。
検証・同時刻の順序付け・世代別の状態更新をまたいで修正する。
その他は読み取り専用。入力は `hold_ns`（0〜10**12）、`timeout_ns`（1〜10**12）、
`events`（0〜256個）。イベントは `{t_ns,epoch,kind}`、epochは整数0〜10**9。
kindはroute/hazard/clear/stopped/request/tick。

全入力検証後、`(t_ns, kind優先度, 元の配列index)` 順で処理する。
kind優先度はroute→hazard→clear→stopped→request→tick。
各処理後に `{t_ns:そのイベント時刻,epoch:現在世代,state:現在状態}` を返す。
重複・無視イベントにも1行を出す。座標frameはなく、時間は整数ns。

初期値: epoch=0、世代開始時刻=0、state=BLOCKED、clear/stopped時刻なし、requestなし。

- route: 現在より大きいepochだけ採用し、世代開始をその時刻とし初期状態へ戻す。
  同じepoch以下は完全に無視。他kindは現在epochと一致したものだけ採用する。
  無視イベントではtimerも進めない。
- hazard: clear/stopped/requestを全て取り消す。DRIVEからなら世代開始時刻も今に更新してBLOCKEDへ。
  それ以外では世代開始時刻は変えない。
- clear/stopped: それぞれ最初の受信時刻を保存。重複しても時刻を延長しない。
  request: 解除要求を保存（保持完了前でもラッチ）。tickはデータを更新しない。
- 採用イベントごとに状態再評価。DRIVE/FAULTはhazard（DRIVEのみ）と新routeを除き固定。
  他状態は、まず `t_ns-世代開始 >= timeout_ns` ならFAULT。
  clearまたはstoppedがなければBLOCKED。
  両方ある場合 `t_ns-max(clear時刻,stopped時刻) < hold_ns` ならHOLD。
  dwellを満たせばrequestありでDRIVE、なしでREADY。
  timeoutと解除可能時刻が一致した場合はFAULTが優先。
- FAULTからは新routeでのみ復帰。新routeは同じ時刻の後続イベントを新世代として受ける。

例: hold=5、timeout=100でt=1 clear、t=3 stopped、t=4 request、t=8 tickなら
状態列はBLOCKED,HOLD,HOLD,DRIVE。DRIVE後の古い世代のhazardは無視する。
練習生成器は2世代のraceを含むが、全ての優先度・等号境界は網羅しない。
制約: DDS通信や制動物理は模擬せず、離散イベントのgateのみ。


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
