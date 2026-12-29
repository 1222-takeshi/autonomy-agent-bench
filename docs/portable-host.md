# 独立した Linux ホストで実行する

Linux amd64 / arm64 ホストに Python 3.10 以上と Docker Engine（[agent の隔離実行](sandbox.md)には 28 以降）を用意すれば、別の開発PCを経由せず構築・実行できる。`bench/` は標準ライブラリのみを使う。GPUは必須ではない。ホストのアーキテクチャに対応する ROS 2 Humble のベースイメージを取得し、そのdigestを固定する。

## 非公開キャッシュの境界

bundle と hidden_tests は公開リポジトリの外で保管する。以下はリポジトリのルートから実行する例で、`../private-cache` と `../runtime-cache` は非公開の保管先を表す。キャッシュをGitや公開のビルドコンテキストへ入れない。

```sh
python3 -m bench.host_env check-cache --catalog cases/catalog.json --cache-dir ../private-cache --json
python3 -m bench.host_env export-cache --catalog cases/catalog.json --cache-dir ../private-cache --dest ../runtime-cache
python3 -m bench.host_env export-cache --catalog cases/catalog.json --cache-dir ../private-cache --tar ../runtime-cache.tar
```

`--case ALG-001` を繰り返せば対象を限定できる。省略時は全readyケース。bundleのSHA-256とhidden_testsの非空・通常ファイル・symlink不在・全ファイルを読み切れることを検証する。check-cacheの終了値は成功0、成果物の検証失敗1、使用法・catalogエラー2。hidden_tests自体の内容の正しさや参照修正の合格を保証する検査ではない。

移送対象は `bundles/<CASE>-v1.tar` と `private/<CASE>/hidden_tests/**` のみ。参照解・patch・run・logは含めない。privateディレクトリは0700、ファイルは0600で出力する。tarも0600で作り、メンバーに同じ権限を設定する。空でない出力先と既存tarは上書きしない。出力は同じfilesystemの一時ディレクトリ `.export-*` に書き終えてから公開し、途中で失敗した場合は一時出力を削除する（`--dest` の未作成だった親ディレクトリは残る）。processが強制終了された場合は `.export-*` や0 byteのtarが残り得るため、中身を確認して手動で片付ける。移送には非公開の安全な経路を使い、展開後もcheck-cacheを実行する。採点controllerだけがhidden_testsを読み、candidateへ隠しテスト・参照解・Docker socket・秘密情報を渡さない。[隔離設定](sandbox.md)も守る。

## ネイティブイメージの構築

`BASE_IMAGE` は取得した対象アーキテクチャの `ros:humble-ros-base@sha256:…` に置き換える。INT-001のspecsはcatalogのsource revisionにある `common/autoware_component_interface_specs` を非公開領域に準備する。ディレクトリ内のsymlinkは禁止。第三者ソースを公開repoへ追加しない。

```sh
python3 -m bench.host_env build-images --catalog cases/catalog.json --base-image "$BASE_IMAGE" --tag native --autoware-specs-dir ../source-cache/autoware_component_interface_specs --agent claude --agent codex --agent opencode --write-catalog ../catalog.native.json --dry-run
python3 -m bench.host_env build-images --catalog cases/catalog.json --base-image "$BASE_IMAGE" --tag native --autoware-specs-dir ../source-cache/autoware_component_interface_specs --agent claude --agent codex --agent opencode --write-catalog ../catalog.native.json
```

まずdry-runで予定コマンドを確認する。実行時はINT-001のDockerfileとspecsだけを一時コンテキストに複写し、repoを変更しない。Dockerは通常のネイティブビルドを行うため、Docker daemonも実行対象と同じアーキテクチャを使う。agent DockerfileはTARGETARCH、未指定ならunameによってamd64/arm64を選び、Node.js 22.17.1またはCodex rust-v0.174.0を固定チェックサムで検証する。

採点imageはcatalogのrepositoryに `:native` を付け、agentは `aab/agent-<agent>:<case_lower>-native` に作る。agentのBASE_IMAGEはその採点image。`--write-catalog` は構築完了後の実image IDとplatformで別のcatalogを生成する。dry-runではDocker呼び出しもcatalog書き込みも行わない。ベースdigestの固定だけではapt/npmを含む再ビルドの同一IDは保証できないため、実image IDと保存版を記録する。

### 構築時の取得元と検証

| 対象 | 取得元 | 版の固定と検証 |
|---|---|---|
| 採点 image（4件） | コンテナレジストリ（土台。呼び出し側が渡す `ros:humble-ros-base` の digest）、apt のリポジトリ（追加パッケージ） | 土台は `build-images` が digest 指定を要求する。apt パッケージは版を固定せず、版指定は無い |
| INT-001 の specs | `--autoware-specs-dir` に利用者が準備 | 内容と source revision は自動で照合しない。symlink は拒否する |
| Node.js 22.17.1（Claude Code・OpenCode） | nodejs.org | 版を固定し、tarball を SHA-256 で検証 |
| Claude Code 2.1.293 | npm | 版を指定。Dockerfile での checksum 指定はない |
| OpenCode 2.5.1 | npm（`@opencode/cli`） | 版を指定。Dockerfile での checksum 指定はない |
| Codex CLI 0.174.0 | GitHub Releases（`openai/codex`） | 版を固定し、tarball を SHA-256 で検証 |

## 既存ローカルimageからcatalogを生成する

```sh
python3 -m bench.host_env render-catalog --catalog cases/catalog.json --output ../catalog.native.json --image ALG-001=aab/ros-humble-cpp:native --image ALG-002=aab/alg-002:native --image INT-001=aab/int-001:native --image FEAT-001=aab/feat-001:native --platform linux/arm64
python3 -m bench.catalog ../catalog.native.json
```

amd64では `--platform linux/amd64` を指定する。docker inspectでIDとplatformを解決し、対応するruntime.image/platformだけを更新する。元catalogへの上書きは禁止。未指定ケースは元の値のままなので、実行する全ケースを必ず対応付ける。生成catalogはホスト専用として非公開で保管し、既存runnerのcatalog引数へ渡す。静的metadata検証と、実ビルド・CLI版確認・実通信・採点検証を区別する。

## 比較表の条件

arm64とamd64の記録は、platformとimage IDの差を明示してREADME主比較表へ併記できる。同じケースの入力・試行数・資源上限・隔離境界・実効tool権限・採点環境・予算の違いや未確認点を注記し、条件の同等性を推定しない。クライアント名・版の専用列を設け、未記録の版は `-` とする。

主比較表の各並列列は必須4ケース各3試行の /12、3段階合計は /36 を維持する。未計測・所定件数未満は `-` とし、外挿しない。証跡不足やcache未計測は行全体の除外理由とせず、[run-records](run-records.md)に各試行の結果・指標・SHA-256・条件差・欠損を残す。詳細は[AGENTS.mdのBenchmark invariants](../AGENTS.md#benchmark-invariants)を適用する。
