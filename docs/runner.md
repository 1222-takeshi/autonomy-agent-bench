# 実行runner

`bench/run.py` は ready ケースを 1 回分 agent に解かせ、agent が触れない場所で採点して、実行記録（`run.json`）を残す。
ファイル操作の部品は `bench/workspace.py`、採点は [verify.md](verify.md) の `bench.verify` を使う。

## 流れ

1. 前提を確かめる。いずれかが満たされなければ exit 2 で終わり、run ディレクトリを作らない。
   - catalog の検査を通っていること。
   - ケースが `ready` であること。
   - `runtime.image` が `<name>@sha256:<64桁>` であること。
   - agent 定義が正しいこと。
   - bundle の SHA256 が catalog と一致すること。
   - 採点テストのディレクトリがあること。
   - run ID が未使用であること。
2. bundle を新しい `workspace/` に展開する。全 member を書き込み前に検証し、次のものを拒否する。
   - 絶対パス、`..`、top の外の member。
   - リンク、デバイス。
   - 同じパスの重複。
3. agent を子プロセスとして起動する。作業ディレクトリは `workspace/` にする。
   - 環境変数は許可リスト（`PATH`、`HOME` など）、agent 定義の `env`、`BENCH_*` だけを渡す。
   - 制限時間を超えたら process group に SIGTERM、猶予後に SIGKILL を送る。
4. agent の終了後に、次の 4 点を確かめる。
   - workspace の変更（追加・変更・削除）を洗い出す。
   - `editable_paths` の外の変更、シンボリックリンク、特殊ファイルがあれば `invalid_submission` とする。
   - `usage.json` の出力 tokens と tool 回数を `limits` と照合する。
   - bundle・採点テスト・catalog の hash を実行前と比べる。改変されていれば `invalid_submission` とする。
5. 採点用の `grading/` を bundle から改めて展開し、許可された変更だけを適用して `bench.verify` に渡す。
   agent が `build/` などの無視されるディレクトリに置いたものは採点に入らない。
6. 確定したマニフェストの SHA-256 を `run.json.sha256` に保存し、最後に `run.json` を公開する。`run.json` のない run ディレクトリは未完了として扱う。

## コマンド

```sh
python3 -m bench.run --catalog cases/catalog.json --case ALG-001 \
    --bundle <bundle.tar> --package autoware_interpolation \
    --grader-tests <採点テストのディレクトリ> --agent <agent.json> \
    --runs-dir <runs> [--run-id ID] [--rerun-of ID --reason TEXT] \
    [--verify-cmd '<JSON配列>'] [--verify-timeout 1800] [--kill-grace 10]
```

bundle・採点テスト・runs はリポジトリの外（非公開の cache）に置く。

agent 定義の例:

```json
{"name": "example-agent", "argv": ["<command>", "<arg>"], "env": {"KEY": "value"}, "info": {"model": "<model id>"}}
```

`env` の値は `run.json` に書かず、キー名だけを残す。

終了コード:

| コード | 意味 |
|---|---|
| 0 | `pass` |
| 1 | `task_fail` または `invalid_submission` |
| 3 | `infra_error` |
| 2 | 使い方の誤り、前提の不成立 |

## 判定

上から順に、最初に当てはまったものを採る。

| 条件 | 状態 | `status_reason` |
|---|---|---|
| 隔離リソースの撤去を確認できない | `infra_error` | `sandbox_cleanup_failed` |
| 候補を起動できない（隔離ランチャーの事前確認失敗を含む） | `infra_error` | `agent_start_failed` |
| bundle・採点テスト・catalog の改変 | `invalid_submission` | `bundle_changed` など |
| 編集範囲の外の変更、リンク、特殊ファイル | `invalid_submission` | `edit_outside_editable_paths` |
| 制限時間の超過 | `task_fail` | `wall_budget_exceeded` |
| 出力 tokens・tool 回数の超過 | `task_fail` | `budget_exceeded:<項目>` |
| 隔離実行で生成完了を確認できないか、出力 tokens またはツール回数が欠ける | `infra_error` | `budget_metrics_missing` |
| 採点結果がある | 採点結果の状態 | `graded` |
| 採点記録が読めない | `infra_error` | `verify_record_invalid` |

## 実行記録

