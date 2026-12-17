# autonomy-agent-bench

[English](../README.md)

Autoware等の自動運転ソフトウェアを調査・修正・拡張するLLM agentの評価基盤。
単発の競技問題に加えて、コード・設定・ログ・通信をまたぐ開発作業を評価する。

## モデル比較と運用方針 (26/12/17 更新)

構成ごとに保存済みの実行結果を示します。各分数は合格した実行数／終了記録の件数です。[集計CLI](runner.md#集計) が出す採点対象の合格率は、実行基盤のエラーを分母から除きます。— は出典に該当する結果がないことを示します。

実行時のクライアント・環境・予算・試行回数は構成によって異なります。ホスト実行と試行運転は参考値、セットアップとファイル操作専用アダプターの結果は動作確認用です。再現可能なモデル比較には、採点境界の検証と実行条件の統一が必要です。テスト内訳・所要時間・使用量は各行の記録を参照してください。

ケースを追加したら、運用中の他モデルでも同じ条件で実行します。古いモデルは順次アーカイブし、結果は保存します。

| モデル | 実行構成 | 結果の用途 | ALG-001 | ALG-002 | INT-001 | FEAT-001 | 記録合計 | 出典 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Claude Haiku 5.5 | 2026-10 · Claude Code（ホスト実行） | 参考値 | 3/3 | 3/3 | 3/3 | 3/3 | 12/12 | [記録](run-records.md#haiku-oct) |
| Claude Sonnet 5.5 | 2026-10 · Claude Code（ホスト実行） | 参考値 | 3/3 | 3/3 | 3/3 | 3/3 | 12/12 | [記録](run-records.md#sonnet-oct) |
| Ornith 1.5 35B-A3B (NVFP4) | 2026-10 · Claude Code（Docker） | Docker 実行記録 | 2/3 | 3/3 | 2/3 | 2/3 | 9/12 | [記録](run-records.md#ornith-oct) |
| Ornith 1.5 35B-A3B (NVFP4, 128K) | 2026-10 · Claude Code（Docker） | Docker 実行記録 | 3/3 | 2/3 | 2/3 | 0/3 | 7/12 | [記録](run-records.md#ornith-128k-oct) |
| Ornith 1.5 122B (EXL3) | 2026-10 · Claude Code（Docker） | Docker 実行記録 | 3/3 | 3/3 | 3/3 | 0/3 | 9/12 | [記録](run-records.md#ornith-122b-oct) |
| Qwen3.8 Flash Next (FP4) | 2026-10 · Claude Code（Docker） | Docker 実行記録 | 3/3 | 3/3 | 3/3 | 2/3 | 11/12 | [記録](run-records.md#qwen38-oct) |
| Ornith 1.5 35B-A3B (NVFP4) | 2026-12-16 · Claude Code（Docker） | Docker 実行記録 | 1/1 | 1/1 | 1/1 | 0/1 | 3/4 | [記録](run-records.md#ornith-dec) |
| Qwen3.8 Flash Next | 2026-12-16 · Claude Code（Docker） | Docker 実行記録 | 1/1 | 1/1 | 1/1 | 0/1 | 3/4 | [記録](run-records.md#qwen38-dec) |
| DeepSeek V4.1 Flash 1214 (1-bit, 32K) | 2026-12-16 · Claude Code（Docker） | Docker 実行記録 | 0/1 | 0/1 | 0/1 | 0/1 | 0/4 | [記録](run-records.md#deepseek-1bit-32k) |
| DeepSeek V4.1 Flash 1214 (2-bit) | 2026-12-16 · Claude Code（Docker） | Docker 実行記録 | 0/1 | 0/1 | 0/1 | 0/1 | 0/4 | [記録](run-records.md#deepseek-2bit) |
| DeepSeek V4.1 Flash 1214 (Mia EXL3) | 2026-12-16 · Claude Code（Docker） | Docker 実行記録 | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 | [記録](run-records.md#deepseek-mia) |
| DeepSeek V4.1 Flash 1214 (1-bit, 128K) | 2026-12-17 · Claude Code（Docker） | Docker 実行記録 | 1/1 | 1/1 | 0/1 | 0/1 | 2/4 | [記録](run-records.md#deepseek-1bit-128k) |
| Qwen4 35B-A3B | 2026-12-16 · Claude Code（Docker） | 事前確認のみ | — | — | — | — | — | [記録](run-records.md#qwen4-smoke) |
| GPT-6 Luna | 2026-12-16 · Codex CLI（ホスト実行） v1 | 参考値 | 0/1 | 1/1 | 1/1 | 1/1 | 3/4 | [記録](run-records.md#gpt-6-luna-aab) |
| GPT-6 Luna | 2026-12-16 · Codex CLI（ホスト実行） v2 | 参考値 | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 | [記録](run-records.md#gpt-6-luna-aab2) |
| GPT-6.2 Sol | 2026-12-16 · Codex CLI（ホスト実行） v1 | 参考値 | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 | [記録](run-records.md#gpt-62-sol-aab) |
| GPT-6.2 Sol | 2026-12-16 · Codex CLI（ホスト実行） v2 | 参考値 | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 | [記録](run-records.md#gpt-62-sol-aab2) |
| Ornith 1.5 35B-A3B (NVFP4) | 2026-12-16 · ファイル操作専用アダプター | 動作確認 | 0/1 | 0/1 | 0/1 | 0/1 | 0/4 | [記録](run-records.md#ornith-file) |
| DeepSeek V4.1 Flash 1214 (1-bit) | 2026-12-16 · ファイル操作専用アダプター | 動作確認 | 0/1 | 0/1 | 0/1 | 0/1 | 0/4 | [記録](run-records.md#deepseek-file) |
| Qwen4 35B-A3B | 2026-12-16 · ファイル操作専用アダプター | 動作確認 | 0/1 | 0/1 | 0/1 | 0/1 | 0/4 | [記録](run-records.md#qwen4-file) |
| Qwen3.8 Flash Next | 2026-12-16 · ファイル操作専用アダプター | 動作確認 | 0/1 | 0/1 | 0/1 | 0/1 | 0/4 | [記録](run-records.md#qwen38-file) |
| DeepSeek V4.1 Flash 1214 (2-bit) | 2026-12-16 · ファイル操作専用アダプター | 動作確認 | — | — | — | — | — | [記録](run-records.md#deepseek-2bit-file) |
| Ornith 1.5 35B-A3B (NVFP4) | 2026-10-20 · Docker 試行 | 参考値 | 1/2 | — | — | — | 1/2 | [記録](run-records.md#ornith-pilot) |
| Qwen3.8 Flash Next (FP4) | 2026-10 · 集計対象外のセットアップ試行 | 動作確認 | 0/2 | 0/2 | 0/2 | 0/2 | 0/8 | [記録](run-records.md#qwen38-discarded) |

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
初期の少数例はケースごとに報告する。LiveCodeBenchのスコアには別の評価手順を用いる。

## 使い方

Python 3.10以上、標準ライブラリのみ。現時点のコマンドは静的な台帳検査であり、モデル・ROS・ケースを実行しない。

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
- GitHub-hosted CI: テスト・catalog・Python構文・差分空白を検査。ROSやモデルは起動しない。[CI運用](ci.md)。

各ケースは、固定source・環境・隔離実行・参照修正・誤修正・回帰を用意してからreadyへ進めた。
候補bundle・採点用テスト・参照修正・検証記録はrepo外に保管し、catalogにはSHA256だけを記録する。
採点imageは、ALG-001が `cases/env/ros-humble-cpp/`、ほかのケースが `cases/env/<ケースID小文字>/` のDockerfileから作る。どのimageにも、編集対象のパッケージは入れない。build は apt の版を固定しないため bit 単位では再現しない。catalog が固定する image ID の tar を正本とする。
実モデルはsandboxのcontainerで動かす。比較の前に、隔離の検証（逃げる子プロセス・時間切れ・改ざん）と比較対象モデルのrun設定を固定する。

## データと出典

このrepoはpublic。第三者source・rosbag・地図・大きな生成物・raw結果・参照解はcommitしない。
取得元、revision、ライセンス、artifactのSHA256を記録し、候補側には問題に必要なsnapshotだけを渡す。
registryへ公開しないimageは、`runtime.image`の`@sha256:`にローカルのimage IDを記録する。保管したtarを`docker load`して使い、tarのSHA256は検証記録に残す。
実車・実ネットワークの設定変更や走行試験を評価に含めない。コードと文書は[Apache-2.0](../LICENSE)。bundleに含める上流のsourceは各repositoryのライセンス（catalogの`source.license`）に従う。第三者データを追加する場合は出典と利用条件を確認する。

- [Autoware公式インストール手順](https://docs.autoware.org/main/installation/autoware/source-installation/): 対象revisionに合うROS環境を選び、ケースごとに固定する。
- [ROS 2公式QoS仕様](https://github.com/ros2/ros2_documentation/blob/humble/source/Concepts/Intermediate/About-Quality-of-Service-Settings.rst): 提供/要求の互換性と遅延参加の契約を参照する。
