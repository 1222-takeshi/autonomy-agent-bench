# autonomy-agent-bench

[English](../README.md)

Autoware等の自動運転ソフトウェアを調査・修正・拡張するLLM agentの評価基盤。
単発の競技問題に加えて、コード・設定・ログ・通信をまたぐ開発作業を評価する。

## モデル比較と運用方針 (26/12/18 更新)

全4ケースの採点と必須メトリクスが揃い、元記録から再現できる構成が2つ以上ある場合に比較表を掲載します。ケースごとに候補イメージ ID、入力、候補の資源上限（CPU・メモリなど）、隔離境界、採点入力と環境、共通予算の上限と計数単位、試行数を揃えます。比較表にはクライアント名・版を示す専用の **クライアント** 列を設けます。異なるクライアントを含む全構成で、実効ツール権限（使えるツール、実行できる操作、その制約）と評価に影響する実行条件の同等性を元記録から確認します。同一クライアントの版は揃えます。隔離ランチャーを使った構成では、全試行の実応答モデルが一致し、そのモデルを表に明記します。詳細は [ベンチマークの掲載条件](../AGENTS.md#benchmark-invariants)を参照してください。

採点未完、未計測・記録の欠損、事前確認の停止・失敗、再現不能、条件と分母が揃う比較対象がない記録は、[実行記録アーカイブ](run-records.md)にのみ保管します。現在、比較表の掲載条件を満たす組は1組です。2026-12-17（UTC）に開始した、Claude Sonnet 5.5 と Claude Haiku 5.5 の隔離 Claude Code 実行です。

### v1 比較: 隔離 Claude Code 実行

両構成とも隔離 sandbox launcher 内の Claude Code 2.1.293 を使い、ケースごとに3試行を、2構成を交互に逐次実行しました。agent container の上限は 4 CPU、メモリ 8 GiB です。予算は壁時計 3,600 秒、出力 128,000 tokens、ツール呼び出し 200 回（計数単位は model-emitted call）、上流リクエスト 200 回です。ケースごとに、候補イメージ ID、入力、egress・採点イメージ ID、採点テストは両構成で同一です。各試行の実応答モデルは要求モデルと一致しました。モデルは Anthropic のホスト型 API で提供されました。

各ケース列と合計列は、合格試行数／採点済み試行数です。

| モデル構成 | クライアント | 開始日 (UTC) | ALG-001 | ALG-002 | INT-001 | FEAT-001 | 合計 | 元記録 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Claude Sonnet 5.5（実応答モデル `claude-sonnet-5-5`） | Claude Code 2.1.293 | 2026-12-17 | 3/3 | 3/3 | 3/3 | 3/3 | 12/12 | [sonnet-isolated-dec](run-records.md#sonnet-isolated-dec) |
| Claude Haiku 5.5（実応答モデル `claude-haiku-5-5`） | Claude Code 2.1.293 | 2026-12-17 | 3/3 | 3/3 | 3/3 | 3/3 | 12/12 | [haiku-isolated-dec](run-records.md#haiku-isolated-dec) |

### その他の実行記録

次の実行は、上記の比較表の掲載条件を満たさないため、実行記録アーカイブにのみ保管しています。

- [オフィス DeepSeek-V4.1-Flash-1214・OpenCode 2.5.1・v1 ケース](run-records.md#office-deepseek-opencode-dec): 2026-12-18（UTC）開始、12試行中12試行が合格。候補イメージ ID が Claude Code 実行と異なり、保存された実行コピーに OpenCode 用 agent Dockerfile が含まれず、条件の揃う2つ目の OpenCode 構成も記録されていません。
- [v2 Python ドラフトの preview](run-records.md#v2-python-preview-dec): ドラフト6ケース、2026-12-18（UTC）開始。v1 とはケース集合が異なり、ローカルの private verifier で採点しているため、v1 の比較表とは比較できません。
- [2026年12月の DGX Spark 実行](run-records.md#ornith-dec): Docker 内の Claude Code、ケースごとに1試行。

新しいベンチマークケースを追加したら、同じ条件で他の現役モデルでも実行する。古いモデルは順次アーカイブし、結果を残す。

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
標準runnerでは実モデルのエージェントをsandboxのcontainerで起動する。

## データと出典

このrepoはpublic。第三者source・rosbag・地図・大きな生成物・raw結果・参照解はcommitしない。
取得元、revision、ライセンス、artifactのSHA256を記録し、候補側には問題に必要なsnapshotだけを渡す。
registryへ公開しないimageは、`runtime.image`の`@sha256:`にローカルのimage IDを記録する。保管したtarを`docker load`して使い、tarのSHA256は検証記録に残す。
実車・実ネットワークの設定変更や走行試験を評価に含めない。コードと文書は[Apache-2.0](../LICENSE)。bundleに含める上流のsourceは各repositoryのライセンス（catalogの`source.license`）に従う。第三者データを追加する場合は出典と利用条件を確認する。

- [Autoware公式インストール手順](https://docs.autoware.org/main/installation/autoware/source-installation/): 対象revisionに合うROS環境を選び、ケースごとに固定する。
- [ROS 2公式QoS仕様](https://github.com/ros2/ros2_documentation/blob/humble/source/Concepts/Intermediate/About-Quality-of-Service-Settings.rst): 提供/要求の互換性と遅延参加の契約を参照する。
