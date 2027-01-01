# OpenCode の隔離実行

OpenCode 2.5.1 を [既存 sandbox](sandbox.md) の agent として実行する。設定と起動引数は main の [adapter](../bench/opencode.py) に合わせる。実ビルド・実モデル通信による検証とは区別する。

ホスト型モデルと llama.cpp のローカル量子化モデルは同じ adapter を使う構成。agent にはダミーの認証情報を渡し、内部ネットワークの egress が指定された HTTP(S) origin に中継する際に認証ヘッダーを差し替える。

## 実行前に揃えるもの

| 入力 | リポジトリで確認できるもの | 実行・再生成に必要なもの |
|---|---|---|
| 上流 source | [catalog](../cases/catalog.json) の `source.repository`、`source.revision`、ライセンス | 指定 revision の source と bundle に入れるファイルの一覧 |
| 障害注入・機能マスク | `source.kind`、ケース名、受入条件、編集範囲。ALG-001 は姿勢補間、ALG-002 は横偏差、INT-001 は DDS 購読、FEAT-001 は停止点保持が対象 | 注入差分またはマスク手順、正式な `TASK.md`、bundle 作成手順。catalog の記述だけでは同一物を再生成できない |
| bundle・採点 | bundle と検証記録の SHA256、control の期待結果、[採点ツール](verify.md) | SHA256 が一致する非公開 bundle、対応する採点テスト、検証記録。参照修正は再検証する管理者が別に保管する |
| image | `runtime.image` の固定 ID と [ケース別 Dockerfile](../cases/env) | 固定 ID の採点 image と、それを土台にした OpenCode image。Dockerfile はビルド済み image の代わりにはならない |

bundle の SHA256 と採点テストの有無・読み取り可否は、Docker を使わずに確認できる。

```sh
python3 -m bench.host_env check-cache --catalog cases/catalog.json --cache-dir ../private-cache
```

キャッシュの配置と終了値は [ポータブルホスト手順](portable-host.md) を参照。このコマンドは採点テストの内容の正しさと image の有無を確認しない。不足がある場合は上の表の保管物から復元する。

管理者の保管物から正式版を取得し、bundle の SHA256、採点テストの識別情報、採点 image の ID を実行前に照合する。タスク入力・採点を再構成して変更する場合は新しい版として検証する。bundle、隠しテスト、参照修正は非公開のまま管理する。

`cases/env/agent-opencode/Dockerfile` を使い、照合済みの採点 image を `BASE_IMAGE` に指定する。例の `grader:case` は固定 ID に対応するローカルタグ。egress にも同じ採点 image を使える。

```sh
docker build --build-arg BASE_IMAGE=grader:case -t aab/agent-opencode:alg-001 cases/env/agent-opencode
```

Dockerfile は `@opencode/cli@2.5.1` を版指定する。実ビルドは未検証で、npm の lockfile・integrity は未固定。インストール時の追加取得の有無も未確認。ビルド後は `docker image inspect --format '{{.Id}}' aab/agent-opencode:alg-001` で得た image ID をケースごとに記録し、実行時に照合する。

## Agent 定義

以下は [runner](runner.md) の `--agent` に渡すローカルの JSON の例。プレースホルダーは実行環境の値に置き換える。

```json
{
  "name": "opencode-local",
  "argv": ["python3", "<repo>/bench/sandbox.py", "--client", "opencode",
    "--agent-image", "aab/agent-opencode:{case}", "--egress-image", "grader:case",
    "--endpoint", "http://model.example.test:8080", "--key-file", "<key-file>",
    "--model", "local-q4", "--max-requests", "200"],
  "info": {"client": "OpenCode 2.5.1", "model": "local-q4",
    "backend": "llama.cpp", "quantization": "Q4_K_M"}
}
```

