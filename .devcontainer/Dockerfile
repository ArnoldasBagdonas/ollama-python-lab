FROM node:24-trixie-slim AS node
FROM node AS opencode
RUN npm install --global @opencode/cli@2.5.1 && cp -L /usr/local/bin/opencode /opt/opencode

FROM mcr.microsoft.com/devcontainers/python:3.12 AS cad
COPY .devcontainer/cad/install.sh /tmp/install-cad.sh
RUN bash /tmp/install-cad.sh && rm /tmp/install-cad.sh

FROM cad AS sandbox-runner
RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc gdb libc6-dev make fonts-dejavu-core xdotool && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir open-terminal==0.19.1 matplotlib==3.11.2 Pillow==13.0.0 \
    && ln -s /sandbox /experiments && ln -s /sandbox /lab-sandbox
COPY --chmod=755 .devcontainer/cad/screen.sh /usr/local/bin/cad-screen
COPY --chmod=755 .devcontainer/sandbox/sandbox-help /usr/local/bin/sandbox-help
RUN ln -s sandbox-help /usr/local/bin/cad-help
ENV HOME=/tmp MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 \
    OPEN_TERMINAL_ENABLE_BROWSER=false OPEN_TERMINAL_ENABLE_DESKTOP=false \
    OPEN_TERMINAL_FILE_BROWSER_ROOT=/sandbox \
    CAD_SCREEN_HOST=0.0.0.0 CAD_SCREEN_PORT=6080 CAD_SCREEN_ROOT=/sandbox DISPLAY=:99 \
    LIBGL_ALWAYS_SOFTWARE=1 QT_X11_NO_MITSHM=1
ENV OPEN_TERMINAL_INFO="Project files are in /sandbox. For CAD work, use the native applications installed here. Use FreeCAD and freecadcmd for editable mechanical models, macros, STEP, geometry checks, and exports. Use KiCad and kicad-cli for schematics, libraries, boards, checks, and exports. Run sandbox-help or cad-help to discover the installed commands and native help. Create artifacts using the native programs, then reopen or validate them before reporting success. Flag dimensions missing from the inputs. To show a saved design in the shared desktop, run cad-screen open FILE. When the NPU tools are present, call npu_models to discover installed models and npu_inspect_reference to inspect a local drawing or image."
USER 1000:1000
WORKDIR /sandbox
CMD ["sh", "-ec", "export XAUTHORITY=/tmp/ollama-lab-cad-$(id -u)/Xauthority; until [ -s \"$OPEN_TERMINAL_API_KEY_FILE\" ]; do sleep 1; done; exec open-terminal run --isolated --cors-allowed-origins http://127.0.0.1:3000"]

FROM sandbox-runner AS views3d
USER root
COPY .devcontainer/3d_from_views/requirements.lock /tmp/views3d-requirements.lock
RUN python -m venv /opt/views3d \
    && /opt/views3d/bin/pip install --no-cache-dir -r /tmp/views3d-requirements.lock \
    && install -d -o 1000 -g 1000 -m 0700 /state
COPY packages/views3d /opt/ollama-lab/packages/views3d
RUN /opt/views3d/bin/pip install --no-cache-dir --no-deps /opt/ollama-lab/packages/views3d
COPY --chmod=755 .devcontainer/3d_from_views/help /usr/local/bin/views3d-help
ENV PATH=/opt/views3d/bin:$PATH \
    OPEN_TERMINAL_INFO="Use views3d-help and the typed views3d tools. Start with one job. Read each image using read_file. Revise and fit the same job until the controller returns a stop reason. Use the best valid attempt and export the evidence ZIP."
USER 1000:1000

FROM cad AS workspace

RUN apt-get update && apt-get install -y --no-install-recommends xdotool && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir mcp==1.26.0

WORKDIR /workspace

RUN pip install --no-cache-dir uv==0.13.15
RUN install -d -o vscode -g vscode -m 0750 /var/lib/ollama-lab-webui
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && \
    ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx
COPY --from=opencode /opt/opencode /usr/local/bin/opencode
RUN opencode --version && install -d -o vscode -g vscode /home/vscode/.config/opencode && \
    ln -s /var/lib/ollama-lab-webui/client-profiles/selected/opencode.json /home/vscode/.config/opencode/opencode.json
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
    goose --version; install -d -o vscode -g vscode /home/vscode/.config/goose; \
    ln -s /var/lib/ollama-lab-webui/client-profiles/selected/goose.yaml /home/vscode/.config/goose/config.yaml

# Keep lab commands available when the host only mounts workspace/.
COPY --from=views3d /opt/views3d /opt/views3d
COPY Makefile .gitignore /opt/ollama-lab/
COPY model-config/ /opt/ollama-lab/model-config/
COPY .devcontainer/*.cjs /opt/ollama-lab/.devcontainer/
COPY .devcontainer/register-sandbox.py .devcontainer/register-cad.py .devcontainer/register-views3d.py /opt/ollama-lab/.devcontainer/
COPY .devcontainer/cad/ /opt/ollama-lab/.devcontainer/cad/
COPY tests/*.test.cjs /opt/ollama-lab/tests/
COPY tests/views3d /opt/ollama-lab/tests/views3d
COPY packages/views3d /opt/ollama-lab/packages/views3d
COPY benchmarks/views3d /opt/ollama-lab/benchmarks/views3d
COPY prompts /opt/ollama-lab/prompts
COPY .devcontainer/3d_from_views/requirements.lock /opt/ollama-lab/.devcontainer/3d_from_views/requirements.lock
COPY .devcontainer/n8n/workflow.json /opt/ollama-lab/.devcontainer/n8n/workflow.json
ENV MAKEFILES=/opt/ollama-lab/Makefile
