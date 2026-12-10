#!/bin/bash
# Khởi động 5GC: tạo IP loopback cho từng NF, tạo ogstun + NAT, nạp thuê bao vào MongoDB, rồi chạy lệnh.
set -e
: "${MONGODB_HOST:=mongo}" "${OPEN5GS_IP:=10.53.1.2}" "${UE_SUBNET:=10.45.0.0/16}" "${UE_GW:=10.45.0.1}"
: "${PLMN_MCC:=001}" "${PLMN_MNC:=01}" "${TAC:=7}" "${N_SUBSCRIBERS:=4}"
export MONGODB_HOST OPEN5GS_IP UE_SUBNET UE_GW PLMN_MCC PLMN_MNC TAC
envsubst < /open5gs/5gc.yml.in > /open5gs/5gc.yml
for i in $(seq 2 22); do
  ip link add name lo$i type dummy 2>/dev/null || true
  ip addr add 127.0.0.$i/24 dev lo$i 2>/dev/null || true
  ip link set lo$i up
done
if ! ip link show ogstun >/dev/null 2>&1; then
  ip tuntap add name ogstun mode tun
  ip addr add ${UE_GW}/${UE_SUBNET#*/} dev ogstun
  ip link set ogstun up
fi
sysctl -w net.ipv4.ip_forward=1 >/dev/null 2>&1 || true
iptables -t nat -C POSTROUTING -s ${UE_SUBNET} ! -o ogstun -j MASQUERADE 2>/dev/null \
  || iptables -t nat -A POSTROUTING -s ${UE_SUBNET} ! -o ogstun -j MASQUERADE
until nc -z ${MONGODB_HOST} 27017; do echo "chờ MongoDB ${MONGODB_HOST}:27017"; sleep 1; done
python3 /open5gs/add_subscribers.py --mongo ${MONGODB_HOST} --n ${N_SUBSCRIBERS}
# iperf3 server phía mạng lõi để đo throughput UE (DL: iperf3 -R)
(iperf3 -s -D -B ${UE_GW} || true)
exec stdbuf -oL "$@"
