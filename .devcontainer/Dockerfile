# syntax=docker/dockerfile:1
FROM node:24-trixie-slim AS node
FROM node AS opencode
RUN npm install --global @opencode/cli@2.5.1 && cp -L /usr/local/bin/opencode /opt/opencode

FROM mcr.microsoft.com/devcontainers/python:3.12 AS desktop-tools
RUN <<'BASH'
#!/bin/bash
set -euo pipefail

apt-get update
apt-get install -y --no-install-recommends \
    curl ca-certificates xvfb xauth x11-utils openbox x11vnc novnc websockify scrot \
    libgl1 libgl1-mesa-dri libegl1 libopengl0 libxkbcommon-x11-0 libxcb-cursor0 libnss3 libsm6 \
    libice6 libdbus-1-3 libasound2
rm -rf /var/lib/apt/lists/*

scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
cd "$scratch"

download() {
    curl -fsSL --retry 3 "$1" -o "$2"
    printf '%s  %s\n' "$3" "$2" | sha256sum -c
}

extract() {
    chmod +x "$1"
    "./$1" --appimage-extract >/dev/null
    local appdir
    appdir=$(realpath squashfs-root)
    test -x "$appdir/AppRun"
    mv "$appdir" "$2"
    rm -f squashfs-root
    chmod -R a+rX "$2"
}

case "$(dpkg --print-architecture)" in
    amd64)
        kicad=kicad-10.0.9-x86_64-lite.AppImage
        download "https://downloads.kicad.org/kicad/linux/explore/stable/download/$kicad.tar" "$kicad.tar" \
            3a6e39b5031b4a144ae78f0fa4bbccb4aa347e8cb5d568f757faa14bc3379133
        tar -xf "$kicad.tar" "$kicad"
        extract "$kicad" /opt/kicad
        for command in kicad kicad-cli pcbnew eeschema; do
            printf '#!/bin/sh\nexec /opt/kicad/AppRun %s "$@"\n' "$command" >"/usr/local/bin/$command"
            chmod 0755 "/usr/local/bin/$command"
        done
        arch=x86_64
        sha=e2028091b1e4168ce75f62f49e9a6694932f7865911a712efed1368ee96c39b2
        ;;
    arm64)
        # KiCad's release AppImage is x86-64. Use the distribution build here.
        apt-get update
        apt-get install -y --no-install-recommends kicad
        rm -rf /var/lib/apt/lists/*
        arch=aarch64
        sha=6615a77b55c613bb5b9faeff87c37ef74cd6c67458b3c2af619fa1ebdfe8c181
        ;;
    *) echo 'CAD install supports amd64 and arm64.' >&2; exit 1 ;;
esac
freecad="FreeCAD_26.3-Linux-$arch.AppImage"
download "https://github.com/FreeCAD/FreeCAD/releases/download/26.3/$freecad" "$freecad" "$sha"
extract "$freecad" /opt/freecad
ln -s /opt/freecad/AppRun /usr/local/bin/freecad
printf '#!/bin/sh\nexec /opt/freecad/AppRun freecadcmd "$@"\n' >/usr/local/bin/freecadcmd
chmod 0755 /usr/local/bin/freecadcmd
BASH

FROM debian:trixie-slim AS sandbox-egress
RUN apt-get update && apt-get install -y --no-install-recommends squid && rm -rf /var/lib/apt/lists/*
COPY .devcontainer/webui-sandbox/egress.conf /etc/squid/squid.conf
USER proxy
CMD ["squid", "-N", "-f", "/etc/squid/squid.conf"]

FROM desktop-tools AS sandbox-runner
RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc gdb git libc6-dev make fonts-dejavu-core xdotool && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir open-terminal==0.19.1 matplotlib==3.11.2 Pillow==13.0.0 \
    && ln -s /sandbox /experiments && ln -s /sandbox /lab-sandbox
COPY --chmod=755 .devcontainer/screen/desktop-session.sh /usr/local/bin/cad-screen
COPY --chmod=755 .devcontainer/webui-sandbox/sandbox-help /usr/local/bin/sandbox-help
RUN ln -s sandbox-help /usr/local/bin/cad-help
ENV HOME=/tmp MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 \
    OPEN_TERMINAL_ENABLE_BROWSER=false OPEN_TERMINAL_ENABLE_DESKTOP=false \
    OPEN_TERMINAL_FILE_BROWSER_ROOT=/sandbox \
    CAD_SCREEN_HOST=0.0.0.0 CAD_SCREEN_PORT=6080 CAD_SCREEN_ROOT=/sandbox DISPLAY=:99 \
    LIBGL_ALWAYS_SOFTWARE=1 QT_X11_NO_MITSHM=1
ENV OPEN_TERMINAL_INFO="Project files are in /sandbox. HTTP and HTTPS clients can use the configured proxy to fetch public dependencies. For CAD work, use the native applications installed here. Use FreeCAD and freecadcmd for editable mechanical models, macros, STEP, geometry checks, and exports. Use KiCad and kicad-cli for schematics, libraries, boards, checks, and exports. Run sandbox-help or cad-help to discover the installed commands and native help. Create artifacts using the native programs, then reopen or validate them before reporting success. Flag dimensions missing from the inputs. To show a saved design in the shared desktop, run cad-screen open FILE."
USER 1000:1000
WORKDIR /sandbox
CMD ["sh", "-ec", "export XAUTHORITY=/tmp/ollama-lab-cad-$(id -u)/Xauthority; until [ -s \"$OPEN_TERMINAL_API_KEY_FILE\" ]; do sleep 1; done; exec open-terminal run --isolated --cors-allowed-origins http://127.0.0.1:3000"]

FROM desktop-tools AS workspace

RUN apt-get update && apt-get install -y --no-install-recommends xdotool && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

RUN pip install --no-cache-dir uv==0.13.15 && \
    uv venv /opt/open-webui && \
    uv --no-cache pip install --python /opt/open-webui/bin/python --torch-backend cpu open-webui==0.14.0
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
RUN apt-get update && apt-get install -y --no-install-recommends \
    chromium-headless-shell ffmpeg fonts-liberation && \
    rm -rf /var/lib/apt/lists/* && npm install --global @playwright/mcp@0.0.87 && npm cache clean --force
COPY .devcontainer/vscode/ /tmp/webui-browser/
RUN node /tmp/webui-browser/package-extension.cjs && rm -rf /tmp/webui-browser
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
COPY Makefile .gitignore /opt/ollama-lab/
COPY model-config/ /opt/ollama-lab/model-config/
COPY .devcontainer/workspace/ /opt/ollama-lab/.devcontainer/workspace/
COPY .devcontainer/host/ /opt/ollama-lab/.devcontainer/host/
COPY .devcontainer/screen/ /opt/ollama-lab/.devcontainer/screen/
COPY .devcontainer/vscode/terminal-image-paste.cjs /opt/ollama-lab/.devcontainer/vscode/
COPY .devcontainer/webui-sandbox/register-with-webui.py .devcontainer/webui-sandbox/internet-tool.py /opt/ollama-lab/.devcontainer/webui-sandbox/
COPY .devcontainer/account-recovery/open-webui.py /opt/ollama-lab/.devcontainer/account-recovery/
COPY tests/*.test.cjs /opt/ollama-lab/tests/
ENV MAKEFILES=/opt/ollama-lab/Makefile
