# gNB srsRAN Project 25.10 (chỉ ZMQ, không UHD/DPDK) + patch AisleBeam xuất lịch scheduler mỗi slot qua UDP.
# Build context: system/poc-srsran/
ARG OS_VERSION=24.04
FROM ubuntu:${OS_VERSION} AS builder
ENV DEBIAN_FRONTEND=noninteractive
COPY docker/extra-ca/ /usr/local/share/ca-certificates/extra/
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git \
    && update-ca-certificates \
    && apt-get install -y --no-install-recommends cmake make ninja-build gcc g++ pkg-config \
       libfftw3-dev libmbedtls-dev libsctp-dev libyaml-cpp-dev libgtest-dev libzmq3-dev \
    && rm -rf /var/lib/apt/lists/*
ARG SRSRAN_REF=release_25_10
RUN git clone --depth 1 --branch ${SRSRAN_REF} https://github.com/srsran/srsRAN_Project.git /src
COPY patches/srsran_project_25_10_aislebeam.patch /tmp/
RUN cd /src && git apply /tmp/srsran_project_25_10_aislebeam.patch
# MARCH: x86-64-v3 (AVX2) chạy được trên hầu hết PC từ 2015; đặt "native" nếu build và chạy cùng máy.
ARG MARCH=x86-64-v3
ARG NUM_JOBS=""
RUN cmake -S /src -B /src/build -G Ninja -DCMAKE_BUILD_TYPE=Release -DENABLE_ZEROMQ=ON -DENABLE_UHD=OFF \
      -DENABLE_DPDK=OFF -DBUILD_TESTING=OFF -DMARCH=${MARCH} \
    && ninja -C /src/build ${NUM_JOBS:+-j${NUM_JOBS}} gnb

FROM ubuntu:${OS_VERSION}
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
       libfftw3-double3 libfftw3-single3 libmbedtls-dev libsctp1 libyaml-cpp0.8 libzmq5 iproute2 iputils-ping netcat-openbsd \
    && rm -rf /var/lib/apt/lists/*
COPY --from=builder /src/build/apps/gnb/gnb /usr/local/bin/gnb
COPY configs/gnb_zmq.yml /etc/srsran/gnb_zmq.yml
WORKDIR /tmp
CMD ["gnb", "-c", "/etc/srsran/gnb_zmq.yml"]
