# Chạy PoC trên máy Windows 16 GB (WSL2)

Mọi thứ chạy trong Linux ảo của WSL2, không cần PC Linux riêng. Cần Windows 10 22H2 hoặc Windows 11, bật ảo hóa trong BIOS.

## 1. Cài WSL2 và Ubuntu 24.04 (một lần)

PowerShell (quyền Administrator):
```powershell
wsl --install -d Ubuntu-24.04
wsl --update
```
Khởi động lại máy nếu được hỏi, mở "Ubuntu 24.04" và tạo user.

## 2. Giới hạn RAM cho WSL2 (quan trọng với máy 16 GB)

Mặc định WSL2 chỉ lấy 50% RAM (8 GB), thiếu cho gNB + 2 UE + 5GC (ước tính 6 đến 8 GB lúc chạy, nhiều hơn lúc build). Tạo file `C:\Users\<tên bạn>\.wslconfig` theo mẫu `scripts/wslconfig.example`:
```ini
[wsl2]
memory=12GB
swap=8GB
```
Rồi trong PowerShell: `wsl --shutdown`. Khi chạy PoC hãy đóng trình duyệt nhiều tab và IDE nặng, vì Windows chỉ còn khoảng 4 GB.

## 3. Cài Docker

Chọn một trong hai (cả hai dùng chung kernel WSL2, nên SCTP bật một lần là đủ):
- Docker Desktop (backend WSL2, bật "Integration" cho Ubuntu-24.04), hoặc
- docker-ce ngay trong Ubuntu: `curl -fsSL https://get.docker.com | sh && sudo usermod -aG docker $USER` (thoát rồi vào lại shell).

## 4. Bật SCTP (bắt buộc: gNB nói chuyện với Open5GS qua SCTP)

Kernel WSL2 mặc định (6.6 và 6.18) có SCTP dạng module (`CONFIG_IP_SCTP=m`) nhưng không tự nạp. Trong Ubuntu:
```bash
git clone <repo> && cd aislebeam-tracker/system/poc-srsran
bash scripts/wsl-enable-sctp.sh      # modprobe sctp và ghi vào /etc/wsl.conf để tự nạp lần sau
bash scripts/check-env.sh            # phải báo 0 lỗi
```
Chưa tự kiểm chứng trên máy Windows nào (container cloud của mình không có SCTP), nên đây là phần cần thử đầu tiên. Nếu `check-env.sh` báo lỗi SCTP, xem mục 5.

## 5. Dự phòng: build kernel WSL2 có SCTP built-in (nếu modprobe không được)

Chỉ làm nếu mục 4 thất bại. Trong Ubuntu (mất khoảng 20 đến 40 phút):
```bash
sudo apt install -y build-essential flex bison libssl-dev libelf-dev bc dwarves python3
git clone --depth 1 -b linux-msft-wsl-6.6.y https://github.com/microsoft/WSL2-Linux-Kernel.git && cd WSL2-Linux-Kernel
sed -i 's/^CONFIG_IP_SCTP=m/CONFIG_IP_SCTP=y/' Microsoft/config-wsl
make -j$(nproc) KCONFIG_CONFIG=Microsoft/config-wsl
mkdir -p /mnt/c/wsl && cp arch/x86/boot/bzImage /mnt/c/wsl/bzImage-sctp
```
Rồi thêm vào `.wslconfig`: `kernel=C:\\wsl\\bzImage-sctp` và `wsl --shutdown`. Docker Desktop không chính thức hỗ trợ kernel tùy chỉnh ([tài liệu Docker](https://docs.docker.com/desktop/features/wsl/custom-kernels/)); trường hợp này nên dùng docker-ce trong Ubuntu.

## 6. Chạy

```bash
cd system/poc-srsran
docker compose up -d --build         # lần đầu 40 đến 90 phút (biên dịch gNB, srsUE, Open5GS). BUILD_JOBS=2 nếu hết RAM lúc build
docker compose logs -f ctrl          # JSON mỗi giây: lịch slot, beam khớp, Mbps
docker compose logs ue0 | grep -E "RRC Connected|PDU Session"
docker compose exec ue0 ping -c 5 10.45.0.1
docker compose exec ue0 iperf3 -c 10.45.0.1 -t 10 -R     # đo DL; bỏ -R để đo UL
```
Mặc định 2 UE (UE0 ở lối khó, UE1 ở lối dễ). UE vào cách nhau 20 giây, nên cần chờ khoảng 1 đến 2 phút sau khi gNB lên. Muốn 4 UE: `N_UE=4 docker compose --profile 4ue up -d` (cần RAM sát 12 GB, nên thử 2 UE trước).

Lưu ý khi chạy trên Windows:
- WSL2 tự tắt khi không còn cửa sổ Ubuntu nào mở, kéo theo mọi container. Giữ một cửa sổ Ubuntu mở (hoặc chạy `wsl -d Ubuntu-24.04 -- sleep infinity` trong một cửa sổ riêng) và không cho máy ngủ trong lúc chạy.
- Broker chỉ kích hoạt UE khi gNB đã chạy ổn định khoảng 2 giây, nên UE0 có thể khởi động cùng lúc gNB; log broker in dòng `UE0 active from global sample ...` khi UE vào.

## 7. Máy chậm hơn thời gian thực thì sao

Cả chuỗi chạy lockstep qua ZMQ, nên nếu CPU không đủ nhanh mô phỏng chỉ chạy chậm lại (log của `broker` ghi `rt_factor_dl`, 1.0 là đúng thời gian thực; trên 4 nhân mình đo 0.92). Số Mbps trong log tính theo giây thực nên sẽ thấp hơn thực tế đúng bằng hệ số đó. Số liệu dùng để so sánh các chế độ (đồng bộ bật/tắt) trên cùng một máy vẫn công bằng.
