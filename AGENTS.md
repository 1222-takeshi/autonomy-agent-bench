# Development rules

- ユーザー向け報告とPR descriptionは日本語。Commit message / PR titleは英語。
- commitとsquash mergeの著者メールにはGitHub noreplyを使い、公開前は履歴の著者・committerメールも確認する。
- open Issueへ紐付け、origin/main同期後に専用branch/worktreeで変更する。mainへ直接実装しない。
- 最小の一貫した変更とnormal/edge/invalid/regressionを検証する。原則300行程度、500行超は分割を検討。
- read-only reviewer 2〜4名でBLOCKING/IMPORTANTが0件になるまでmergeしない。
- tests/static/validationをPRへ記載し、Quality Gate後にsquash mergeする。task branch/worktreeを片付け、main同期cleanを確認。
- 複数writerは独立Issue/worktreeへ分ける。他者の変更を取り消さない。

## Benchmark invariants

- raw/source/baselineはimmutable。採点・入力の変更はversionを変え、再実行を別記録にする。
- 候補ケースを上流の実在バグと断定しない。未検証はdraft、source.kind=candidateとする。
- ready metadataの静的検査と、実コード・参照修正・実通信の検証を区別する。
- README の比較表への掲載は、全必須ケース（ALG-001・ALG-002・INT-001・FEAT-001）の全試行が採点済みで、元のマニフェスト・設定・イメージ記録から再現できる構成に限る。専用ランチャーや中継スクリプトを使った場合は、元記録から実行時の保存版を特定できること。元記録には各試行の合否、全テストと採点専用テストの合格数・総数、所要時間、ターン数、ツール呼び出し数、入出力・キャッシュ読取トークン数、マニフェストの SHA-256 を揃える。
- 同じ表にはクライアント（英語版は `Client`）の専用列を必ず設け、クライアント名・版を記載する。ケースごとの試行数・入力・候補イメージ ID・候補の資源上限（CPU・メモリなど）・隔離境界・採点入力と環境・共通予算の上限と計数単位はすべての構成で一致させる。異なるクライアントを含む全構成で、実効ツール権限（使えるツール、実行できる操作、その制約）と評価に影響する実行条件の同等性を元記録から確認する。同一クライアントの版は揃え、これらの条件を満たす構成を各表に2つ以上載せる。モデル構成、クライアントの実行設定、候補イメージ ID は元記録で固定する。
- 隔離ランチャーを使った構成は、全試行の `agent.sandbox.response_model` に同じ実応答モデルが記録されていること。比較表のモデル構成には実応答モデルを明記し、要求モデルも元記録で確認できること。
- 表にはモデル構成、実行条件、開始日（UTC）、ケース別と合計の合格数／採点済み試行数、元記録へのリンクを載せ、分母を明示する。採点未完、未計測・欠損、事前確認停止・失敗、再現できない構成、条件や分母が揃う比較対象のない記録は `docs/run-records.md` にのみ保管する。注釈付きの例外掲載は認めない。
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
