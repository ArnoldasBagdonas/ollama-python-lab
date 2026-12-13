FROM node:24-trixie-slim AS node
FROM node AS opencode
RUN npm install --global @opencode/cli@2.5.1 && cp -L /usr/local/bin/opencode /opt/opencode

FROM mcr.microsoft.com/devcontainers/python:3.12

WORKDIR /workspace

COPY app/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt uv==0.13.15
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
