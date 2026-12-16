# 土台は catalog の image ID に対応するケース別の採点イメージ。
ARG BASE_IMAGE
FROM ${BASE_IMAGE}
USER root

# Node.js の版と linux/amd64 タールボールの SHA256 は agent-claude と共通。
RUN curl -fsSL https://nodejs.org/dist/v22.17.1/node-v22.17.1-linux-x64.tar.xz -o /tmp/node.tar.xz \
    && echo 'ff04bc7c3ed7699ceb708dbaaf3580d899ff8bf67f17114f979e83aa74fc5a49  /tmp/node.tar.xz' | sha256sum -c - \
    && tar -xJf /tmp/node.tar.xz -C /usr/local --strip-components=1 \
    && rm /tmp/node.tar.xz \
    && npm install -g --no-audit --no-fund @opencode/cli@2.5.1 \
    && npm cache clean --force

ENV OPENCODE_DISABLE_AUTOUPDATE=1 \
    OPENCODE_DISABLE_TELEMETRY=1

USER bench
WORKDIR /work
