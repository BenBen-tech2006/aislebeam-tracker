#!/bin/bash
# Nạp SCTP cho WSL2 mỗi lần khởi động (kernel WSL2 mặc định có SCTP dạng module, nhưng không tự nạp).
# Docker (Docker Desktop hay docker-ce trong WSL) dùng chung kernel này nên nạp một lần là đủ cho mọi container.
set -e
sudo modprobe sctp
grep -qi sctp /proc/net/protocols && echo "SCTP đã nạp" || { echo "không nạp được SCTP, xem WINDOWS-WSL2.md mục 5"; exit 1; }
if ! grep -q "modprobe sctp" /etc/wsl.conf 2>/dev/null; then
  printf '\n[boot]\ncommand = modprobe sctp\n' | sudo tee -a /etc/wsl.conf >/dev/null
  echo "Đã thêm vào /etc/wsl.conf: lần sau WSL tự nạp SCTP (có hiệu lực sau 'wsl --shutdown')"
fi