- **llama.cpp**。別途用意した `llama-server` の `--alias` を `--model` と一致させる。egress の bridge から到達できるアドレスを使う。egress コンテナの loopback はホスト上のサーバーを指さない。既定の API パスは `/v1` で、サーバーは `/v1/chat/completions` のストリーミングとツール呼び出しに対応するモデル・チャットテンプレートを使う。key のない構成では既存 egress が要求する空でないダミー値のファイルを用意する。
- **ホスト型**。`--endpoint` に provider の HTTPS origin、`--model` に上流モデル ID を指定する。既定は Bearer 認証で、`--auth-style` で変更できる。API の基底パスは `/v1` が既定で、`--api-path /api/v1` のように `/v1` で終わるパスだけを指定できる。モデルが variant を持つ場合は `--variant` を追加する。単一 origin が OpenAI 互換のツール呼び出し・ストリーミングに対応し、固定の認証ヘッダーで完結することが成立条件。追加の認証先、モデル探索、外部リダイレクトを要する無料枠での成立は未検証。
- **共通**。`--key-file` は mode 600 で、egress の UID 1000 が読めるファイルの絶対パスを指定する。ファイルは候補 workspace の外に置く。シンボリックリンクの解決先が workspace 内になる指定も拒否される。key の値は JSON や agent の環境に入れない。経路には、認証ヘッダーをレスポンスへ含めず、agent に公開できる API だけを提供する専用 origin を使う。egress の制限は接続先 origin 単位である。

実 key を使う場合は HTTPS の upstream のみを指定する。HTTP はダミー値を使うローカル構成に限る。

## 固定版の設定と起動

adapter が `OPENCODE_CONFIG_CONTENT` に生成する設定は、`providers.bench` の `package: @opencode/ai/providers/openai-compatible`、`settings.baseURL`、ダミーの `settings.apiKey`、`models` を使う。`update: disable`、`share: disabled`、空の `mcp.servers`、`automations: false`、`warming: false` を設定する。`permissions` は `action`・`resource`・`effect` のルール配列で、既定拒否から shell・read・edit・glob・grep・todowrite と `/tmp/*` の外部ディレクトリアクセスを許可する（v2.5.1 実機で `policies` は deny-overrides となり `bench/*` を遮断するため付与しない）。さらに `plugins: ["-opencode.tools"]` で組み込み `opencode.tools` プラグインを無効化する。v2.5.1 の `opencode_worktree_remove` は `edit` 権限で判定されるため `permissions` の名前 deny では止まらず、プラグイン無効化により未登録ツールとして拒否される。

`--variant high` ならモデルに `capabilities.reasoning.supported: true` と `effort: [high]`、`variants: [{id: high, body: {reasoning_effort: high}}]` を設定し、selector を `bench/<model>#high` にする。variant は上流が対応する値を指定する。`--reasoning-effort` は Codex 専用。

起動は `opencode --standalone run --model <selector> --format json --auto --archived -- <prompt>`。標準入力は閉じ、プロンプトは読み取り専用の `/run/task/PROMPT.md` から渡す。`HOME=/home/bench` と、値が `1` の `OPENCODE_DISABLE_PROJECT_CONFIG`、`OPENCODE_DISABLE_DEFAULT_PLUGINS`、`OPENCODE_DISABLE_MODELS_FETCH`、`OPENCODE_DISABLE_CLAUDE_CODE`、`OPENCODE_DISABLE_EXTERNAL_SKILLS`、`OPENCODE_DISABLE_LSP_DOWNLOAD` を adapter が渡す。Dockerfile の `OPENCODE_DISABLE_AUTOUPDATE`・`OPENCODE_DISABLE_TELEMETRY` だけに依存せず、固定版の設定で更新を無効にする。実行前に image ID とネットワークなしの CLI 版を確認し、2.5.1 以外は拒否する。

## 使用量と採点

`--max-requests` は必須で、リトライを含む上流試行数の共通上限。`--max-turns` と OAuth は OpenCode では使えない。`--client-auth api-key` が既定。egress は固定モデルの `POST <api-path>/chat/completions` だけを中継し、リクエストのモデル・ローカルツール・コンテンツを検査する。

