FROM python:3.12-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc gdb libc6-dev make fonts-dejavu-core && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir open-terminal==0.19.1 matplotlib==3.11.2 Pillow==13.0.0 \
    && useradd --uid 1000 --no-create-home --shell /bin/bash runner

ENV HOME=/tmp MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 \
    OPEN_TERMINAL_ENABLE_BROWSER=false OPEN_TERMINAL_ENABLE_DESKTOP=false
# Saved chats and their scripts can still refer to the former working directory.
RUN ln -s /sandbox /experiments && ln -s /sandbox /lab-sandbox
USER runner
WORKDIR /sandbox

# The first make run provisions the key.
CMD ["sh", "-ec", "until [ -s \"$OPEN_TERMINAL_API_KEY_FILE\" ]; do sleep 1; done; exec open-terminal run --isolated --cors-allowed-origins http://127.0.0.1:3000"]
