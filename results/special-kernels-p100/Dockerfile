FROM nvidia/cuda:12.9.1-devel-ubuntu24.04
RUN apt-get update && apt-get install -y --no-install-recommends git build-essential python3 python3-venv ca-certificates curl && rm -rf /var/lib/apt/lists/*
COPY . /opt/sk
RUN git clone --depth 1 --branch v0.2.25 https://github.com/Niko1221/Strata.git /opt/Strata-qwen4 && cd /opt/Strata-qwen4 && git rev-parse HEAD && git checkout -q -B qwen4-p100 && git apply --whitespace=nowarn "/opt/sk/qwen4 35b a3b patches/patches/strata-0.2.25-qwen4-p100-full.patch"
RUN cd /opt/Strata-qwen4 && python3 -m venv .venv && .venv/bin/pip install -q --upgrade pip && .venv/bin/pip install -q -r terminal/requirements.txt cmake ninja pyyaml huggingface_hub
RUN cd /opt/Strata-qwen4 && .venv/bin/cmake -S engine -B build-q4lite-sm60 -G Ninja -DCMAKE_MAKE_PROGRAM=/opt/Strata-qwen4/.venv/bin/ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_COMPILER=/usr/local/cuda/bin/nvcc -DCMAKE_CUDA_ARCHITECTURES=60 -DSTRATA_ENABLE_CUDA=ON -DSTRATA_EXPERIMENTAL_SM60=ON -DSTRATA_NATIVE_EXPERTS=ON -DSTRATA_Q6K_EXPERTS=ON -DSTRATA_BUILD_TESTS=OFF -DSTRATA_GEOMETRY=q4_lite && .venv/bin/ninja -C build-q4lite-sm60 strata -j 10 && chmod -R a+rwX /opt/Strata-qwen4
ENTRYPOINT ["/bin/bash"]
