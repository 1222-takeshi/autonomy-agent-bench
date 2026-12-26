# 隔離されたコンテナで動作する採点対象エージェント（Claude Code CLI）用のイメージ。
# BASE_IMAGEはローカルの採点イメージのタグ。ビルド前にタグが catalog の image ID を指すことを確かめる。
# エージェントは --internal ネットワークで動き、外へは egress ゲートウェイ経由でしか出られない。
ARG BASE_IMAGE
FROM ${BASE_IMAGE}
USER root

# Node.js の固定版を対象アーキテクチャのチェックサムで検証する。
ARG TARGETARCH
ARG NODE_VERSION=22.17.1
RUN set -eu; arch="${TARGETARCH:-$(uname -m)}"; \
    case "$arch" in \
      amd64|x86_64) target=x64; checksum=ff04bc7c3ed7699ceb708dbaaf3580d899ff8bf67f17114f979e83aa74fc5a49 ;; \
      arm64|aarch64) target=arm64; checksum=a5bb879af2fe70e7b5dc5e0bbadecba88e87f45bd8e62c0c57b5c815a4cbbaa6 ;; \
      *) echo "Unsupported architecture: $arch" >&2; exit 1 ;; \
    esac; \
    curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-${target}.tar.xz" -o /tmp/node.tar.xz \
    && echo "${checksum}  /tmp/node.tar.xz" | sha256sum -c - \
    && tar -xJf /tmp/node.tar.xz -C /usr/local --strip-components=1 --exclude=CHANGELOG.md --exclude=README.md --exclude=LICENSE \
    && rm /tmp/node.tar.xz

# 採点対象の Claude Code CLI をグローバルにインストールする。
ARG CLAUDE_CODE_VERSION=2.1.293
RUN npm install -g --no-audit --no-fund @anthropic-ai/claude-code@${CLAUDE_CODE_VERSION} \
    && npm cache clean --force

# 外部通信を無効化し、エージェントの動作を隔離する。
ENV DISABLE_AUTOUPDATER=1 \
    DISABLE_TELEMETRY=1 \
    DISABLE_ERROR_REPORTING=1 \
    CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1

# 非rootで実行し、作業ディレクトリにする。
USER bench
WORKDIR /work
