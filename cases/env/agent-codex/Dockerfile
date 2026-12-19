# catalog の採点イメージを BASE_IMAGE に指定する。
ARG BASE_IMAGE
FROM ${BASE_IMAGE} AS download
USER root

# 公式の固定版を対象アーキテクチャのチェックサムで検証する。
ARG TARGETARCH
RUN set -eu; arch="${TARGETARCH:-$(uname -m)}"; \
    case "$arch" in \
      amd64|x86_64) target=x86_64; checksum=c354d08714521549f1b7f68de00c1eceab1672ef621f421e803ba056a7a51013 ;; \
      arm64|aarch64) target=aarch64; checksum=9f1bb312a958178ac3e08a1cadb39a9f1a7eaa8db49de69108e53c4500a5e90a ;; \
      *) echo "Unsupported architecture: $arch" >&2; exit 1 ;; \
    esac; \
    curl -fsSL "https://github.com/openai/codex/releases/download/rust-v0.174.0/codex-package-${target}-unknown-linux-musl.tar.gz" -o /tmp/codex.tar.gz \
    && echo "${checksum}  /tmp/codex.tar.gz" | sha256sum -c - \
    && mkdir /opt/codex \
    && tar -xzf /tmp/codex.tar.gz -C /opt/codex

FROM ${BASE_IMAGE}
COPY --from=download /opt/codex /opt/codex
ENV PATH="/opt/codex/bin:${PATH}"
USER bench
WORKDIR /work