`usage.json` はスキーマ4、`source: transcript+egress`。予算判定用の入出力 tokens とツール回数は egress の全生成応答から集計し、候補が直接送信したリクエストも含む。Chat Completions の `prompt_tokens`・`completion_tokens` と tool call を計測する。ストリームの完了・usage・ログの整合を確認できない場合は確定値を `null` とし、確認できた下限を `output_tokens_observed`・`tool_calls_observed` に残す。`prompt_tokens_details.cached_tokens` が全生成応答で揃えば、transcript に cache 値を出さない OpenCode でも `cache_read_input_tokens` に合計を記録する。欠損を 0 に置き換えない。入力 tokens はキャッシュ読取分を含む。

NDJSON の `step_finish.part.tokens.input/output` は transcript の解析対象だが、最終的な予算指標は egress 実測で置き換える。`num_turns` は完了 step 数。transcript の tool は session と call ID または part ID で重複排除し、両 ID がなければ出現ごとに数える。`is_error` は error イベントがあれば `true`、なければ `null` で、プロセス終了コードの判定ではない。追加の reasoning tokens を独自に出力へ加算しない。

[runner](runner.md#判定) はスキーマと source を検査する。撤去確認・起動・入力整合性・編集範囲を確認したうえで、壁時計と出力 tokens・ツール回数の超過を判定する。下限だけでも超過すれば `task_fail`。超過を確定できず出力 tokens またはツール回数が欠ければ `infra_error`（`budget_metrics_missing`）となり採点しない。採点可能な場合だけ、元 bundle に許可差分を適用した別の grading tree を採点する。自己申告の成功は採点結果にしない。

## 比較手順と検証範囲

統制した比較では同じ catalog・ケース別試行数・bundle・採点テスト・package・採点 image を使う。候補 image ID、CPU・メモリ、隔離境界、実効ツール権限と実行条件を全構成で揃え、壁時計・出力 tokens・ツール回数・上流試行数の上限と計数単位を一致させる。ツール回数はモデルが発行した呼び出し1回で、shell 内の各操作を別々に数えない。同じ OpenCode 版を使い、ホスト型とローカル型を切り替えても同一候補 image ID を使う。

run ID は毎回新しくする。`prompt.md` と入力 hash・予算、`sandbox.json` の実測 CLI 版・image ID・limits、`sandbox/` の保存版 launcher・adapter・egress を照合する。`sandbox/` には実行時の checkout にある OpenCode 用 Dockerfile も保存し、SHA-256 を `files_sha256` に記録する。これは image がその内容からビルドされた証明ではないため、ビルド後に Dockerfile を変更した場合はビルド時の版を別途非公開で保管する。保存を追加する前の記録と、その保存版から再実行した記録には含まれない。この証跡が欠ける場合は再現性の制約として README と実行記録に注記し、測定済み結果は掲載できる。`info` に量子化、推論基盤と版、variant、context・出力上限、hardware、seed、cache 条件を記録する。全試行の `agent.sandbox.response_model` が同じ実応答モデルであることを確認し、要求モデルも残す。Chat 応答のモデルは全生成応答で特定・一致できなければ `null` となる。

README 比較表の掲載条件は [AGENTS.md](../AGENTS.md#benchmark-invariants) に従う。承認済みモデルを8列でまとめ、必須4ケース各3試行の並列段階を各 /12、3段階合計を /36 とする。合格数／予定試行数を表示し、未採点件数は別途注記する。未計測・不足するバッチのセルは `-` とし、外挿しない。クライアント名・版、実応答モデル、UTC開始日、入力・image・資源・隔離・tool権限・採点・予算・cache条件の差と証跡不足を注記する。詳細と各試行のマニフェストSHA-256は [run-records.md](run-records.md) に残す。Dockerfile未同梱やcache未計測だけで行全体を除外しない。

合成イベントとモックのテストは設定・引数・計測変換を検証する。image の実ビルド、認証・ストリーミング・ツール許可の実挙動、実モデル使用量、非公開 bundle での再現と採点は別途検証が必要。READMEへの掲載は、これらすべてを再検証した保証ではなく、未確認の範囲は注記する。

Node.jsの取得はLinux amd64 / arm64に対応する。独立ホストでの構築とキャッシュ検証は[ポータブルホスト手順](portable-host.md)を参照。
