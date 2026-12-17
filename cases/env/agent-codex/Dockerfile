# catalog の採点イメージを BASE_IMAGE に指定する。
ARG BASE_IMAGE
FROM ${BASE_IMAGE} AS download
USER root

# 公式の固定版 Linux x86-64 パッケージを公開チェックサムで検証する。
RUN curl -fsSL https://github.com/openai/codex/releases/download/rust-v0.174.0/codex-package-x86_64-unknown-linux-musl.tar.gz -o /tmp/codex.tar.gz \
    && echo 'c354d08714521549f1b7f68de00c1eceab1672ef621f421e803ba056a7a51013  /tmp/codex.tar.gz' | sha256sum -c - \
    && mkdir /opt/codex \
    && tar -xzf /tmp/codex.tar.gz -C /opt/codex

FROM ${BASE_IMAGE}
COPY --from=download /opt/codex /opt/codex
ENV PATH="/opt/codex/bin:${PATH}"
USER bench
WORKDIR /work
