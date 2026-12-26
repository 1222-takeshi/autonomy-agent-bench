# ベンチマークの回帰比較

[スナップショット v1 の JSON Schema](../schemas/baseline-snapshot-v1.schema.json) は、ケースごとに採点済み試行の合否と `duration_seconds`（秒）を保持する。比較対象のケース、入力・採点の版、実行条件を確認し、意図した変更点以外がそろう実行に同じ `comparison_id` を割り当てる。各試行は独立に実行し、同じ試行の重複を避ける。試行数が異なる場合も比較できる。CLI が照合するのは比較 ID とケース集合なので、実行条件の確認には元の記録を使う。

[runner の出力](runner.md)から、構成ごとに用意した `runs` ディレクトリをスナップショットへ変換する。元の記録とスナップショットはローカルで保管し、再実行では新しいファイルを使う。

```sh
set -C
python3 scripts/compare_baselines.py --snapshot runs/before --comparison-id suite-v1 > before-v1.json
python3 scripts/compare_baselines.py --snapshot runs/after --comparison-id suite-v1 > after-v1.json
python3 scripts/compare_baselines.py before-v1.json after-v1.json --alpha 0.05
```

変換には採点済みの `pass`、`task_fail`、`invalid_submission` を使い、後者二つを不合格として数える。未完了、`infra_error`、所要時間の欠損がある場合は変換が失敗する。手元に採点済みの試行データがある場合は、スキーマに沿って JSON を作成して比較できる。

- **合格率**は Fisher の正確確率検定で低下を検定する。合格数、分母、変化量（パーセントポイント）を出力する。
- **所要時間**は全採点済み試行を使い、Mann–Whitney の順位和を片側の置換検定で比較する。中央値（秒）と、無作為に選んだ新試行が旧試行より遅い割合（同値は 0.5 として加算）を出力する。全試行が同値なら p 値は 1。割付が 9,999 通り以下なら全列挙し、それを超える場合は固定シードで 9,999 回抽出する。後者の最小 p 値は 0.0001。
- 全ケースの両指標をまとめて Holm 補正する。悪化方向で補正済み p 値が `--alpha` 以下のときに回帰と判定する。少数の試行では大きな差でも有意にならないことがある。

比較結果は標準出力へ JSON で出力する。終了コードは `0` が有意な回帰なし、`1` が有意な回帰あり、`2` が入力・引数エラー。CLI はローカルのファイルだけを読み取る。

```sh
python3 -m pytest -q tests/pytest/test_compare_baselines.py
python3 tests/pytest/benchmark_compare_baselines.py
```
