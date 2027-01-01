# agent の隔離実行

`bench/sandbox.py` は、[runner](runner.md) から agent として起動される launcher。
実モデルのクライアント（Claude Code・Codex CLI・OpenCode）を container の中で動かし、外へはモデルの endpoint にしか出られないようにする。
`bench/egress.py` はその唯一の出口になる中継で、別の container で動く。

```text
host ─ bench.run ─ bench.sandbox
                      │ docker
      ┌───────────────┴──────────────────────────────┐
      │ network aab-net-<run>（内部 bridge、isolated） │
      │   agent container ──http──> egress container ─┼─bridge─> モデルの endpoint
      │   （/work = workspace だけ）  （key を差し込む）   │
      └──────────────────────────────────────────────┘
```

## 使い方

以下は Claude Code の設定。ホスト型モデルと llama.cpp を使う OpenCode の設定は [OpenCode の隔離実行](opencode.md) を参照。

agent 定義の `argv` を launcher にする。`bench.run` は、Python の `-m bench.sandbox` 形式も含めて、run ディレクトリ内に保存した launcher を runner と同じ Python と `-Esu` で起動する。adapter と egress も同じ保存版を使う。launcher の作業ディレクトリはチェックアウトのルートで、候補の workspace は `BENCH_WORKSPACE` で渡す。

```json
{"name": "claude-code-<model>",
 "argv": ["python3", "<repo>/bench/sandbox.py",
          "--agent-image", "aab/agent-claude:{case}", "--egress-image", "<採点 image のタグ>",
          "--endpoint", "http://<endpoint-host>:<port>", "--key-file", "<key file（権限 600）>",
          "--model", "<model id>", "--max-requests", "200"],
 "info": {"model": "<model id>", "client": "claude-code <版>"}}
```

- `--agent-image` の `{case}` は、実行するケースの ID を小文字にしたものに置き換わる（例: `aab/agent-claude:feat-001`）。ケースごとに採点 image が違うため、agent の image もケースごとに作る。
- agent の image は `cases/env/agent-claude/Dockerfile` から、そのケースの採点 image を `BASE_IMAGE` にして作る。
  - 土台は採点 image で、ROS 2 と colcon を含む。
  - Node.js 22.17.1 と Claude Code 2.1.293 の版を固定し、Node の tarball は SHA256 で検証する。Claude Code は npm から版を指定して入れ、Dockerfile での checksum 指定はない。
