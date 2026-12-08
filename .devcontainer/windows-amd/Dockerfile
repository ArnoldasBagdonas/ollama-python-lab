FROM ollama/ollama:0.40.21-rocm

ADD --checksum=sha256:28ded1254811192ebace1f76c0227580184af7b27ab2475fb9728295a702d541 https://github.com/ROCm/librocdxg/releases/download/v1.2.2/rocdxg-roct_1.2.2_amd64.deb /tmp/rocdxg.deb
RUN dpkg -i /tmp/rocdxg.deb && rm /tmp/rocdxg.deb
