#!/bin/bash
# UE_ID=0..3 -> cổng ZMQ 2x01 (tx, bind) / 2x00 (rx, nối tới broker), IMSI = 001010123456780 + UE_ID
set -e
: "${UE_ID:=0}" "${BROKER_HOST:=10.53.1.20}" "${CTRL:=10.53.1.10:5500}" "${UE_NETNS:=}"
export UE_ID BROKER_HOST UE_NETNS
export UE_TX_PORT=$((2101 + 100 * UE_ID)) UE_RX_PORT=$((2100 + 100 * UE_ID))
export UE_IMSI=$(printf "%015d" $((1010123456780 + UE_ID)))
envsubst < /etc/srsran/ue_zmq.conf.in > /etc/srsran/ue.conf
echo "UE${UE_ID}: IMSI ${UE_IMSI}, ZMQ tx *:${UE_TX_PORT} rx ${BROKER_HOST}:${UE_RX_PORT}"
exec python3 /usr/local/bin/ue_runner.py --ue ${UE_ID} --ctrl ${CTRL} -- srsue /etc/srsran/ue.conf "$@"
