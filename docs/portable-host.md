# 独立した Linux ホストで実行する

Linux amd64 / arm64 ホストに Python 3 と Docker Engine を用意すれば、別の開発PCを経由せず構築・実行できる。`bench/` は標準ライブラリのみを使う。GPUは必須ではない。ホストのアーキテクチャに対応する ROS 2 Humble のベースイメージを取得し、そのdigestを固定する。

## 非公開キャッシュの境界

bundle と hidden_tests は公開リポジトリの外で保管する。以下はリポジトリのルートから実行する例で、`../private-cache` と `../runtime-cache` は非公開の保管先を表す。キャッシュをGitや公開のビルドコンテキストへ入れない。

```sh
python3 -m bench.host_env check-cache --catalog cases/catalog.json --cache-dir ../private-cache --json
python3 -m bench.host_env export-cache --catalog cases/catalog.json --cache-dir ../private-cache --dest ../runtime-cache
python3 -m bench.host_env export-cache --catalog cases/catalog.json --cache-dir ../private-cache --tar ../runtime-cache.tar
```

`--case ALG-001` を繰り返せば対象を限定できる。省略時は全readyケース。bundleのSHA-256とhidden_testsの非空・通常ファイル・symlink不在を検証する。check-cacheの終了値は成功0、成果物の検証失敗1、使用法・catalogエラー2。hidden_tests自体の内容の正しさや参照修正の合格を保証する検査ではない。

移送対象は `bundles/<CASE>-v1.tar` と `private/<CASE>/hidden_tests/**` のみ。参照解・patch・run・logは含めない。privateディレクトリは0700、ファイルは0600で出力する。tarも0600で作り、メンバーに同じ権限を設定する。空でない出力先と既存tarは上書きしない。移送には非公開の安全な経路を使い、展開後もcheck-cacheを実行する。採点controllerだけがhidden_testsを読み、candidateへ隠しテスト・参照解・Docker socket・秘密情報を渡さない。[隔離設定](sandbox.md)も守る。

## ネイティブイメージの構築

`BASE_IMAGE` は取得した対象アーキテクチャの `ros:humble-ros-base@sha256:…` に置き換える。INT-001のspecsはcatalogのsource revisionにある `common/autoware_component_interface_specs` を非公開領域に準備する。ディレクトリ内のsymlinkは禁止。第三者ソースを公開repoへ追加しない。

```sh
python3 -m bench.host_env build-images --catalog cases/catalog.json --base-image "$BASE_IMAGE" --tag native --autoware-specs-dir ../source-cache/autoware_component_interface_specs --agent claude --agent codex --agent opencode --write-catalog ../catalog.native.json --dry-run
python3 -m bench.host_env build-images --catalog cases/catalog.json --base-image "$BASE_IMAGE" --tag native --autoware-specs-dir ../source-cache/autoware_component_interface_specs --agent claude --agent codex --agent opencode --write-catalog ../catalog.native.json
```

まずdry-runで予定コマンドを確認する。実行時はINT-001のDockerfileとspecsだけを一時コンテキストに複写し、repoを変更しない。Dockerは通常のネイティブビルドを行うため、Docker daemonも実行対象と同じアーキテクチャを使う。agent DockerfileはTARGETARCH、未指定ならunameによってamd64/arm64を選び、Node.js 22.17.1またはCodex rust-v0.174.0を固定チェックサムで検証する。

採点imageはcatalogのrepositoryに `:native` を付け、agentは `aab/agent-<agent>:<case_lower>-native` に作る。agentのBASE_IMAGEはその採点image。`--write-catalog` は構築完了後の実image IDとplatformで別のcatalogを生成する。dry-runではDocker呼び出しもcatalog書き込みも行わない。ベースdigestの固定だけではapt/npmを含む再ビルドの同一IDは保証できないため、実image IDと保存版を記録する。

## 既存ローカルimageからcatalogを生成する

```sh
python3 -m bench.host_env render-catalog --catalog cases/catalog.json --output ../catalog.native.json --image ALG-001=aab/ros-humble-cpp:native --image ALG-002=aab/alg-002:native --image INT-001=aab/int-001:native --image FEAT-001=aab/feat-001:native --platform linux/arm64
python3 -m bench.catalog ../catalog.native.json
```

amd64では `--platform linux/amd64` を指定する。docker inspectでIDとplatformを解決し、対応するruntime.image/platformだけを更新する。元catalogへの上書きは禁止。未指定ケースは元の値のままなので、実行する全ケースを必ず対応付ける。生成catalogはホスト専用として非公開で保管し、既存runnerのcatalog引数へ渡す。静的metadata検証と、実ビルド・CLI版確認・実通信・採点検証を区別する。

## 比較表の条件

再構築したarm64イメージの記録を、既存amd64 image IDの記録と同じ比較表へ混ぜない。比較する全構成でケースごとのimage ID・platform・入力・試行数・資源上限・隔離境界・実効ツール権限・採点環境・共通予算を一致させる。同じクライアントは版も揃え、専用Client列を設ける。全必須ケースの全試行が採点済みで、モデル・設定・保存版イメージ・マニフェストSHA-256・合否・テスト数・時間・ターン・ツール回数・入出力とcache読取token数から再現できる比較対象が2構成以上必要。隔離ランチャーは全応答の実モデルも一致させる。

条件未達・欠損・未検証の記録は [run-records](run-records.md) だけに保管し、README比較表への例外掲載はしない。詳細はAGENTS.mdのBenchmark invariantsを適用する。
