# ベンチマークの回帰比較

[スナップショット v1 の JSON Schema](../schemas/baseline-snapshot-v1.schema.json) は、ケースごとに採点済み試行の合否と `duration_seconds`（秒）を保持する。比較対象のケース、入力・採点の版、実行条件を確認し、意図した変更点以外がそろう実行に同じ `comparison_id` を割り当てる。各試行は独立に実行し、同じ試行の重複を避ける。試行数が異なる場合も比較できる。2 つのスナップショットの比較で CLI が照合するのは比較 ID とケース集合なので、版の間の実行条件の確認には元の記録を使う。

[runner の出力](runner.md)から、構成ごとに用意した `runs` ディレクトリをスナップショットへ変換する。元の記録とスナップショットはローカルで保管し、再実行では新しいファイルを使う。

```sh
set -C
python3 scripts/compare_baselines.py --snapshot runs/before --comparison-id suite-v1 > before-v1.json
python3 scripts/compare_baselines.py --snapshot runs/after --comparison-id suite-v1 > after-v1.json
python3 scripts/compare_baselines.py before-v1.json after-v1.json --alpha 0.05
```

変換には採点済みの `pass`、`task_fail`、`invalid_submission` を使い、後者二つを不合格として数える。未完了、`infra_error`、所要時間の欠損がある場合は変換が失敗する。手元に採点済みの試行データがある場合は、スキーマに沿って JSON を作成して比較できる。

変換では、同じケース内で次の実行条件が一つにそろわない場合も終了コード `2` とし、ケースと項目名を出力する: `agent`（名前）、`model`（要求モデル）、`response_model`（実応答モデル）、`client`、`client_version`、`image`、`bundle_sha256`、`grader_tests_sha256`、`package`、`limits`、`scoring_version`。

- 一部の記録にだけ項目がない場合は不一致とする。全記録にない項目は一致とみなすため、その条件は確認できていない。
- `response_model` と `scoring_version` は、記録がある値の間で照合する。打ち切られた試行などには残らないことがある。
- `response_model` は `agent.sandbox.response_model` と `usage.egress_responses` の生成応答の両方から読む。1 試行内で実応答モデルが割れた場合も不一致とする。
- `scoring_version` は `verify.json` から読む。`run.json` に採点の要約がある試行は `verify.json` が必要で、欠損やハッシュ不一致は変換に失敗する。版の記録がない `verify.json` は版 `1` とする。
- ケースの間の違いと、上記以外の条件（agent の image ID、reasoning effort、CPU・メモリ、catalog など）は照合しない。

- **合格率**は Fisher の正確確率検定で低下を検定する。合格数、分母、変化量（パーセントポイント）を出力する。
- **所要時間**は全採点済み試行を使い、Mann–Whitney の順位和を片側の置換検定で比較する。中央値（秒）と、無作為に選んだ新試行が旧試行より遅い割合（同値は 0.5 として加算）を出力する。全試行が同値なら p 値は 1。割付が 9,999 通り以下なら全列挙し、それを超える場合は固定シードで 9,999 回抽出する。後者の最小 p 値は 0.0001。
- 全ケースの両指標をまとめて Holm 補正する。悪化方向で補正済み p 値が `--alpha` 以下のときに回帰と判定する。

## 必要な試行数

試行数が少ないと、全勝から全敗のような悪化でも有意にならない。各検定が到達できる最小 p 値に検定数（ケース数 × 2）を掛けた値が `--alpha` を超える場合、その指標は `detectable: false` になる。最小 p 値は、旧 `n`・新 `m` 試行の場合、合格率が `1/C(n+m, m)`、所要時間が完全に分離した標本の p 値（全列挙なら `1/C(n+m, m)`、抽出法なら 0.0001 以上）。結果の最上位の `detectable` は、全指標が `true` の場合だけ `true` になる。

`--alpha 0.05` で、旧・新の試行数が同じ場合に必要な各ケースの試行数は次のとおり。

| ケース数 | 旧・新それぞれの試行数 |
|---:|---:|
| 1 | 4 以上 |
| 2〜6 | 5 以上 |
| 7〜23 | 6 以上 |

標準の 4 ケース構成では、各 5 試行以上が必要（各 3 試行では判定できない）。

抽出法の p 値は約 0.0001 より小さくならないため、ケース数 × 2 × 0.0001 が `--alpha` に近いか超える場合（`--alpha 0.05` で約 250 ケース以上）は、試行を増やしても所要時間が `detectable: true` にならないことがある。

`detectable` はその指標だけが悪化した場合の判定なので、他の指標も同時に有意な場合は Holm 補正が緩くなり、`regression: true` かつ `detectable: false` になることがある。`detectable: true` は最大の悪化を検出できる試行数があることを示すだけで、小さな悪化や、元の合格率が低い場合の低下を検出できることは保証しない。

## 出力と終了コード

比較結果は標準出力へ JSON で出力する。CLI はローカルのファイルだけを読み取る。

| 終了コード | 意味 |
|---:|---|
| `0` | 有意な回帰がなく、全指標が `detectable: true` |
| `1` | 有意な回帰あり（`detectable: false` の指標が残る場合を含む） |
| `2` | 判定不能（回帰は検出されず `detectable: false` の指標がある。JSON と警告を出力する）、または入力・引数エラー（JSON は出力しない） |

次の 1 つ目のコマンドには、標準ライブラリに含まれない pytest が必要です（[CI](ci.md) と同じ 9.1.0）。未導入の場合は、リポジトリのルートで venv に入れてから実行します。2 つ目の所要時間の計測は CI では実行していません。

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install pytest==9.1.0
```

```sh
python3 -m pytest -q tests/pytest/test_compare_baselines.py
python3 tests/pytest/benchmark_compare_baselines.py
```
