# v3 高難度ケースの試作

以下は合成データを使う `draft_prototype` です。`source.kind: candidate` とし、
実在する上流バグとの対応は主張しません。採用・ID確定・予算確定はオーナー確認待ちです。
既存catalogとreadyケースは変更しません。

| 仮ID | 公開ケース | 課題 |
|---|---|---|
| INT-004 | [trajectory_msg_migration](../cases/drafts/trajectory_msg_migration/README.md) | ROS 2メッセージ移行を複数packageと独立consumerで検証 |
| INT-005 | [bag_rewind_localization_stall](../cases/drafts/bag_rewind_localization_stall/README.md) | bag反復再生時の並行ローカライズ停止を修正 |
| ALG-005 | [exact_path_projection_perf](../cases/drafts/exact_path_projection_perf/README.md) | 厳密な経路射影を性能・メモリ予算内で実行 |

各ケースはREADME、未解決starter、stdlibのseed付きgenerator、practice seed 7・19の
入力サンプル、metadataを持ちます。公開smokeはstarterのビルドと最小動作を確認し、
課題の解決や採点合格を意味しません。編集範囲・単位・座標系・異常入力の契約は各READMEを参照してください。

## ハーネスの追加機能

[bench.verify](../bench/verify.py) は既存 `--package PKG` と `--tests DIR` を維持し、
`--extra-package PKG` を反復指定できます。複数package時は `colcon build --packages-up-to`
で依存順にビルドし、選択packageをtestします。入力のbuild/install/logはコピーせず、クリーンに検証します。
`--grader-test PATH` は主package、`--grader-test PKG:PATH` は指定packageへファイルまたは
ディレクトリを配置します。指定先は選択packageに限り、重複配置とsymlinkを拒否します。
追加モードの結果にはpackage別テストとgrader入力digestを記録し、期待テストをpackage別に照合します。
`--require-suite PKG:SUITE` でpackage別の必須suiteも指定できます。plainのsuite名は主packageを対象とします。

[bench.perf_budget](../bench/perf_budget.py) はstdlibのみのAPIとCLIです。
`evaluate(metrics, budgets)` は `pass` / `fail` / `invalid_metric` と各指標の理由を返します。
metricsの `correctness` は必須boolであり、falseなら性能に関係なく不合格です。
CPU秒、p95/p99/最大レイテンシ秒、peak RSS KiBの上限を検査できます。
`calibrated_cpu_ratio` は候補CPU秒 / 校正プローブCPU秒で、予算は参照実装の同じ比率に
許容倍率を掛けて外部で固定します。すべて有限正数とし、重複JSONキー・未知項目・欠損も拒否します。
測定はgrader側が同一条件で行い、候補の自己申告を使いません。校正は隔離や再現記録の代替ではありません。

```sh
python3 -m bench.perf_budget --metrics metrics.json --budgets budgets.json --out verdict.json
python3 -m unittest discover -s tests -v
python3 -m bench.catalog cases/catalog.json
```

## 検証範囲と採用条件

公開unit testはハーネスの後方互換性、入力検証、公開レイアウト、全ファイルhash、
サンプルのバイト単位の再生成、公開ファイルのパス・解答混入の基本検査を行います。
静的検査は実コードの正しさや制御群の合格を証明しません。

参照実装、典型的な誤修正、非公開採点テスト、制御群runnerと生の結果は、すべて
公開リポジトリ外のprivate保管領域に置きます。公開Issue・PR・ログへ転載しません。
制御群は新しいコピーで正常・境界・異常・回帰を検査し、元starterの不変性も確認します。
ROSのホストビルドは2 workers、C++ビルドも並列数2以下とし、Dockerの重い検証を追加しません。
ホストでは `MAKEFLAGS=-j2` も指定します。CMakeの `-D` 変数指定だけでは、colconがmakeへ渡す並列数を制限できません。

採用前には基準実装合格・baseline不合格・各誤修正不合格、複数回の決定性、
依存版と環境の固定、公開情報だけでの解決可能性、予算の妥当性を確認します。
さらに2〜4名の独立read-onlyレビューでBLOCKING/IMPORTANTを解消し、オーナーが判断します。
本変更はreadyへの昇格もREADME比較表への追加も行いません。
