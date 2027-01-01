# autonomy-agent-bench

[English](../README.md)

Autoware等の自動運転ソフトウェアを調査・修正・拡張するLLM agentの評価基盤。
単発の競技問題に加えて、コード・設定・ログ・通信をまたぐ開発作業を評価する。

## 主比較表（2026-12-20 更新）

承認済みの現役モデルを統合掲載します。各並列列は必須4ケース各3試行の12件、合計は36件です。数値は合格数／予定試行数で、未採点のインフラエラーも分母に含みます。`-` は未計測・未記録・所定件数のバッチなしです。平均時間は失敗・インフラエラーを含む各試行の `duration_seconds` の算術平均で、段階全体の経過時間ではありません。`n` は時間の計測件数です。

| モデル | ノード | クライアント | 1並列 /12 | 2並列 /12 | 4並列 /12 | 合計 /36 | 平均時間 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| [DeepSeek-V4.1-Flash-1214 (EXL3)](run-records.md#office-deepseek-opencode-dec) | 2-node Spark | OpenCode 2.5.1 | 12/12 | - | - | - | 465.42 s (n=12) |
| [DeepSeek-V4-Flash-Vision-Exp](run-records.md#office-vision-opencode-20261220) | 2-node Spark | OpenCode 2.5.1 | 11/12 | 12/12 | 12/12 | 35/36 | 976.41 s (n=36) |
| [DeepSeek-V4.1-Flash-1214 (EXL3 1.55bpw)](run-records.md#home-deepseek-opencode-p1-dec) | 1-node Spark | OpenCode 2.5.1 | 12/12 | 12/12 | 12/12 | 36/36 | 799.93 s (n=36) |
| [Qwen4-35B-A3B](run-records.md#home-qwen4-20261219) | 1-node Spark | OpenCode 2.5.1 | 12/12 | 11/12* | 11/12 | 34/36* | 1316.93 s (n=36) |
| [Qwen3.8-Flash-Next (FP4)](run-records.md#flashnext-opencode-20261220) | 1-node Spark | OpenCode 2.5.1 | 8/12* | 0/12* | 0/12* | 8/36* | 419.06 s (n=36) |
| [Claude Sonnet 5.5](run-records.md#sonnet-oct) | Cloud | Claude Code (version -; host) | 12/12 | - | - | - | 161.79 s (n=12) |

- 2 台 Flashは2026-12-18 UTC開始。並列記録は各4試行のため `/12` 列と `/36` 合計は `-`。平均は逐次12件のみです。
- Visionは2026-12-20 UTC開始の `-r2` 36件のみ。初回起動失敗36件は別バッチとして除外。平均は1／2／4並列で673.10／854.17／1401.95秒。要求・実応答モデルは `deepseek-v4-flash-vision-exp`。画像入力専用の評価ではありません。
- 1 台 FlashとQwen4は2026-12-19 UTC開始。*Qwen4は2並列で未採点のインフラエラー1件、4並列で採点不合格1件。採点済みは12／11／12件、計35件ですが、表の分母は12／12／12、計36を維持します。cache読取は未計測。
- Flash Nextは2026-12-20 UTC開始、FP4・TensorFold・native arm64。*採点済みは8／0／0件（計8件）、未採点インフラエラーは4／12／12件（計28件）で、表では固定分母に含めます。採点済み8件は全合格で、0/12は採点不合格12件という意味ではありません。平均は1／2／4並列で1029.74／138.35／89.09秒。`budget_metrics_missing` 28件のうち27件はproviderの `NoRoom` エラーで終了、1件は完了したもののegressの指標が欠損。短い経過時間を正常なモデル応答速度と解釈しません。要求モデルは `qwen3.8-flash-next-fp4`、実応答モデルは採点済み8件で一致、他28件は未記録。cache読取は8件で計測、28件で欠損。保存launcherのhashは照合済みですが、OpenCode Dockerfileはマニフェストに固定されていません。過去記録は別扱いです。
- OpenCode 2.5.1は隔離コンテナ、4 CPU・8 GiB、壁時計3,600秒、出力128,000 token、モデル発行tool 200回・上流200 request、採点上限1,800秒。実行時Dockerfileの保存証跡は不完全です。Qwen4はNVFP4・arm64で、2 台構成とimage IDが異なります。Sonnetは2026年10月のcloudモデル・host上のClaude Codeで、版と保存launcherが未確認。平均は逐次12件のみです。
- クライアント・隔離・tool権限・image・cache・実行条件の同等性を全行で確認した順位表ではありません。条件差・欠損を注記して測定済み値を掲載します。詳細なUTC日付・試行別結果・SHA-256はリンク先、[掲載規約](../AGENTS.md#benchmark-invariants)と[英語版の参考表](../README.md#reference-results)も参照してください。
- 12月の DGX Spark で4ケースを各1回実行した記録の測定条件は [December 2026 DGX Spark runs](run-records.md#december-2026-dgx-spark-runs) を参照してください。各3試行に満たないため主比較表には含めません。

## ケース

**ready 4件。**

- ALG-001・ALG-002・INT-001 は、固定 snapshot に意図的に入れた障害で、上流に実在するバグではない。
- FEAT-001 は、上流にある機能を snapshot から外したもの。
- 4件とも autoware_core 1.10.0（Apache-2.0）を使う。

| 系統 | ケース | 状態 |
|---|---|---|
| アルゴリズムのバグ解析 | [ALG-001](https://github.com/1222-takeshi/autonomy-agent-bench/issues/2): 姿勢補間のヨー角±180°境界 | ready（注入障害） |
| アルゴリズムのバグ解析 | ALG-002: Uターンの復路で横偏差がずれる | ready（注入障害） |
| システム統合のバグ解析 | [INT-001](https://github.com/1222-takeshi/autonomy-agent-bench/issues/3): topicは見えるが届かないROS 2通信（実DDS通信で採点） | ready（注入障害） |
| アルゴリズムの機能実装 | [FEAT-001](https://github.com/1222-takeshi/autonomy-agent-bench/issues/4): 停止点を保持する軌跡再サンプリング | ready（上流の機能を外したもの） |

統合系はQoS・DDS・namespace/remapping・TF・stamp/clockを対象に含める。
原因の説明、機能の合否、回帰、作業時間、tokens、ツール操作を別々に記録する。

**評価対象と draft の区別**

- 正式評価の対象は、`cases/catalog.json` に登録された ready 4件（ALG-001・ALG-002・INT-001・FEAT-001）のみで、すべて C++／ROS 2 のケースである。
- `cases/drafts/` にある公開スターター（8題材、言語単位10件: Python 8件・C++17 1件・Rust 2021 1件）はいずれも未昇格の draft で、catalog には登録されておらず、正式評価の集計対象に含まれない。
- Python／C++／Rust の3言語で同一題材を比較する計画は [language-matrix.md](language-matrix.md) に書かれた設計段階の将来計画であり、現行の提供状態ではない。

## 使い方

Python 3.10以上。以下の静的な検査は標準ライブラリのみ。別途、回帰比較のテスト（`tests/pytest/test_compare_baselines.py`）には pytest 9.1.0 が必要（[導入手順](baseline-snapshots.md#出力と終了コード)）。現時点のコマンドは静的な台帳検査であり、モデル・ROS・ケースを実行しない。ケースの実行には、ほかに非公開の bundle と採点テスト、Docker、ケースの image（[`build-images` での構築](portable-host.md#ネイティブイメージの構築)）が必要。INT-001 の image の構築には利用者が準備する Autoware の interface specs も必要で、実モデルの[隔離実行](sandbox.md)には Docker Engine 28 以降が必要。

```sh
python3 -m bench.catalog cases/catalog.json
python3 -m unittest discover -s tests -v
python3 -m bench.catalog cases/catalog.json --require-ready
```

最後のコマンドは、全ケースが ready なので通る。
`--require-ready`が通っても実行・証拠の真正性を検証したことにはならず、管理者の再現確認が別途必要。

## 構成と次の段階

- [cases/catalog.json](../cases/catalog.json): 候補と再現・昇格条件。revision等の未決値はnull。
- [ケース作成規約](case-conventions.md)
- [docs/protocol.md](protocol.md): 入出力、採点、状態遷移、データ境界。
- [docs/verify.md](verify.md): 隔離containerで1パッケージを構築・テストする採点controller。
- [docs/runner.md](runner.md): readyケースを1回agentに解かせ、編集範囲・予算・改変を確かめて採点し、実行記録を残すrunner。
- [docs/sandbox.md](sandbox.md): 実モデルのagentを、外へはモデルのendpointにしか出られないcontainerで動かすlauncherと中継。
- `bench/catalog.py` / `tests/`: metadata検査とnormal/edge/invalid/regressionのテスト。
- GitHub-hosted CI: 単体テスト・回帰比較の pytest テスト・catalog・Python構文・baseline snapshot の schema（JSON）・差分空白を検査。ROSやモデルは起動しない。[CI運用](ci.md)。

各ケースは、固定source・環境・隔離実行・参照修正・誤修正・回帰を用意してからreadyへ進めた。
候補bundle・採点用テスト・参照修正・検証記録はrepo外に保管し、catalogにはSHA256だけを記録する。
採点imageは、ALG-001が `cases/env/ros-humble-cpp/`、ほかのケースが `cases/env/<ケースID小文字>/` のDockerfileから作る。どのimageにも、編集対象のパッケージは入れない。build は apt の版を固定しないため bit 単位では再現しない。catalog が固定する image ID の tar を正本とする。
標準runnerでは実モデルのエージェントをsandboxのcontainerで起動する。

## データと出典

このrepoはpublic。第三者source・rosbag・地図・大きな生成物・raw結果・参照解はcommitしない。
取得元、revision、ライセンス、artifactのSHA256を記録し、候補側には問題に必要なsnapshotだけを渡す。
registryへ公開しないimageは、`runtime.image`の`@sha256:`にローカルのimage IDを記録する。保管したtarを`docker load`して使い、tarのSHA256は検証記録に残す。
実車・実ネットワークの設定変更や走行試験を評価に含めない。コードと文書は[Apache-2.0](../LICENSE)。bundleに含める上流のsourceは各repositoryのライセンス（catalogの`source.license`）に従う。第三者データを追加する場合は出典と利用条件を確認する。

- [Autoware公式インストール手順](https://docs.autoware.org/main/installation/autoware/source-installation/): 対象revisionに合うROS環境を選び、ケースごとに固定する。
- [ROS 2公式QoS仕様](https://github.com/ros2/ros2_documentation/blob/humble/source/Concepts/Intermediate/About-Quality-of-Service-Settings.rst): 提供/要求の互換性と遅延参加の契約を参照する。
