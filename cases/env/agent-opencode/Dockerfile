# 土台は catalog の image ID に対応するケース別の採点イメージ。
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
    && tar -xJf /tmp/node.tar.xz -C /usr/local --strip-components=1 \
    && rm /tmp/node.tar.xz \
    && npm install -g --no-audit --no-fund @opencode/cli@2.5.1 \
    && npm cache clean --force

ENV OPENCODE_DISABLE_AUTOUPDATE=1 \
    OPENCODE_DISABLE_TELEMETRY=1

USER bench
WORKDIR /work
