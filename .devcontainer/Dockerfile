FROM node:24-trixie-slim AS node
FROM node AS opencode
RUN npm install --global @opencode/cli@2.5.1 && cp -L /usr/local/bin/opencode /opt/opencode

FROM mcr.microsoft.com/devcontainers/python:3.12

WORKDIR /workspace

RUN pip install --no-cache-dir uv==0.13.15
RUN install -d -o vscode -g vscode -m 0750 /var/lib/ollama-lab-webui
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && \
    ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx
COPY --from=opencode /opt/opencode /usr/local/bin/opencode
RUN opencode --version && ln -s /var/lib/ollama-lab-webui/opencode /etc/opencode
RUN npm install --global @qwen-code/qwen-code@0.29.10 && qwen --version && npm cache clean --force
ENV QWEN_CODE_SYSTEM_SETTINGS_PATH=/var/lib/ollama-lab-webui/client-profiles/selected/qwen.json
RUN apt-get update && apt-get install -y --no-install-recommends chromium-headless-shell fonts-liberation && \
    rm -rf /var/lib/apt/lists/* && npm install --global @playwright/mcp@0.0.87 && npm cache clean --force
COPY .devcontainer/package-bridge.cjs .devcontainer/webui-browser.cjs .devcontainer/terminal-image.cjs /tmp/webui-browser/
RUN node /tmp/webui-browser/package-bridge.cjs
RUN npm install --global --ignore-scripts @earendil-works/pi-coding-agent@1.10.0 && pi --version && npm cache clean --force
RUN install -d -o vscode -g vscode /home/vscode/.pi/agent && \
    ln -s /var/lib/ollama-lab-webui/client-profiles/selected/pi-models.json /home/vscode/.pi/agent/models.json && \
    ln -s /var/lib/ollama-lab-webui/client-profiles/selected/pi-mcp.json /home/vscode/.pi/agent/mcp.json && \
    printf '%s\n' '{"defaultProvider":"ollama","enabledModels":["ollama/*"]}' > /home/vscode/.pi/agent/settings.json && \
    chown vscode:vscode /home/vscode/.pi/agent/settings.json
COPY --chown=vscode:vscode .qwen/settings.json /home/vscode/.qwen/settings.json

# Goose uses the same Ollama instance as the other workspace clients.
ARG GOOSE_VERSION=1.63.0
RUN set -eu; arch="$(uname -m)"; \
    case "$arch" in \
        x86_64) digest=802eb4904901987f5e1729dcc71af9c40be4f4adc42c26d17b8f2551cb7d80f6 ;; \
        aarch64) digest=57a07d3ab07b18437fa2f85ad3a92157976564b6492f1e22bafcd494fa33bd77 ;; \
        *) echo "Unsupported Goose architecture: $arch" >&2; exit 1 ;; \
    esac; \
    curl -fsSL --retry 3 "https://github.com/aaif-goose/goose/releases/download/v${GOOSE_VERSION}/goose-${arch}-unknown-linux-musl.tar.gz" -o /tmp/goose.tar.gz; \
    echo "$digest  /tmp/goose.tar.gz" | sha256sum -c -; \
    tar -xzf /tmp/goose.tar.gz -C /usr/local/bin ./goose; rm /tmp/goose.tar.gz; \
    goose --version; install -d /etc/goose; \
    ln -s /var/lib/ollama-lab-webui/client-profiles/selected/goose.yaml /etc/goose/config.yaml

# Keep lab commands available when the host only mounts workspace/.
COPY Makefile models.json .gitignore /opt/ollama-lab/
COPY .devcontainer/*.cjs /opt/ollama-lab/.devcontainer/
COPY .devcontainer/register-sandbox.py /opt/ollama-lab/.devcontainer/
COPY tests/*.test.cjs /opt/ollama-lab/tests/
ENV MAKEFILES=/opt/ollama-lab/Makefile