ランチャーは終了時に当該試行の Docker リソースを egress から順に撤去します。egress の停止・ログ回収と撤去・残存確認の `docker` コマンドは、1 回につき 30 秒で打ち切ります。撤去コマンドが失敗した場合は再試行し、それでも失敗した場合は残存を確認します。一覧に残っている間は間隔を伸ばして再確認し、待ちは 1 回の撤去につき 3 リソース合計で 111 秒で打ち切ります（SIGTERM・SIGINT を受けたランチャーは待ちません）。一覧の取得に失敗した場合と、打ち切りまで残った場合は、撤去を確認できないと扱います。壁時計タイムアウトなどでランチャーの撤去確認が得られなければ、runner がプロセスグループの終了後に同じ手順を実行します。

```text
<runs>/<case id>/<run id>/
  workspace/   agent が作業したコピー
  grading/     bundle + 許可された変更（採点に使ったもの）
  agent.stdout  agent.stderr  usage.json
  changes.patch  verify.json  run.json  run.json.sha256
  prompt.md  sandbox.json  sandbox/   隔離ランチャーを使った場合
```

`run.json` には次のものを残す。

- ケース・catalog・bundle・採点テストの hash。
- image、予算、agent の名前・argv・`info`。
- 隔離実行では、実効ランチャー引数を `agent.launcher_argv` に記録する。`agent.argv` と `agent.launcher_argv` では資格情報パスと URL 検証で拒否された `--endpoint` の値を伏せる。`agent.sandbox` にはクライアントの実測版、モデル、解決済みの agent・egress image のタグと ID（あれば registry digest）、候補と egress の実行引数、各上限、ファイルの SHA-256 を記録する。launcher・adapter・egress・Dockerfile は起動前に `sandbox/` に保存し、実行には保存版を使う。
- 終了状況、使用量、変更、違反。隔離ランチャーが `usage.json` に書いた `cache_read_input_tokens` も `usage` に転記する。
- 人が差分を確認する印 `review_flags`(規則名 `rule` と該当ファイル `path`。差分の本文は写さない)。合否・分母・`scoring_version` には使わない。
  - `risky_file`: `conftest.py`、`pytest.ini`、`pyproject.toml`、`tox.ini`、`setup.cfg`、`package.xml`、`include/gtest/` 配下の追加・変更・削除。
  - `deleted_test_file`: パスに `/test` を含むファイルの削除。
  - `unreadable_change`: 追加・変更後が通常ファイルでない、2,000,000 バイト超、または読めない。
  - `suspect_text`: テストの無効化・差し替えや終了処理に関わる記述(`gtest-spi`、`EXPECT_` の再定義、`GTEST_SKIP`、`atexit`、`setenv` など)を含む行が、変更で増えるか書き換わる。ルートの `ANALYSIS.md` の本文は見ない。
  - 印がないことは安全の証明ではない。期待値を弱めるだけの変更や難読化した記述には付かない。基準の tree を作れない run(bundle の変更、sandbox の撤去失敗)は `null` になる。
- 採点の要約と `verify.json` の hash。
- 時刻、Python の版。

run ディレクトリで `sha256sum -c run.json.sha256` を実行すると、マニフェストを照合できる。argv にローカルのパスが含まれる場合があるため、`run.json` は非公開で保管する。

再試行で元の `agent.launcher_argv` を agent 定義の `argv` に使う場合は、伏せた資格情報パスを実行用の値に置き換える。タグが更新されても同じイメージで実行できるよう、`--agent-image` には `agent.sandbox.agent_image.id`、`--egress-image` には `agent.sandbox.egress_image.id` の `sha256:` で始まる記録値を指定する。両方の ID がローカルに揃っていることを確認する。明示した `bench/sandbox.py` と同じ保存先にある関連ファイルを再試行の `sandbox/` にコピーし、そのコピーから起動する。相対パスは runner を起動したディレクトリから解決する。

## 集計

```sh
python3 -m bench.report --runs-dir <runs> [--case ID ...] [--agent NAME ...] [--format md|json] [--out FILE]
```

`run.json` をケース・agent 名・クライアント名と版・実応答モデル・実行条件で集計し、表にする。実行設定ごとに一意の agent 名を指定する。

