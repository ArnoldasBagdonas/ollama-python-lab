FROM ghcr.io/lemonade-sdk/lemonade-server:v2026.52.0

USER root
ADD --checksum=sha256:476fb9b4c6ad3c24f318424fb8769ba1fac0da155e4239d31928c1c013b27045 https://github.com/ROCm/FastFlowLM/releases/download/v1.0.17/fastflowlm_1.0.17_linux.tar.gz /tmp/fastflowlm.tar.gz
RUN mkdir -p /opt/fastflowlm && tar -xzf /tmp/fastflowlm.tar.gz -C /opt/fastflowlm && \
    binary="$(find /opt/fastflowlm -name flm -type f -executable -print -quit)" && test -n "$binary" && \
    ln -s "$binary" /usr/local/bin/flm && rm /tmp/fastflowlm.tar.gz && \
    install -d -o 10001 -g 10001 /opt/lemonade/.config/flm /opt/lemonade/.config/flm/models
COPY defaults.json /opt/fastflowlm/lemonade-defaults.json
ENV LEMONADE_DEFAULTS_PATH=/opt/fastflowlm/lemonade-defaults.json
USER 10001:10001
