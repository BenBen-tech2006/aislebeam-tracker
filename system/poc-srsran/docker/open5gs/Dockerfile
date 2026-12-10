# Open5GS 5GC (một tiến trình "5gc" chạy đủ NRF/SCP/AMF/SMF/UPF/AUSF/UDM/UDR/PCF/NSSF/BSF) cho PoC AisleBeam.
# MongoDB chạy ở container riêng (image mongo chính thức).
ARG OS_VERSION=22.04
FROM ubuntu:${OS_VERSION}
ENV DEBIAN_FRONTEND=noninteractive
# Tùy chọn: chứng chỉ CA bổ sung (mạng có proxy TLS). Thư mục rỗng thì bỏ qua.
COPY extra-ca/ /usr/local/share/ca-certificates/extra/
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates \
    && update-ca-certificates \
    && apt-get install -y --no-install-recommends \
       python3-pip python3-setuptools python3-wheel ninja-build build-essential flex bison git meson cmake \
       libsctp-dev libgnutls28-dev libgcrypt-dev libssl-dev libidn11-dev libmongoc-dev libbson-dev libyaml-dev \
       libnghttp2-dev libmicrohttpd-dev libcurl4-gnutls-dev libtins-dev libtalloc-dev \
       gettext-base iproute2 iptables iputils-ping netcat-openbsd iperf3 \
    && rm -rf /var/lib/apt/lists/*
ARG OPEN5GS_VERSION=v2.7.7
RUN git clone --depth 1 --branch ${OPEN5GS_VERSION} https://github.com/open5gs/open5gs /open5gs \
    && cd /open5gs && meson build --prefix=/open5gs/install && ninja -C build && ninja -C build install \
    && rm -rf /open5gs/.git
RUN python3 -m pip install --no-cache-dir pymongo==4.10.1
WORKDIR /open5gs
COPY open5gs/5gc.yml.in open5gs/entrypoint.sh open5gs/add_subscribers.py ./
ENV PATH="${PATH}:/open5gs/build/tests/app"
ENTRYPOINT ["/open5gs/entrypoint.sh"]
CMD ["5gc", "-c", "/open5gs/5gc.yml"]