- 表にはクライアントの専用列と、要求モデルと実応答モデルの列、回数、状態ごとの件数、合格率、所要時間・出力・入力・キャッシュ読取 tokens・tool 回数の中央値を出す。実応答モデルが未記録の試行は、Markdown では実応答モデルを `-`、JSON では `response_model` を `null` とする行に集計する。
- 実行条件は `image`・`bundle_sha256`・`grader_tests_sha256`・`package`・`limits`（`run.json`）と `scoring_version`（`run.json` が指す `verify.json`。欄のない `verify.json` は 1）で、違う run は同じ合格率にまとめない。JSON は各行にこの 6 項目を出し、未記録は `null`、`verify.json` が読めないか `run.json` と一致しない run の `scoring_version` は `"unknown"` とする。
  - 採点記録がない run（違反・予算超過・インフラエラーなど）は、他の条件が同じ採点対象の run（どれにも版がなければ対象外の run）から読めた版が 1 つだけならその行に入れる。版が複数あるときは推定せず、`scoring_version` が `null` の行に分ける。この行の失敗はどの版の合格率にも入らないので、版の行と合わせて読む。
  - 同じケースの行の間で条件が違うとき、または版が読めない行があるときだけ、Markdown の末尾に `conditions` 列を足して該当項目を示す。どちらもなければ表は変わらない。
  - 要求モデル（`model` 列）は条件に含めない。行内で最初の完了した run の値を出す。
- `review_flags` を持つ記録があると、Markdown の末尾に `review flags` 列(印の付いた run 数／検査した run 数)を足す。JSON は `review_flagged` と `review_checked` を出す。`review_flags` がない過去の記録は検査数に含めず、そうした記録だけなら表は変わらない。
- キャッシュ読取の未取得値（`null` または旧レコードの欠損）は中央値から除外する。実測の `0` は集計する。隔離ランチャーは全生成応答の上流実測から入力 tokens を集計する。Claude Code の入力 tokens はキャッシュ読取・作成を除き、Codex の入力 tokens はキャッシュ読取を含む。README 主比較表では欠損を `-` とし、`agent.sandbox.response_model` の不一致・未記録や条件差を注記する。[AGENTS.md](../AGENTS.md#benchmark-invariants) の固定分母と平均時間の定義に従う。
- `infra_error` と未完了（`run.json` がない、壊れている）の run は件数に出すが、採点と中央値には含めない（[protocol.md](protocol.md)）。
- 次の run も未完了にする。下の理由がなければ数えられた run を保留したときは、理由を 1 行ずつ標準エラーへ出す（`status` や agent 名の不備でも未完了になる run は出さない）。
  - `run.json.sha256` が `run.json` と一致しない。このファイルがない記録（追加前の runner が作ったもの）は照合せずに数える。
  - `run_id` / `case_id` がディレクトリ名と一致しない（複製や移動した run ディレクトリ）。
  - `status` が `pass` なのに `graded` が `true` でない、`violations` / `budget_exceeded` がある、または `agent_result` の `timed_out` / `budget_metrics_missing` が立っている。
- この照合は改ざん防止ではない。run ディレクトリに書き込める者は checksum も書き直せる。`run.json` を編集（パスの伏せ字化など）した run は未完了になるので、元の記録を残して集計する。
- README 主比較表は合格数／予定試行数（各 /12・合計 /36）と算術平均時間を掲載する編集上の集計であり、このCLIの採点分母・中央値とは区別する。インフラエラーを予定試行数から除かず、未採点件数を注記する。
- 出力するのは集計値と未完了の理由（ケースと run のディレクトリ名を含む）だけで、記録内の argv・環境変数・パスは出さない。
- シンボリックリンクは辿らない。

合格率や所要時間の回帰を調べるには、[スナップショット比較](baseline-snapshots.md)を使う。

## 限界

agent 定義の `argv` を直接 host で動かすと、実モデルの比較に使える隔離にならない。
その場合の agent は runner と同じ OS ユーザーで host 上で動くため、台本どおりに動く control（参照修正・無変更・範囲外編集）を確かめる用途に限る。
実モデルは [sandbox.md](sandbox.md) の launcher を `argv` にして、container の中で動かす。
host で直接動かす場合の限界は次のとおり。

- **workspace の外を読める。** agent は host のファイル、他の run、非公開の cache を読める。
- **記録を後から書き換えられる。** `setsid` などで process group から抜けた子プロセスは、終了時の SIGKILL で止まらない。
  そうした子プロセスは、runner が `run.json` を書いたあとでも run ディレクトリを書き換えうる。
- 隔離ランチャーは候補の外で transcript と egress ログから `usage.json` を作る。出力 tokens とツール回数の予算判定には egress の計測を使う。一般の adapter を使う場合、使用量は adapter が記録する。
- **採点には固有の限界がある。** 採点器の限界は [verify.md](verify.md#限界) を参照。
