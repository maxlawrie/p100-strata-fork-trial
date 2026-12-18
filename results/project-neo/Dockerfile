FROM nvidia/cuda:12.9.1-devel-ubuntu24.04
RUN apt-get update && apt-get install -y --no-install-recommends cmake g++-13 gcc-13 python3 python3-venv ca-certificates curl && rm -rf /var/lib/apt/lists/*
COPY . /opt/neo
WORKDIR /opt/neo
RUN CUDA_HOME=/usr/local/cuda engine/build.sh
RUN python3 -m venv /opt/neo/.venv && /opt/neo/.venv/bin/pip install --no-cache-dir --no-deps --require-hashes -r setup/requirements.txt
ENV PYTHON=/opt/neo/.venv/bin/python NEO_LIB=/opt/neo/engine/build/libneo.so
ENTRYPOINT ["/bin/bash"]
