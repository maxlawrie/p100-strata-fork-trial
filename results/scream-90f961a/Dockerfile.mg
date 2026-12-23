# Megla123/Scream-P100 at 90f961a: engine-mg (Muse Glimmer 1.5 30B on two P100s) with its server.
# llama.cpp b13599 is built CPU-only as a library for the tokenizer process (engine-m5n/serve/m5n_tok).
# One stage on the CUDA 12.9 devel image. Build context: a clone of Scream-P100. Needs 30 GiB of free RAM (engine-mg/build.sh).
FROM nvidia/cuda:12.9.1-devel-ubuntu24.04
RUN apt-get update && apt-get install -y --no-install-recommends git cmake build-essential g++-13 ca-certificates python3 python3-pip \
    python3-venv binutils curl libgomp1 && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/py && /opt/py/bin/pip install --no-cache-dir gguf jinja2 numpy
ARG LLAMA_TAG=b13599
ARG JOBS=6
RUN git clone --depth 1 --branch ${LLAMA_TAG} https://github.com/ggml-org/llama.cpp /opt/llama.cpp \
    && cmake -S /opt/llama.cpp -B /opt/llama.cpp/build -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=OFF -DLLAMA_CURL=OFF \
       -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_TOOLS=OFF -DLLAMA_BUILD_SERVER=OFF \
    && cmake --build /opt/llama.cpp/build --target llama -j ${JOBS}
COPY . /opt/scream
WORKDIR /opt/scream
RUN L=/opt/llama.cpp && g++ -O2 -std=c++17 -I$L/include -I$L/ggml/include -o engine-m5n/serve/m5n_tok engine-m5n/serve/m5n_tok.cpp \
    -L$L/build/bin -lllama -Wl,-rpath,$L/build/bin
RUN cd engine-mg && bash build.sh && test -x mg || { cat mg.log; exit 1; }
ENV PY=/opt/py/bin/python LD_LIBRARY_PATH=/usr/local/cuda/lib64
ENTRYPOINT ["/bin/bash"]
