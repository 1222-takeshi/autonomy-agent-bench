# OpenCode の隔離実行

OpenCode 2.5.1 を [既存 sandbox](sandbox.md) の agent として扱うための構成案。CLI 引数は実物のヘルプで確認済み。provider 設定（`providers`、`package`、`settings.baseURL`、`models`、`enabled_providers`）と `permission` は想定スキーマ（未検証）で、`OPENCODE_*` 環境変数名も未照合。provider のパッケージ名の解決や、`--auto` 使用時にツール許可が意図どおり適用されるかは未確認。

ホスト型モデルと llama.cpp のローカル量子化モデルは同じ adapter を使う構成。agent にはダミーの認証情報を渡し、内部ネットワークの egress が指定された HTTP(S) origin に中継する際に認証ヘッダーを差し替える。

## 実行前に揃えるもの

| 入力 | リポジトリで確認できるもの | 実行・再生成に必要なもの |
|---|---|---|
| 上流 source | [catalog](../cases/catalog.json) の `source.repository`、`source.revision`、ライセンス | 指定 revision の source と bundle に入れるファイルの一覧 |
| 障害注入・機能マスク | `source.kind`、ケース名、受入条件、編集範囲。ALG-001 は姿勢補間、ALG-002 は横偏差、INT-001 は DDS 購読、FEAT-001 は停止点保持が対象 | 注入差分またはマスク手順、正式な `TASK.md`、bundle 作成手順。catalog の記述だけでは同一物を再生成できない |
| bundle・採点 | bundle と検証記録の SHA256、control の期待結果、[採点ツール](verify.md) | SHA256 が一致する非公開 bundle、対応する採点テスト、検証記録。参照修正は再検証する管理者が別に保管する |
| image | `runtime.image` の固定 ID と [ケース別 Dockerfile](../cases/env) | 固定 ID の採点 image と、それを土台にした OpenCode image。Dockerfile はビルド済み image の代わりにはならない |

非公開 bundle は調査した通常の保管場所で確認できなかった。管理者の保管物から正式版を取得し、bundle の SHA256、採点テストの識別情報、採点 image の ID を実行前に照合する。タスク入力・採点を再構成して変更する場合は新しい版として検証する。bundle、隠しテスト、参照修正は非公開のまま管理する。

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
    "--model", "local-q4"],
  "info": {"client": "OpenCode 2.5.1", "model": "local-q4",
    "backend": "llama.cpp", "quantization": "Q4_K_M"}
}
```

- **llama.cpp**。別途用意した `llama-server` の `--alias` を `--model` と一致させる。egress の bridge から到達できるアドレスを使う。egress コンテナの loopback はホスト上のサーバーを指さない。既定の API パスは `/v1` で、サーバーは `/v1/chat/completions` のストリーミングとツール呼び出しに対応するモデル・チャットテンプレートを使う。key のない構成では既存 egress が要求する空でないダミー値のファイルを用意する。
- **ホスト型**。`--endpoint` に provider の HTTPS origin、`--model` に上流モデル ID を指定する。既定は Bearer 認証で、`--auth-style` で変更できる。API の基底パスが異なる場合は `--api-path /api/v1` のように指定する。モデルが variant を持つ場合は `--variant` を追加する。単一 origin が OpenAI 互換のツール呼び出し・ストリーミングに対応し、固定の認証ヘッダーで完結することが成立条件。追加の認証先、モデル探索、外部リダイレクトを要する無料枠での成立は未検証。
- **共通**。`--key-file` は mode 600 で、egress の UID 1000 が読めるファイルの絶対パスを指定する。key の値は JSON や agent の環境に入れない。経路には、認証ヘッダーをレスポンスへ含めず、agent に公開できる API だけを提供する専用 origin を使う。egress の制限は接続先 origin 単位である。

実 key を使う場合は HTTPS の upstream のみを指定する。HTTP はダミー値を使うローカル構成に限る。

## 比較手順と検証範囲

同じ catalog、ケース、bundle、採点テスト、package、採点 image、runner オプションを使う。run ID を毎回新しくして agent 定義を切り替える。`prompt.md` の TASK.md と harness rules、`run.json` の入力ハッシュ・予算を照合する。`info` にはクライアント版、モデル、量子化、推論基盤と版、variant、context・出力上限、hardware、seed、cache 条件などを記録し、クライアント固有の差を比較時に明示する。

OpenCode は Claude Code 固有の `--max-turns` を持たない。上限の判定は共通 runner の制限時間と、実行後に得た `output_tokens`・`tool_calls` を使う。出力・入力 tokens は NDJSON の各 `step_finish.part.tokens.output/input` をそれぞれ合算する。別項目の reasoning tokens は出力予算の判定に加算せず、cache や cost も換算しない。Claude Code 経路の出力予算は最後の `result.usage.output_tokens` に基づくため、同じ上限値でも両経路で同じ範囲の生成量を制限するとは限らない。

完了済み step の項目が欠落または不正ならその集計は `null` になり、runner はその項目の超過を判定できない。タイムアウトなどで途中終了した場合は、終了までに受信した完了済み step の合計が残ることがあり、実際の使用量より少なくなる。tool 呼び出しは session 内の call ID または part ID で重複を除き、両方の ID が欠けるイベントは出現ごとに数える。

`is_error` は NDJSON に `error` イベントがあれば `true`、観測されなければ `null`。イベントの致命度やプロセスの終了コードはこの値に反映しない。

追加テストは合成イベントとモックで、設定、起動引数、使用量の変換を確認する。image のビルド、CLI と provider 設定の組み合わせ、認証・ストリーミング・ツール許可設定の実挙動、実モデルの使用量、非公開 bundle での再現と採点は未検証。比較結果の公表は [評価契約](protocol.md) の検証後に行う。
