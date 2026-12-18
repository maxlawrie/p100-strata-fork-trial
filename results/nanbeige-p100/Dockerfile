FROM nvidia/cuda:12.9.1-devel-ubuntu24.04 AS b
RUN apt-get update && apt-get install -y --no-install-recommends cmake git build-essential libcurl4-openssl-dev ca-certificates && rm -rf /var/lib/apt/lists/*
RUN git clone --branch p100-moe https://github.com/Kmic-68/llama.cpp /src && git -C /src checkout a85436b498309ffc01f0ec0c1e64ee96c890ddc7
RUN cmake -S /src -B /b -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF -DCMAKE_C_FLAGS=-march=znver1 -DCMAKE_CXX_FLAGS=-march=znver1 -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=60 -DGGML_CUDA_FA=ON "-DGGML_CUDA_FA_QUANTS=q4_0-q4_0;q8_0-q8_0;f16-f16;bf16-bf16;q8_0-q5_1;q5_1-q5_1;q8_0-q4_0;q5_0-q5_0;q5_0-q4_0" -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DBUILD_SHARED_LIBS=OFF && cmake --build /b --target llama-server -j 10
FROM nvidia/cuda:12.9.1-runtime-ubuntu24.04
RUN apt-get update && apt-get install -y --no-install-recommends libcurl4 libgomp1 ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=b /b/bin/llama-server /usr/local/bin/llama-server
ENTRYPOINT ["llama-server"]
