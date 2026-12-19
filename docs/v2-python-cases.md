# v2向けPython 6ケース案

既存ready 4題に追加する6題の公開draft。全て純Python標準ライブラリ・offline・
決定的な合成課題で、上流の実在バグとは主張しない。
**状態はdraft、source.kind=candidate。仮IDの確定とready昇格はowner判断待ち。**
既存draftと [catalog](../cases/catalog.json) は変更していない。
v1の採点・結果・比較表も変更しない。

| 仮ID | directory / 課題 | category / proposed track | 主に狙う難しさ |
|---|---|---|---|
| FEAT-002 | [trajectory_epoch](../cases/drafts/trajectory_epoch/README.md) / 時刻付き軌道v2の一貫した導入 | planning/control / feature_implementation | codec・補間・制御の3モジュール以上を揃え、epoch ns、frame変換、最短yaw、後退符号を同時に保つ |
| INT-002 | [stop_release_gate](../cases/drafts/stop_release_gate/README.md) / 停止解除gateと古い経路イベント | state_machine / integration_debug | events・stateをまたぐ同時刻順序、旧世代、requestラッチ、重複、dwell、FAULTの相互作用 |
| INT-003 | [callback_generation](../cases/drafts/callback_generation/README.md) / callback再入と購読世代の配送取消 | deterministic_concurrency / integration_debug | executor・subscriptionsをまたぐFIFO、購読順と世代、取消skip、再入limitの整合 |
| ALG-003 | [fixed_lag_replay](../cases/drafts/fixed_lag_replay/README.md) / 固定lagの遅着観測・訂正再生器 | localization/perception / feature_implementation | 仕様から遅着・seq置換・checkpoint・速度再計算を実装する。仮IDは移行前の候補名で、trackとは別にownerが確定する |
| FEAT-003 | [resource_window_planner](../cases/drafts/resource_window_planner/README.md) / 時間窓と残エネルギーを満たす厳密経路 | constrained_planning / feature_implementation | 最大256ノード・4096辺のDAGで予算と窓を最適化し、待機で同着になるprefixの辞書順まで厳密に再構成する |
| ALG-004 | [swept_disc_intervals](../cases/drafts/swept_disc_intervals/README.md) / 非同期軌道の連続接触区間 | numerical_geometry / feature_implementation | 仕様から非同期補間、半径0・接線・点接触、epoch差分、複数区間の結合を実装する。仮IDはowner判断待ち |

## 検証の範囲

公開素材は [case conventions](case-conventions.md) のlayoutに従い、README、未解決starter、
import/interface形状だけを確認するsmoke、version付きseed generator、入力だけのsamples、
metaを持つ。各READMEで型・単位・frame・不正入力・編集範囲・許可libraryを定義する。
public seedは7と19。再生成方法とSHA-256は各metaに記録している。
新規6題はCPython 3.10以上。imageとしての固定・既存言語間matrixへのportは未実施。

参照解、誤修正、隠しverify、held-out seed、実行記録は公開repo外に保存する。
local control runnerは各controlを新しいコピーで3回実行し、元starterのhashが変わらないこと、
全テスト結果が反復間で一致すること、正常機能の失敗も検出することを確認する。
hash seedを変え、同一process内の再呼出しと入力非変更も確認する。
normal / edge / invalid / regressionを分け、経路は全経路列挙、追跡は全履歴再計算、
幾何は有理数の厳密判定と整数平方根による根の隔離を使う独立oracleと照合する。
参照とoracleは端点を有理数と平方根で厳密に保持し、隙間1e-12秒との比較を
有理数の不等式で判定する。参照は共通knot分割、oracleはsegment対の走査を使う。
入力floatは二進表現の値で判定し、空間epsilonで接触を増やさない。
根が無理数の場合は、参照は有理数二分探索、oracleは整数平方根で上下界を求め、
両界が同じfloatへ丸められるまで精密化して出力する。等号前後・共有knot・
非同期knot・大きなepochの回帰を含め、区間数は端点の数値許容誤差と別に比較する。
plannerは小規模全列挙との照合に加え、指数個の経路を持つDAGと最大サイズを
1入力5秒のoffline検査で確認する。大規模入力の期待値は構造から別途導出する。
これは信頼されたcontrolのローカル検証で、悪意あるcandidateを隔離する採点runnerではない。

改訂版0.2.0ではreplay・幾何・plannerの3題を実装ひな形からの課題とする。
trajectoryはcodec・補間・制御の横断変更を維持する。
debug2題は複数ファイルに相互作用する不具合を持たせ、既知の修正箇所の部分集合、
単一モジュール置換、旧版の局所修正、単純な総当たりなどの対抗案を非公開で検査する。
列挙した対抗案の不合格は全ての短い解法が不可能であることの証明ではない。
入力・starter・採点変更前の素材とrun記録は保存し、改訂版の再実行と区別する。

controlの詳細な入力・結果・hash・環境・実行コマンドは非公開記録を正とする。
集計はモデルの評価結果ではない。強いモデルでも手数が増えるよう設計したが、
Sonnet等の失敗率やモデル差は未測定で、難易度を保証しない。

## 残る採用条件

ready用の固定image、bundle、採点隔離、source分類の確定、共通予算は未決。
[protocol](protocol.md) と [verify](verify.md) の現行ROS採点へ接続する変更は含めない。
今回のcontrol検証だけでcatalog readyとはしない。
独立レビューを終えたverified-candidate判定も、ready昇格と分けてownerが確認する。
最終ID、実モデルを用いた校正、公開後の既知性の扱いを決めてからv2採用へ進む。
