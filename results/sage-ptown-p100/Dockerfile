FROM nvidia/cuda:12.9.1-devel-ubuntu24.04
RUN apt-get update && apt-get install -y --no-install-recommends cmake git build-essential ca-certificates libgomp1 curl && rm -rf /var/lib/apt/lists/*
COPY . /opt/ptown
WORKDIR /opt
RUN export LDFLAGS="-Wl,--allow-shlib-undefined" && sed -i 's/-j "\$(nproc)"/-j 10/; s#"\$HERE"/patches/\*.patch#"$HERE"/patches/00[0-2]*.patch "$HERE"/patches/003[0-7]*.patch#' /opt/ptown/scripts/build.sh && grep -n "am -q" /opt/ptown/scripts/build.sh && bash /opt/ptown/scripts/build.sh /opt/llama-base
RUN cp -a /opt/llama-base /opt/llama-sage && cd /opt/llama-sage && git apply /opt/ptown/patches/branches/gp100-sage-p60km.patch && (cmake --build build -j 10 --target llama-server llama-bench > /opt/sage-build.log 2>&1; echo "SAGE-BUILD-EXIT $?" >> /opt/sage-build.log; tail -5 /opt/sage-build.log)
ENTRYPOINT ["/bin/bash"]
