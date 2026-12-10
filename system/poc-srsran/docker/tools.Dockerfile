# chanbroker (C++) + ncr_ctrl (Python). Build context: system/poc-srsran/
FROM ubuntu:24.04 AS builder
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends g++ libzmq3-dev && rm -rf /var/lib/apt/lists/*
COPY broker/chanbroker.cpp /src/
RUN g++ -O3 -march=x86-64-v2 -std=c++17 /src/chanbroker.cpp -o /usr/local/bin/chanbroker -lzmq

FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
COPY docker/extra-ca/ /usr/local/share/ca-certificates/extra/
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libzmq5 python3 python3-pip \
       iproute2 netcat-openbsd && update-ca-certificates && rm -rf /var/lib/apt/lists/* \
    && pip3 install --no-cache-dir --break-system-packages numpy==2.1.3 paho-mqtt==2.1.0 websockets==13.1
COPY --from=builder /usr/local/bin/chanbroker /usr/local/bin/chanbroker
COPY ctrl/ /opt/aislebeam/ctrl/
COPY configs/ /opt/aislebeam/configs/
COPY data/ /opt/aislebeam/data/
WORKDIR /opt/aislebeam
