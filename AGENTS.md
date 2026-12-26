# Development rules

- ユーザー向け報告とPR descriptionは日本語。Commit message / PR titleは英語。
- commitとsquash mergeの著者メールにはGitHub noreplyを使い、公開前は履歴の著者・committerメールも確認する。
- open Issueへ紐付け、origin/main同期後に専用branch/worktreeで変更する。mainへ直接実装しない。
- 最小の一貫した変更とnormal/edge/invalid/regressionを検証する。原則300行程度、500行超は分割を検討。
- read-only reviewer 2〜4名でBLOCKING/IMPORTANTが0件になるまでmergeしない。
- tests/static/validationをPRへ記載し、Quality Gate後にsquash mergeする。task branch/worktreeを片付け、main同期cleanを確認。
- 複数writerは独立Issue/worktreeへ分ける。他者の変更を取り消さない。

## Benchmark invariants

- Do not put installation-location labels such as Office / Home (オフィス / 自宅 / 会社) in public benchmark results or READMEs; identify hardware by node count only (e.g. 2-node Spark / 1-node Spark, 2 台 Spark / 1 台 Spark).
- 公開ベンチマーク結果や README に設置場所のラベルを記載せず、ハードウェアはノード数のみで識別する（例: 2 台 Spark / 1 台 Spark）。

- raw/source/baselineはimmutable。採点・入力の変更はversionを変え、再実行を別記録にする。
- 候補ケースを上流の実在バグと断定しない。未検証はdraft、source.kind=candidateとする。
- ready metadataの静的検査と、実コード・参照修正・実通信の検証を区別する。
- README の主比較表にはオーナー承認済みの現役モデルをまとめて掲載する。モデル、ノード数、クライアント名・版、1／2／4並列（各 /12）、合計（/36）、平均時間の8列を維持し、元記録へリンクする。日付（UTC）と実行条件は注記またはリンク先に残す。過去モデルは実在する記録だけを参考表へ載せる。
- 各並列列は必須4ケース（ALG-001・ALG-002・INT-001・FEAT-001）各3試行の12件、合計は3段階36件とし、分母を変更・換算しない。合格数／予定試行数を表示し、インフラエラーも予定試行数に含める。未採点数・採点済み数は注記し、未採点を採点不合格と断定しない。各4件等の異なる規模のバッチを /12 へ外挿しない。
- 未計測・未記録・進行中・所定件数未満のセルは `-` とし、推定や捏造で埋めない。合計 /36 は全3段階の36試行が記録される場合のみ示す。平均時間は採用バッチの各試行の `duration_seconds` の算術平均とし、失敗・インフラエラーも時間の記録があれば含め、計測件数を明示する。段階全体の経過時間と混同しない。
- クライアント版、コンテナ・platform・image ID、入力、CPU・メモリ、隔離境界、実効ツール権限、採点環境、予算上限と計数単位、cache条件の差や未確認点は注記する。同等性未確認の結果をモデル単独の優劣と断定しない。OpenCode Dockerfileの保存証跡不足やcache読取未計測だけを理由に測定済みの行全体を除外しない。
- 元マニフェストとrawは改変せず、各試行の合否、採点済み状態、テスト・採点専用テスト件数、時間、turn・tool・token、SHA-256を `docs/run-records.md` へ記録し、欠損は欠損として示す。専用launcher・adapter・imageの保存版は追跡可能にすることを目標とし、未確認の証跡を明示する。要求モデルと `agent.sandbox.response_model` の実応答モデルを区別し、不一致・未記録は注記する。再試行はrun IDで選び、元バッチと混ぜず選定条件と除外件数を残す。
- candidateへ参照解/隠しテスト/他モデルの解答を渡さない。自己申告のpassを採点結果にしない。
- 実車・host network・Docker socket・秘密情報をcandidateへ渡さない。
- 第三者データ、大きな生成物、raw結果、実ホスト名・ユーザー名・絶対パスをcommitしない。
- CIはGitHub-hostedで実行する。permissionsはcontents:read、actionはSHA固定、pull_request_target不使用。
- public repoにself-hosted runnerを登録しない。private時に使った専用runnerの登録を公開前に解除し、containerを停止する。
- このrepoはpublic。履歴・Issue・PR・Actionsログも公開対象として扱い、秘密情報・非公開データ・参照解を含めない。

## Checks

`python3 -m unittest discover -s tests -v` と `python3 -m bench.catalog cases/catalog.json`、Python構文・JSON・相対リンク・秘密/host/pathの差分検査、`git diff --check`を実行する。
`--require-ready`はdraftを含むcatalogでは失敗するのが正しい。通すためにdraftをreadyへ書き換えない。
完了時はIssue/PR/merge commit、変更と目的、Tests/静的解析/Validation/Review、PRサイズ、mainの状態を日本語で報告する。