- ビルドの前に、`BASE_IMAGE` に渡すタグが catalog の image ID を指すことを確かめる。
- 各クライアントと採点 image の取得元・検証は[構築時の取得元と検証](portable-host.md#構築時の取得元と検証)を参照。

### Codex CLI

`--client codex` を指定する。省略時は従来どおり `claude-code` で実行する。

```json
{"name": "codex-sol",
 "argv": ["python3", "<repo>/bench/sandbox.py", "--client", "codex",
          "--agent-image", "aab/agent-codex:{case}", "--egress-image", "<採点 image のタグ>",
          "--endpoint", "https://api.openai.com", "--auth-style", "bearer",
          "--client-auth", "oauth", "--key-file", "<専用の非公開ディレクトリ>/access-token",
          "--model", "gpt-6.2-sol", "--reasoning-effort", "xhigh", "--max-requests", "200"]}
```

各ケースの catalog 固定採点 image を `BASE_IMAGE` に指定して [Codex 用 Dockerfile](../cases/env/agent-codex/Dockerfile) をビルドする。公式 Linux amd64 / arm64 CLI 0.174.0 の tarball は SHA-256 で検証する。実行前にローカルの image ID を解決し、ネットワークなしで `--version` を確認する。再現用に実行 image の tar も非公開で保管する。クライアント間の比較では Codex 用 Dockerfile の `BASE_IMAGE` に同じケースの Claude Code 用 image を指定して両 CLI 入りの image を作り、両構成でその同一 image ID を使う。採点用の CPU・メモリ・入力・image は catalog に合わせる。

Codex は HTTP/SSE の Responses カスタムプロバイダーを使う。候補では無承認でツールを実行できるようにし、ファイル・通信の境界は外側の Docker が適用する。候補は非 root・capability なしで、tmpfs の新規 `CODEX_HOME` とダミーの bearer だけを持つ。web search・プラグイン・サブエージェントを無効にする。Sol は CLI 既定の Code Mode を使う。egress は内部ネットワークのアドレスで待ち受け、固定モデルの `POST https://api.openai.com/v1/responses` を中継する。モデルと `reasoning.effort` を設定値に照合する。推論強度を省略した場合は `medium` を CLI・中継・記録に明示する。ヘッダーを組み直し、`store: false` を指定する。上流の認証先は固定し、リダイレクトを拒否する。HTTP エラーはステータスだけを伝え、SSE の `response.failed` と `error` は固定のエラーコードと文言に置き換える。SSE はフレーム単位で確認し、上限は 8 MiB とする。

`--max-requests` は両クライアント共通の上流試行数上限（リトライを含む）。比較対象は同じ値で実行する。既存の Claude Code 専用 `--max-turns` は CLI の論理ターン上限であり、上流試行数の計測条件には使わない。ケースの壁時計・出力 tokens・ツール回数の共通予算は [runner](runner.md) が照合する。比較する構成は上限と計数単位を揃える。ツール回数の単位は両クライアントでモデルが発行した呼び出し1回とし、`sandbox.json` の `limits.tool_call_unit` に記録する。呼び出し内の Bash や Code Mode の各操作は個別に数えない。

Claude Code の egress は設定済み endpoint の `POST /v1/messages` と `POST /v1/messages/count_tokens` を中継する。両方でモデルを `--model` に照合し、ツール定義を CLI と共通のローカルツールに限定する。サーバー側ツール、リモート MCP、外部ファイルや URL を参照するコンテンツは拒否する。`context_management` は、過去の思考ブロックやツール結果を削除する `clear_thinking_20251015` と `clear_tool_uses_20250919` に限って中継する。コンパクションを含む上流応答は使用量未確定として扱う。Messages の JSON と SSE の両方を計測し、SSE の出力トークン数には累計値を使う。トークン数の問い合わせも上流試行に含める。[Claude Messages のストリーミング仕様](https://platform.claude.com/docs/en/build-with-claude/streaming) [コンパクションの使用量仕様](https://platform.claude.com/docs/en/build-with-claude/compaction-threshold#understanding-usage)

### endpoint と認証の組み合わせ

| 受験するモデル | `--endpoint` | `--auth-style` | `--client-auth` | `--key-file` の中身 |
|---|---|---|---|---|
| Spark のローカルモデル（vLLM のゲート） | `http://<endpoint-host>:<port>` | `both`（既定） | `api-key`（既定） | ゲートの key |
| Anthropic API（API key） | `https://api.anthropic.com` | `x-api-key` | `api-key` | API key |
| Anthropic（サブスクリプション） | `https://api.anthropic.com` | `bearer` | `oauth` | `claude setup-token` で発行したトークン |
| Codex（ChatGPT プラン） | `https://api.openai.com` | `bearer` | `oauth` | ベンチ専用 OAuth 登録の access token |
| Codex（OpenAI API） | `https://api.openai.com` | `bearer` | `api-key` | 承認済みの API key |

- `https` の endpoint では、egress が TLS で接続する。証明書とホスト名は image の CA で検証する。
- agent の container が持つ認証情報は、どの組み合わせでもダミーの値だけ。
  - Claude Code は `api-key` で `ANTHROPIC_API_KEY`、`oauth` で `CLAUDE_CODE_OAUTH_TOKEN` を使う。Codex は両方の認証方式で `AAB_CODEX_TOKEN` を使う。
  - egress が、受け取った `Authorization` と `x-api-key` を捨て、`--auth-style` の形で本物を差し込む。

#### ChatGPT プランのトークン準備

1. 承認済みのベンチ専用 OAuth クライアントで [Sign in with ChatGPT](https://developers.openai.com/siwc/token-sharing-open-source/sign-in) を実行し、対象ワークスペースのプラン利用許可と `chatgpt.tokens.use.direct` スコープを確認する。
2. egress の UID 1000 が読める専用ディレクトリ（`0700`）に、アクセストークン単体を `access-token`（`0600`）として用意する。候補の workspace とリポジトリの外に保管し、起動時は `access-token` だけを置く。ランチャーは中身を読まずに権限とディレクトリの項目を検査し、余分な項目があれば起動を拒否する。標準 CLI の認証キャッシュ `auth.json`、ID token、refresh token は承認済み OAuth クライアント側で管理する。
3. アクセストークンは有効期限の前に OAuth クライアント側で[更新](https://developers.openai.com/siwc/token-sharing-open-source/profiles-and-sessions#refreshing-tokens)し、同じディレクトリ内で `access-token` を原子的に差し替える。egress は読み取り専用でディレクトリをマウントし、リクエストごとにシンボリックリンクを拒否し、開いた対象が権限 `0600` の通常ファイルであることを確認して読む。候補の実行中もこの手順で更新できる。
4. 本計測の前に承認済みアカウントでモデルの利用権限と隔離経路を確認する。ChatGPT プランの対象はアカウント・ワークスペースに依存する。API key を使う場合は `--client-auth api-key` とし、単体の `0600` のファイルを指定する。API 課金とモデル権限は別途確認する。

[OpenAI の Responses 利用手順](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference)では、プラン用 OAuth トークンの送信先に公開 API を指定する。標準 CLI の ChatGPT backend とその `auth.json` はこの経路で使わない。

## 隔離の内容

| 対象 | 設定 |
|---|---|
| 通信 | agent は `--internal` と IPv4・IPv6 の `isolated` gateway mode を指定した bridge のみに属する。ホスト側 bridge にアドレスを割り当てず、出口は `egress:18888` に限定する。egress は全経路で内部 bridge のアドレスにのみ待ち受ける。接続先は `--endpoint` の 1 か所に固定する。Docker Engine 28 以降が必要。内部分離とゲートウェイアドレスの未割り当てを確認できなければ起動を中止する。[Docker gateway modes](https://docs.docker.com/engine/network/port-publishing/#gateway-modes) |
| key | 本物の key は egress の container だけが読み取り専用で持つ。agent はダミーの key を送り、egress が差し替える。ログにも agent にも key は出ない |
| 中継の制限 | origin-form の HTTP/1.x だけを通す。1 接続 1 リクエストで、`TRACE`・`CONNECT` などは拒否する。同時接続は共通のリクエスト予算を適用する経路では 4 まで。従来の Claude Code 経路は 64 まで |
| ファイル | agent に mount するのは workspace（`/work`）と、読み取り専用のプロンプトだけ。host のホーム、非公開の cache、他の run は見えない。Docker CLI が設定からコンテナへ自動注入するプロキシ環境変数は空に固定 |
| 権限 | uid 1000、`--cap-drop ALL`、`no-new-privileges`、pids・メモリ・CPU に上限を設ける。`/tmp` と `/home/bench` は tmpfs |
| ツール | `WebFetch`・`WebSearch` は無効にする（上流の修正は公開されている）。MCP は読まない |
| 片付け | 正常終了・失敗・SIGTERM のいずれでも egress・agent・ネットワークを撤去する。撤去を確認できなければ採点を止める |

## 終了コード

| コード | 意味 |
|---|---|
| 2 | 引数・前提の誤り。理由を stderr に 1 行書く |
| 4 | 候補の起動前に環境の準備が失敗した（起動前の SIGTERM を含む）。`sandbox setup failed: <手順>` を stderr に 1 行書く |
| 3 | 撤去を確認できない、または候補の起動後にランチャーが失敗した |
| その他 | 候補コンテナの終了コード |

手順は `network create`、`network isolation check`、`egress start`、`network connect`、`egress ready`、`agent launch` のいずれか。例外の本文はパスを含みうるため書かない。
候補も同じ値で終了できるため、`bench.run` は `sandbox.json` の `candidate_started` が `true` でない場合に限り、4 を `agent_environment_failed` とする。

`usage.json` は撤去より先に書く。起動後にランチャーが失敗しても、それまでの transcript を集計に残す。

## プロンプト

agent に渡すのは、bundle の `TASK.md` に、catalog から作った共通の規則（harness rules v1）を足したもの。
規則の内容は、編集してよいパス、`/tmp` を作業場所に使うこと、制限時間と tool 回数、通信がないことの 4 つ。
どのモデルにも同じ文面を渡す。実際に渡したものは run ディレクトリの `prompt.md` に残る。

`TASK.md` は hash で固定しているため変えない。規則を足したのは、最初の実モデルの run（Ornith、ALG-001）が修正自体は正しかった（参考採点 41/41）のに、再現用のフォルダを workspace に作って `invalid_submission` になったため。

## 使用量

`usage.json`（スキーマ 4）は、候補コンテナの stdout（Claude Code の stream-json、Codex の exec JSONL または OpenCode の NDJSON）と egress の計測ログから host 側で作る。
container の中のファイルからは書き換えられない。
- Claude Code のキャッシュ読取数は最後の `result.usage.cache_read_input_tokens` と全生成リクエストの egress 合計が一致した場合に記録する。欠損や不一致は `null` とする。ツール回数には Messages の `tool_use`、`server_tool_use`、`mcp_tool_use` を ID ごとに数える。
- Codex は最後の `turn.completed.usage.cached_input_tokens` を同じキーに転記する。Codex が使用量未取得時に出す全ゼロの既定値や、egress が受けた Responses の累計と照合できない値は `null` とする。実測のゼロは `0` として記録する。
- Codex の tool 回数は Responses の function/custom 呼び出しを ID ごとに数える。Code Mode 内部の各シェル操作は別に数えない。非対話の `exec` はユーザーターンを1回実行し、そのターンに複数のモデルリクエストとツール呼び出しを含みうる。
- egress は生成応答ごとにツール回数・入出力トークン数・キャッシュ読取数・実応答モデルを記録する。入出力トークン数とツール回数には候補が egress へ直接送った生成リクエストも含める。入力トークン数は全生成応答の上流計測が揃えば合計し、欠損時は `null` とする。トークン数照会は成否にかかわらず上流試行数に含め、出力とツール呼び出しは 0 として記録する。生成リクエストで送信前に接続が失敗した場合も同様に記録する。停止時に egress が出力する総試行数と照合し、生成の完了が一度も確認できない場合や、送信開始後の中断・ログ欠損で使用量を確定できない場合は、該当する予算指標を `null` とする。途中終了時などに確認できた下限は `tool_calls_observed` または `output_tokens_observed` に記録し、下限で超過が確定した場合は予算超過として扱う。
- 実応答モデルは、Claude Code では Messages 応答の `model` から取得する。Codex では SSE の `response.completed` に含まれる `response.model`、上流の HTTP `OpenAI-Model`、SSE 内のモデルヘッダーのうち取得できた値が一致すれば採用する。全生成応答で実応答モデルを特定でき、同じ値なら `sandbox.json` の `response_model` に記録する。モデルを特定できない応答や生成応答間の不一致があれば `null` とする。要求モデルは `model` に記録する。[OpenAI Responses SSE 仕様](https://developers.openai.com/api/reference/resources/responses/streaming-events#responsecompleted) · [Codex の SSE 実装](https://github.com/openai/codex/blob/rust-v0.174.0/codex-rs/codex-api/src/sse/responses.rs#L195-L213)
- 全クライアントで出力トークン数とツール回数を確認してから採点する。確認できた下限でも超過を判定できず、予算指標が欠けている試行は `infra_error` とする。

OpenCode の設定・Chat Completions の計測・比較条件は [専用手順](opencode.md) を参照。使用量の source は全経路で `transcript+egress`。

## 残る限界

- 出力トークン数には上流 API が報告した値を使う。
- **endpoint は信頼が前提。** Claude Code の中継は上流応答をそのまま返し、Codex の中継は固定の OpenAI Responses からの成功 SSE を返す。いずれも認証ヘッダーを応答に含めない上流を前提とする。
- **採点の限界は残る。** agent はビルドとテストを `/work` で自由に実行できる。採点は bundle を展開し直した workspace で別に行うため、`/work` の生成物は採点に入らない。採点器そのものの限界は [verify.md](verify.md#限界) を参照。


## OpenCode 2.5.1

`--client opencode --max-requests <回数>` で OpenAI-compatible Chat Completions を利用する。
`--model` は上流のモデル ID（llama.cpp では公開した alias）、`--endpoint` は固定 HTTP(S) origin、
`--api-path` は `/v1`（既定）または `/api/v1` 等を指定する。`--variant` はモデル選択子の末尾に付く。
OpenCode 2.5.1 を含む候補イメージを指定し、保存ランチャーが実行前に版と image ID を確認する。
`--max-turns` と OAuth 認証はこの経路では使用できない。認証の既定は bearer。

設定は固定タグの公式定義を確認した。
[Config.Info](https://github.com/anomalyco/opencode/blob/v2.5.1/packages/schema/src/config.ts)、
[Permission.Rule](https://github.com/anomalyco/opencode/blob/v2.5.1/packages/schema/src/permission.ts)、
[Config.Provider](https://github.com/anomalyco/opencode/blob/v2.5.1/packages/schema/src/config/provider.ts)、
[Config.Policy](https://github.com/anomalyco/opencode/blob/v2.5.1/packages/schema/src/config/policy.ts)
に合わせ、`update: "disable"` と `permissions` の順序付き rule 配列を生成する。
最後に一致する権限が適用されるため、全拒否の後に shell/read/edit/glob/grep/todowrite と
一時ディレクトリへのアクセスを許可する。Web取得・検索、MCP、subagent、未知のツールは拒否する。
`policies` は v2.5.1 実機で deny-overrides により `bench/*` を遮断するため使用せず、権限と内部ネットワーク隔離・egress 検査で制御し、`plugins: ["-opencode.tools"]` で組み込み `opencode.tools` プラグイン（`opencode_worktree_remove` など）を無効化する。`autoupdate`、`permission`、
`enabled_providers` は使用しない。

main と同じ共有リクエスト上限・内部ネットワーク・保存ソース・撤去確認を使用する。
egress の Chat Completions 経路はモデル、入力種別、ツールとパスを検査し、ストリームには
`stream_options.include_usage` を付ける。トークン数と model-emitted tool call 数は上流応答から集計し、
usage は現在の **schema v4 / source=transcript+egress** として保存する（旧 v1/v2 に下げない）。
ストリームの終了・usage・全試行の対応を確認できない場合は、transcript の自己申告で補完せず、
採点を停止する。エンドポイントが使用量を返さない構成も採点対象にできない。

独立したLinux amd64 / arm64ホストでのキャッシュ移送・ネイティブ構築・専用catalog生成は[ポータブルホスト手順](portable-host.md)を参照。
