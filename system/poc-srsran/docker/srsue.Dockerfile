# srsUE (srsRAN_4G 26.10) 5G SA với ZMQ + ue_runner báo C-RNTI cho ncr_ctrl. Build context: system/poc-srsran/
ARG OS_VERSION=24.04
FROM ubuntu:${OS_VERSION} AS builder
ENV DEBIAN_FRONTEND=noninteractive
COPY docker/extra-ca/ /usr/local/share/ca-certificates/extra/
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git \
    && update-ca-certificates \
    && apt-get install -y --no-install-recommends cmake make ninja-build gcc g++ pkg-config \
       libfftw3-dev libmbedtls-dev libboost-program-options-dev libconfig++-dev libsctp-dev libzmq3-dev \
    && rm -rf /var/lib/apt/lists/*
ARG SRSRAN4G_REF=release_26_10
RUN git clone --depth 1 --branch ${SRSRAN4G_REF} https://github.com/srsran/srsRAN_4G.git /src
ARG NUM_JOBS=""
RUN cmake -S /src -B /src/build -G Ninja -DCMAKE_BUILD_TYPE=Release -DENABLE_UHD=OFF -DENABLE_BLADERF=OFF \
      -DENABLE_SOAPYSDR=OFF -DENABLE_ZEROMQ=ON -DENABLE_SRSENB=OFF -DENABLE_SRSEPC=OFF \
    && ninja -C /src/build ${NUM_JOBS:+-j${NUM_JOBS}} srsue srsran_rf srsran_rf_zmq \
    && mkdir -p /out && cp -a /src/build/lib/src/phy/rf/libsrsran_rf*.so* /out/

FROM ubuntu:${OS_VERSION}
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
       libfftw3-double3 libfftw3-single3 libmbedtls-dev libboost-program-options1.83.0 libconfig++9v5 libsctp1 libzmq5 \
       python3 iproute2 iputils-ping iperf3 gettext-base \
    && rm -rf /var/lib/apt/lists/*
COPY --from=builder /src/build/srsue/src/srsue /usr/local/bin/srsue
# Driver RF nạp động (ZMQ là plugin libsrsran_rf_zmq.so)
COPY --from=builder /out/ /usr/local/lib/
RUN ldconfig
COPY configs/ue_zmq.conf.in /etc/srsran/ue_zmq.conf.in
COPY ctrl/ue_runner.py docker/ue_entrypoint.sh /usr/local/bin/
ENTRYPOINT ["/usr/local/bin/ue_entrypoint.sh"]
