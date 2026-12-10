#!/bin/bash
# Kiểm tra máy (WSL2 Ubuntu hoặc Linux) đủ điều kiện chạy PoC. Chạy: bash scripts/check-env.sh
ok=0; bad=0
pass() { echo "  [OK]   $1"; ok=$((ok+1)); }
fail() { echo "  [LỖI]  $1"; bad=$((bad+1)); }
warn() { echo "  [CHÚ Ý] $1"; }

echo "== Tài nguyên"
cores=$(nproc); mem_gb=$(awk '/MemTotal/ {printf "%.1f", $2/1048576}' /proc/meminfo)
[ "$cores" -ge 4 ] && pass "CPU: $cores nhân" || fail "CPU chỉ $cores nhân (cần >= 4)"
[ "$cores" -lt 8 ] && warn "dưới 8 nhân: mô phỏng chạy chậm hơn thời gian thực (vẫn đúng, chỉ chậm; số Mbps trong log tính theo giây thực nên thấp hơn)"
awk "BEGIN{exit !($mem_gb >= 10)}" && pass "RAM cho môi trường Linux: ${mem_gb} GB" \
  || fail "RAM cho Linux chỉ ${mem_gb} GB (cần >= 10 GB; trên WSL2 đặt memory=12GB trong .wslconfig, xem WINDOWS-WSL2.md)"
grep -qm1 avx2 /proc/cpuinfo && pass "CPU có AVX2 (image gNB build với x86-64-v3)" \
  || fail "CPU không có AVX2: build gNB với --build-arg MARCH=x86-64 (chậm hơn)"

echo "== SCTP (bắt buộc cho kết nối gNB - Open5GS)"
if ! grep -qi sctp /proc/net/protocols; then sudo modprobe sctp 2>/dev/null; fi
if grep -qi sctp /proc/net/protocols; then pass "kernel $(uname -r) có SCTP"; else
  fail "kernel $(uname -r) KHÔNG có SCTP. Trên WSL2: chạy 'sudo modprobe sctp'; nếu báo không tìm thấy module thì build kernel tùy chỉnh (WINDOWS-WSL2.md, mục 5)"; fi
python3 - <<'PY' 2>/dev/null && pass "tạo được socket SCTP" || fail "không tạo được socket SCTP"
import socket; socket.socket(socket.AF_INET, socket.SOCK_STREAM, 132).close()
PY

echo "== Docker"
if command -v docker >/dev/null; then
  docker info >/dev/null 2>&1 && pass "docker chạy ($(docker --version | cut -d, -f1))" || fail "docker có nhưng daemon chưa chạy"
  docker compose version >/dev/null 2>&1 && pass "docker compose có" || fail "thiếu docker compose v2"
else fail "chưa cài docker"; fi
[ -e /dev/net/tun ] && pass "/dev/net/tun có" || fail "thiếu /dev/net/tun"

echo; echo "Kết quả: $ok đạt, $bad lỗi"
[ "$bad" -eq 0 ]
