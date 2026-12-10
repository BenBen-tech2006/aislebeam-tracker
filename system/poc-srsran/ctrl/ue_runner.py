#!/usr/bin/env python3
"""Chạy srsUE, đọc console và báo cho ncr_ctrl: C-RNTI (sau Random Access) và IP (sau PDU Session).

Đây là "báo cáo beam" giả lập: gNB thật học beam tốt nhất từ đo SSB/CSI của UE; trong PoC, ncr_ctrl biết
vị trí UE (bản sao số) nên chỉ cần ghép C-RNTI <-> UE.

  ue_runner.py --ue 0 --ctrl 10.53.1.10:5500 -- srsue /etc/srsran/ue0.conf
"""
import argparse, json, re, socket, subprocess, sys

ap = argparse.ArgumentParser()
ap.add_argument('--ue', type=int, required=True)
ap.add_argument('--ctrl', default='127.0.0.1:5500')
ap.add_argument('cmd', nargs=argparse.REMAINDER)
a = ap.parse_args()
cmd = a.cmd[1:] if a.cmd and a.cmd[0] == '--' else a.cmd
host, port = a.ctrl.split(':')
dst = (socket.gethostbyname(host), int(port))
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)


def send(msg):
    msg['ue'] = a.ue
    try:
        s.sendto(b'ABUE' + json.dumps(msg).encode(), dst)
    except OSError:
        pass


re_rnti = re.compile(r'c-rnti=(0x[0-9a-fA-F]+)')
re_ip = re.compile(r'PDU Session Establishment successful\. IP: ([0-9.]+)')
p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
for line in p.stdout:
    sys.stdout.write(line); sys.stdout.flush()
    m = re_rnti.search(line)
    if m:
        send({'event': 'rnti', 'rnti': m.group(1)})
    m = re_ip.search(line)
    if m:
        send({'event': 'attached', 'ip': m.group(1)})
        # gửi lại IP vài lần phòng mất gói UDP
        for _ in range(2):
            send({'event': 'attached', 'ip': m.group(1)})
send({'event': 'detached'})
sys.exit(p.wait())
