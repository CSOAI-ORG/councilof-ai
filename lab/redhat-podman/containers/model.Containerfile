# Local CPU model server for the lab: llama.cpp llama-server built from a pinned tag on UBI 9.
# Used because the lab has no free hosted inference route. Serves one public open-weights GGUF.
FROM registry.access.redhat.com/ubi9/ubi:latest AS build
RUN dnf -y install gcc-c++ cmake make git && dnf clean all
ARG LLAMA_CPP_REF=v1.2.0
# x86_64 default; on arm64 (e.g. Apple silicon Podman machine) pass --build-arg GGML_FLAGS="-DGGML_NATIVE=OFF"
ARG GGML_FLAGS="-DGGML_NATIVE=OFF -DGGML_AVX=ON -DGGML_AVX2=ON -DGGML_FMA=ON -DGGML_F16C=ON"
ARG LLAMA_CPP_COMMIT=7b923e60af99239b876f33c192b736623ab573cf
RUN git clone --depth 1 --branch "$LLAMA_CPP_REF" https://github.com/ggml-org/llama.cpp /src \
 && test "$(git -C /src rev-parse HEAD)" = "$LLAMA_CPP_COMMIT"
RUN cmake -S /src -B /build -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF -DBUILD_SHARED_LIBS=OFF \
      -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=ON $GGML_FLAGS \
 && cmake --build /build --target llama-server -j"$(nproc)"

FROM registry.access.redhat.com/ubi9/ubi-minimal:latest
RUN microdnf -y install libgomp libstdc++ && microdnf clean all
COPY --from=build /build/bin/llama-server /usr/local/bin/llama-server
LABEL org.opencontainers.image.title="csoai-lab-model" io.csoai.lab.llama_cpp_ref="v1.2.0"
USER 1001
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/llama-server"]
