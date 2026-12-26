# ベンチマークダッシュボード

[サンプルHTML](dashboard-sample.html)は、4ケース・2構成の説明用データで生成しています。HTMLを保存してブラウザーで直接開けます。生成と閲覧はローカルで完結し、HTMLにはCSSとチャートが埋め込まれています。

## 手元の結果から生成

実行条件と入力が揃った試行を選び、実行設定ごとに一意の agent 名を付けます。集計対象に再試行を含めると、その試行も分母に入ります。JSONとHTMLは入力データと同じ公開範囲で管理してください。

```sh
mkdir -p .cache/dashboard
python3 -m bench.report --runs-dir ../local-runs --format json --out .cache/dashboard/report.json
python3 scripts/build_dashboard.py --input .cache/dashboard/report.json \
  --catalog cases/catalog.json --out .cache/dashboard/report.html
```

入力は `bench.report --format json` の行配列です。各行に `case_id`、`agent`、`runs`、`scored`、`pass` が必要です。モデル、クライアントとその版、中央値は任意です。`category` を指定した行はその値で、その他の行はカタログの `track` またはケースIDでまとめます。同じケースの行はカテゴリを揃えてください。レーダーチャートの表示には3カテゴリ以上が必要です。

- **Pass@1** は採点済み試行に占める合格の割合です。失敗と無効な提出は採点済み試行に含め、インフラエラーと未完了は表の unscored 欄で件数を示します。
- **所要時間**は計測値のあるケースの中央値をさらに中央値にした値です。元の集計の時間は0.1分単位です。
- **トークン効率**は合格1件あたりの推定入力・出力トークン数です。入力と出力の中央値が揃うケースについて、その和に採点数を掛けて合算し、同じケース群の合格数で割ります。入力へのキャッシュの含め方はクライアントごとに異なります。
- 報告書には、所要時間またはトークン効率の計算に使えたケース数を表示します。値を計算できない場合はダッシュで表示します。

## サンプルの再生成

```sh
mkdir -p .cache/dashboard
python3 scripts/build_dashboard.py --input docs/dashboard-sample.json \
  --catalog cases/catalog.json --out .cache/dashboard/dashboard-sample.html \
  --note 'Illustrative data for two example configurations.'
cmp docs/dashboard-sample.html .cache/dashboard/dashboard-sample.html
wc -c docs/dashboard-sample.html
```

生成したサンプルは10,431バイトです。

| 構成 | Pass@1 | 未採点 | ケース中央値 | 推定トークン / 合格 |
| --- | ---: | ---: | ---: | ---: |
| Atlas Mini | 8/11 (72.7%) | 1 | 78.0秒 | 35,100.0 |
| Cedar Pro | 10/12 (83.3%) | 0 | 102.0秒 | 36,480.0 |

## ローカル検証

```sh
python3 -m pytest -q tests/test_build_dashboard.py
python3 -m pytest -q tests
python3 -m pytest -q tests --ignore=tests/test_opencode_container.py
python3 -m unittest discover -s tests -v
python3 -m bench.catalog cases/catalog.json
```

ダッシュボードのpytestは11件成功しました。全体pytestは984件成功・1件失敗（195.25秒）、unittestは985件中1件エラー（196.082秒）でした。いずれも既存の `test_worktree_remove_is_denied_under_auto` が150秒でタイムアウトしました。この1ファイルを除いた再実行では984件すべてが成功しました（44.40秒）。カタログの静的検証は4件すべて成功しました。

基準コミット `08b67cb` の隔離したworktreeでも、同じコンテナ試験は150秒でタイムアウトしました（1件中1件エラー、150.129秒）。基準コミット側での再現コマンドは次のとおりです。

```sh
python3 -m unittest discover -s tests -p test_opencode_container.py -v
```

`test_outputs_from_two_locally_graded_controls` はローカルの `bench.run` で2試行を実行し、別プロセスの採点器が3入力ずつ評価します。修正ありは3/3、未修正は1/3でした。`bench.report` を経由したHTMLの採点済み試行数は各1件で、合格はそれぞれ1件と0件でした。両試行のトークン使用量は未計測です。

Chrome 158.0.8127.107 をオフラインで開き、幅1440pxと390pxの両方でモデル2行、レーダー1件、棒6件を確認しました。ページからのHTTPリクエストとページエラーはそれぞれ0件でした。

ChromeとPythonのPlaywrightがローカルにある環境で実行します。

```sh
python3 - <<'PY'
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=which("google-chrome"),
        args=["--disable-background-networking", "--host-resolver-rules=MAP * ~NOTFOUND"],
    )
    for width in (1440, 390):
        context = browser.new_context(offline=True, viewport={"width": width, "height": 1000})
        page = context.new_page()
        requests, errors = [], []
        page.on("request", lambda request: requests.append(request.url))
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(Path("docs/dashboard-sample.html").resolve().as_uri())
        counts = [page.locator(selector).count() for selector in ("tbody tr", "svg", "meter")]
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        page.get_by_text("Metric definitions", exact=True).click()
        assert page.locator("details").evaluate("(element) => element.open")
        http = sum(url.startswith(("http:", "https:")) for url in requests)
        print(width, counts, http, len(errors))
        assert counts == [2, 1, 6] and http == 0 and not errors
        context.close()
    browser.close()
PY
```

### HTML生成の計測

Python 3.10.12 で、JSONの解析からUTF-8のHTML生成までを計測しました。ファイル書き込みとPythonの起動時間は計測外です。各行の値は7回の測定の中央値と範囲で、1回あたりの時間に換算しています。

| JSON行数 | 反復数 / 測定 | HTMLのバイト数 | 中央値 (ms) | 最小–最大 (ms) |
| ---: | ---: | ---: | ---: | ---: |
| 8 | 100 | 10,387 | 0.391172 | 0.388871–0.410030 |
| 1,000 | 10 | 377,143 | 19.744884 | 19.287856–19.974659 |

```sh
python3 - <<'PY'
import json
from pathlib import Path
from statistics import median
from timeit import repeat

from scripts.build_dashboard import _catalog_tracks, build_html, load_results

base = json.loads(Path("docs/dashboard-sample.json").read_text(encoding="utf-8"))
tracks = _catalog_tracks(json.loads(Path("cases/catalog.json").read_text(encoding="utf-8")))
for copies, calls in ((1, 100), (125, 10)):
    rows = [dict(row, agent=f"{row['agent']}-{i}") for i in range(copies) for row in base]
    payload = json.dumps(rows)

    def render():
        return build_html(load_results(payload), tracks).encode("utf-8")

    times = [seconds * 1000 / calls for seconds in repeat(render, repeat=7, number=calls)]
    print(f"{len(rows)} rows: {len(render())} bytes; "
          f"{median(times):.6f} ms median ({min(times):.6f}–{max(times):.6f} ms)")
PY
```
