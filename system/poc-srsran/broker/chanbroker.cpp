// AisleBeam PoC (W3) - ZMQ channel broker between one srsRAN gNB and N srsUE.
//
// Replaces the GNU Radio multi-UE flowgraph of the srsRAN tutorials with a small C++ program that, in addition to
// mixing the streams, applies a per-slot analog-beam channel:
//
//   DL:  y_i[n] = a_i(beam_dl(slot(n))) * x_gnb[n] + w_i[n]
//   beam 255 ("SWEEP") = mỗi UE thấy beam tốt nhất của nó: tương đương 8 SSB quét beam (mỗi UE thu SSB của beam
//   mạnh nhất) - dùng cho slot chỉ có tín hiệu quảng bá (SSB/SIB/RAR) và, mặc định, cho cả chiều UL.
//   UL:  y_gnb[n] = sum_i a_i(beam_ul(slot(n))) * x_i[n - start_i] + w[n]
//
// a_i(b) = 10^((snr_i(b) - snr_ref)/20), noise power = ref_power / 10^(snr_ref/10), so that the per-UE SNR seen on a
// fully loaded carrier equals snr_i(b). snr_i(b) (dB, UE i, beam b) and the beam of every slot are pushed by the NCR
// controller (ncr_ctrl.py) over UDP. No RF, no transmission: everything stays inside the PC.
//
// ZMQ wiring (same convention as srsRAN tutorials, fc32 samples):
//   gNB  tx REP  tcp://*:2000        <- broker REQ   (--gnb-tx)
//   gNB  rx REQ  -> broker REP bind  (--gnb-rx-bind, default tcp://*:2001)
//   UE i tx REP  tcp://*:2x01        <- broker REQ   (--ue tx=...,rx=...)
//   UE i rx REQ  -> broker REP bind  (rx=tcp://*:2x00)
//
// Time alignment: gNB and srsUE ZMQ radios count timestamps in samples from 0. UE i starts reading the DL stream at
// global sample start_i, so its UL sample k belongs to global sample start_i + k.
//
// Build: g++ -O3 -march=x86-64-v2 -std=c++17 chanbroker.cpp -o chanbroker -lzmq
#include <zmq.h>

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <random>
#include <string>
#include <vector>

using cf     = std::complex<float>;
using clk    = std::chrono::steady_clock;
using tpoint = clk::time_point;

static double now_s()
{
  return std::chrono::duration<double>(clk::now().time_since_epoch()).count();
}

// Simple FIFO of complex samples with an absolute (global) index for the front element.
struct fifo {
  std::vector<cf> buf;
  size_t          head = 0;
  uint64_t        base = 0; // global index of buf[head]
  size_t          size() const { return buf.size() - head; }
  void            push(const cf* p, size_t n) { buf.insert(buf.end(), p, p + n); }
  const cf*       data() const { return buf.data() + head; }
  void            pop(size_t n)
  {
    head += n;
    base += n;
    if (head > (1u << 20) && head * 2 > buf.size()) {
      buf.erase(buf.begin(), buf.begin() + head);
      head = 0;
    }
  }
  void clear(uint64_t new_base)
  {
    buf.clear();
    head = 0;
    base = new_base;
  }
};

struct beam_entry {
  int8_t beam = -1;
  double t    = -1e9; // wall time of update
};

struct ue_ctx {
  std::string tx_addr, rx_bind;
  void*       req_tx = nullptr; // REQ to UE tx REP
  void*       rep_rx = nullptr; // REP for UE rx REQ
  bool        active = false;
  bool        rx_pending = false; // UE asked for DL samples
  bool        tx_outstanding = false;
  double      last_req_t = 0, tx_sent_t = 0;
  uint64_t    start = 0; // global sample where this UE started reading DL
  fifo        dl_out;    // processed DL samples waiting for UE
  fifo        ul_in;     // UL samples from UE, base = global index
  uint64_t    dl_bytes = 0, ul_bytes = 0;
  double      ul_ref = 0;
  bool        ul_started = false; // EMA công suất phát UL của UE trên các khối "có tín hiệu" (UE ZMQ phát yếu hơn gNB nhiều)
};

struct config {
  std::string        gnb_tx = "tcp://127.0.0.1:2000";
  std::string        gnb_rx_bind = "tcp://*:2001";
  std::vector<std::pair<std::string, std::string>> ues;
  double             srate = 11.52e6;
  int                numerology = 0;
  int                ctrl_port = 5600;
  std::string        stats_udp; // ip:port, JSON every second
  double             snr_ref = 30.0;
  double             ul_relax_s = 0.0;   // >0: bỏ ràng buộc UL của UE chậm quá ngần này giây (mặc định tắt: làm hệ bò/đứng khi 2 UE cùng tải)
  double             ul_snr_cap = 1e9;   // giới hạn SNR UL từng UE (dB), mô phỏng điều khiển công suất UL; chẩn đoán near-far
  double             ref_power = 0.0; // 0 = auto (EMA of DL power on loaded symbols)
  double             default_snr = 25.0;
  int64_t            dl_offset = 0, ul_offset = 0; // samples, slot alignment correction
  std::string        calib_file;
  int                calib_slots = 20000;
  bool               no_beam = false; // pass-through: all beams equal default_snr
  bool               idle_hold = false;
  double             ul_margin_slots = -1.0;
  double             lead_slots = 2.0;   // UL được phép dẫn trước DL bao nhiêu slot
  bool               align_start = true;
  bool               wait_ue = false;    // giữ gNB đứng yên tới khi UE đầu tiên vào (UE0 bắt đầu ở mẫu 0, giống nối trực tiếp) // slot without schedule entry: hold last beam (default: SWEEP)
};

static void usage()
{
  std::puts("chanbroker [--gnb-tx tcp://h:2000] [--gnb-rx-bind tcp://*:2001] --ue tx=tcp://h:2101,rx=tcp://*:2100 ...\n"
            "           [--srate 11.52e6] [--mu 0] [--ctrl-port 5600] [--stats-udp ip:port] [--snr-ref 30]\n"
            "           [--ref-power P] [--ul-snr-cap dB] [--ul-relax s] [--default-snr 25] [--dl-offset N] [--ul-offset N] [--calib-file f]\n"
            "           [--no-beam] [--idle-hold]");
}

static config parse(int argc, char** argv)
{
  config c;
  for (int i = 1; i < argc; ++i) {
    std::string a = argv[i];
    auto        nx = [&]() -> std::string {
      if (i + 1 >= argc) {
        usage();
        std::exit(1);
      }
      return argv[++i];
    };
    if (a == "--gnb-tx") c.gnb_tx = nx();
    else if (a == "--gnb-rx-bind") c.gnb_rx_bind = nx();
    else if (a == "--ue") {
      std::string s = nx(), tx, rx;
      size_t      p = 0;
      while (p < s.size()) {
        size_t q = s.find(',', p);
        if (q == std::string::npos) q = s.size();
        std::string kv = s.substr(p, q - p);
        if (kv.rfind("tx=", 0) == 0) tx = kv.substr(3);
        if (kv.rfind("rx=", 0) == 0) rx = kv.substr(3);
        p = q + 1;
      }
      c.ues.emplace_back(tx, rx);
    } else if (a == "--srate") c.srate = std::atof(nx().c_str());
    else if (a == "--mu") c.numerology = std::atoi(nx().c_str());
    else if (a == "--ctrl-port") c.ctrl_port = std::atoi(nx().c_str());
    else if (a == "--stats-udp") c.stats_udp = nx();
    else if (a == "--snr-ref") c.snr_ref = std::atof(nx().c_str());
    else if (a == "--ref-power") c.ref_power = std::atof(nx().c_str());
    else if (a == "--ul-relax") c.ul_relax_s = std::atof(nx().c_str());
    else if (a == "--ul-snr-cap") c.ul_snr_cap = std::atof(nx().c_str());
    else if (a == "--default-snr") c.default_snr = std::atof(nx().c_str());
    else if (a == "--dl-offset") c.dl_offset = std::atoll(nx().c_str());
    else if (a == "--ul-offset") c.ul_offset = std::atoll(nx().c_str());
    else if (a == "--calib-file") c.calib_file = nx();
    else if (a == "--calib-slots") c.calib_slots = std::atoi(nx().c_str());
    else if (a == "--no-beam") c.no_beam = true;
    else if (a == "--idle-hold") c.idle_hold = true;
    else if (a == "--lead") c.lead_slots = std::atof(nx().c_str());
    else if (a == "--wait-ue") c.wait_ue = true;
    else if (a == "--no-align") c.align_start = false;
    else if (a == "--ul-margin") c.ul_margin_slots = std::atof(nx().c_str());
    else {
      usage();
      std::exit(a == "-h" || a == "--help" ? 0 : 1);
    }
  }
  if (c.ues.empty()) {
    std::fprintf(stderr, "need at least one --ue\n");
    std::exit(1);
  }
  return c;
}

static void* mk_sock(void* ctx, int type)
{
  void* s = zmq_socket(ctx, type);
  int   z = 0;
  zmq_setsockopt(s, ZMQ_LINGER, &z, sizeof(z));
  if (type == ZMQ_REQ) {
    int one = 1;
    zmq_setsockopt(s, ZMQ_REQ_RELAXED, &one, sizeof(one));
    zmq_setsockopt(s, ZMQ_REQ_CORRELATE, &one, sizeof(one));
  }
  return s;
}

int main(int argc, char** argv)
{
  config cfg = parse(argc, argv);

  const int      NB          = 8;
  const int      SWEEP       = NB; // internal index for beam 255
  const uint64_t sps         = static_cast<uint64_t>(std::llround(cfg.srate / 1000.0 / (1 << cfg.numerology)));
  const uint32_t nslots_sf   = 10240u << cfg.numerology;
  const size_t   MAXCHUNK    = sps * 2;          // max samples per ZMQ reply
  const size_t   LOW_WATER   = sps * 4;          // keep at least 4 slots ready for every UE
  const size_t   UE_MAX_Q    = sps * 2000;       // 2 s backlog -> UE considered dead
  const double   UE_IDLE_S   = 3.0;
  const int      UE_N        = static_cast<int>(cfg.ues.size());

  std::printf("chanbroker: %d UE, srate %.3f Msps, %llu samples/slot, snr_ref %.1f dB\n", UE_N, cfg.srate / 1e6,
              (unsigned long long)sps, cfg.snr_ref);

  void* ctx    = zmq_ctx_new();
  void* gnb_tx = mk_sock(ctx, ZMQ_REQ);
  void* gnb_rx = mk_sock(ctx, ZMQ_REP);
  if (zmq_connect(gnb_tx, cfg.gnb_tx.c_str()) || zmq_bind(gnb_rx, cfg.gnb_rx_bind.c_str())) {
    std::perror("zmq gnb");
    return 1;
  }
  std::vector<ue_ctx> ues(UE_N);
  for (int i = 0; i < UE_N; ++i) {
    ues[i].tx_addr = cfg.ues[i].first;
    ues[i].rx_bind = cfg.ues[i].second;
    ues[i].req_tx  = mk_sock(ctx, ZMQ_REQ);
    ues[i].rep_rx  = mk_sock(ctx, ZMQ_REP);
    if (zmq_connect(ues[i].req_tx, ues[i].tx_addr.c_str()) || zmq_bind(ues[i].rep_rx, ues[i].rx_bind.c_str())) {
      std::perror("zmq ue");
      return 1;
    }
  }

  // Control UDP socket.
  int ctl = ::socket(AF_INET, SOCK_DGRAM, 0);
  {
    sockaddr_in a{};
    a.sin_family      = AF_INET;
    a.sin_port        = htons(cfg.ctrl_port);
    a.sin_addr.s_addr = INADDR_ANY;
    if (::bind(ctl, reinterpret_cast<sockaddr*>(&a), sizeof(a)) != 0) {
      std::perror("bind ctrl");
      return 1;
    }
  }
  sockaddr_in stats_dst{};
  bool        stats_on = false;
  if (!cfg.stats_udp.empty()) {
    auto p = cfg.stats_udp.rfind(':');
    stats_dst.sin_family = AF_INET;
    stats_dst.sin_port   = htons(std::atoi(cfg.stats_udp.substr(p + 1).c_str()));
    stats_on             = inet_pton(AF_INET, cfg.stats_udp.substr(0, p).c_str(), &stats_dst.sin_addr) == 1;
  }

  // Channel state.
  std::vector<float>      snr(UE_N * NB, static_cast<float>(cfg.default_snr));
  std::vector<beam_entry> bdl(nslots_sf), bul(nslots_sf);
  int                     last_dl_beam = SWEEP, last_ul_beam = SWEEP;
  double                  ref_power = cfg.ref_power > 0 ? cfg.ref_power : 0.0;
  bool                    ref_auto  = cfg.ref_power <= 0;
  double                  ref_ema   = 0.0;

  // Noise table (unit power complex Gaussian).
  const size_t    NT = 1u << 20;
  std::vector<cf> noise(NT);
  {
    std::mt19937                    rng(12345);
    std::normal_distribution<float> nd(0.f, std::sqrt(0.5f));
    for (auto& v : noise) v = cf(nd(rng), nd(rng));
  }
  std::mt19937 rng_off(777);

  // Calibration recording.
  FILE*              calib = cfg.calib_file.empty() ? nullptr : std::fopen(cfg.calib_file.c_str(), "wb");
  int                calib_left = cfg.calib_slots;
  double             slot_acc   = 0;
  uint64_t           slot_cur   = UINT64_MAX;

  fifo     dl_in;      // raw DL from gNB
  fifo     gnb_ul_out; // mixed UL waiting for gNB
  uint64_t ul_g          = 0; // next global UL sample to produce
  bool     gnb_tx_out    = false;
  bool     dl_seen       = false; // đã nhận DL đầu tiên từ gNB
  double   gnb_first_t   = -1;    // thời điểm gNB gửi yêu cầu UL đầu tiên (gNB đã khởi tạo xong radio)
  double   last_dl_t     = -1;    // thời điểm nhận DL gần nhất (để phát hiện gNB bị đứng)
  bool     gnb_rx_pending = false;
  double   gnb_tx_sent_t = 0;

  // Stats.
  uint64_t st_dl = 0, st_ul = 0, st_miss_dl = 0, st_miss_ul = 0, st_hit_dl = 0, st_hit_ul = 0;
  double   st_t0 = now_s();
  uint64_t st_beam_hist[2][NB + 1] = {};
  auto     snr_of = [&](int i, int b) -> float {
    if (cfg.no_beam) return static_cast<float>(cfg.default_snr);
    if (b == SWEEP) return *std::max_element(snr.begin() + i * NB, snr.begin() + (i + 1) * NB);
    return snr[i * NB + b];
  };

  std::vector<cf> rxbuf(1 << 18);
  std::vector<cf> tmp;

  auto slot_of = [&](uint64_t g, int64_t off) -> uint32_t {
    int64_t gg = static_cast<int64_t>(g) + off;
    if (gg < 0) gg = 0;
    return static_cast<uint32_t>((static_cast<uint64_t>(gg) / sps) % nslots_sf);
  };
  auto beam_for = [&](std::vector<beam_entry>& tbl, uint32_t slot, int& last, uint64_t& hit, uint64_t& miss,
                      double tnow) -> int {
    const beam_entry& e = tbl[slot];
    if (e.beam >= 0 && tnow - e.t < 5.0) {
      last = e.beam;
      ++hit;
    } else {
      ++miss;
      if (!cfg.idle_hold) return SWEEP;
    }
    return last;
  };

  std::vector<zmq_pollitem_t> items;
  for (;;) {
    items.clear();
    items.push_back({gnb_tx, 0, ZMQ_POLLIN, 0});
    items.push_back({gnb_rx, 0, ZMQ_POLLIN, 0});
    items.push_back({nullptr, ctl, ZMQ_POLLIN, 0});
    for (auto& u : ues) {
      items.push_back({u.req_tx, 0, ZMQ_POLLIN, 0});
      items.push_back({u.rep_rx, 0, ZMQ_POLLIN, 0});
    }
    zmq_poll(items.data(), static_cast<int>(items.size()), 1);
    const double tnow = now_s();

    // --- control messages
    if (items[2].revents & ZMQ_POLLIN) {
      uint8_t pkt[65536];
      ssize_t n;
      while ((n = ::recv(ctl, pkt, sizeof(pkt), MSG_DONTWAIT)) > 0) {
        if (n >= 8 && std::memcmp(pkt, "ABBM", 4) == 0) {
          // beam schedule: "ABBM" u8 ver u8 node u16 n, entries {u32 slot, u8 dir, u8 beam, u16 rnti}
          uint16_t cnt;
          std::memcpy(&cnt, pkt + 6, 2);
          for (unsigned k = 0; k < cnt && 8 + 8 * (k + 1) <= static_cast<unsigned>(n); ++k) {
            const uint8_t* e = pkt + 8 + 8 * k;
            uint32_t       sl;
            std::memcpy(&sl, e, 4);
            sl %= nslots_sf;
            int b = e[5] == 255 ? SWEEP : e[5] % NB;
            auto& tb = (e[4] == 0) ? bdl : bul;
            tb[sl].beam = static_cast<int8_t>(b);
            tb[sl].t    = tnow;
          }
        } else if (n >= 6 && std::memcmp(pkt, "ABSN", 4) == 0) {
          int nu = pkt[4], nb = pkt[5];
          for (int u = 0; u < nu && u < UE_N; ++u)
            for (int b = 0; b < nb && b < NB; ++b) {
              size_t off = 6 + 4 * (u * nb + b);
              if (off + 4 <= static_cast<size_t>(n)) std::memcpy(&snr[u * NB + b], pkt + off, 4);
            }
        }
      }
    }

    // --- DL from gNB
    if (items[0].revents & ZMQ_POLLIN) {
      int n = zmq_recv(gnb_tx, rxbuf.data(), rxbuf.size() * sizeof(cf), ZMQ_DONTWAIT);
      if (n > 0) {
        dl_in.push(rxbuf.data(), static_cast<size_t>(n) / sizeof(cf));
        gnb_tx_out = false;
        dl_seen    = true;
        last_dl_t  = tnow;
      }
    }
    // --- UL from UEs
    for (int i = 0; i < UE_N; ++i) {
      ue_ctx& u = ues[i];
      if (items[3 + 2 * i].revents & ZMQ_POLLIN) {
        int n = zmq_recv(u.req_tx, rxbuf.data(), rxbuf.size() * sizeof(cf), ZMQ_DONTWAIT);
        if (n > 0) {
          u.tx_outstanding = false;
          if (u.active) {
            size_t ns = static_cast<size_t>(n) / sizeof(cf);
            if (!u.ul_started) {
              u.ul_started = true;
              std::printf("UE first UL reply (%zu samples, ul_g=%llu, ue base=%llu)\n", ns, (unsigned long long)ul_g,
                          (unsigned long long)u.ul_in.base);
            }
            u.ul_in.push(rxbuf.data(), ns);
            // tham chiếu công suất UL: theo từng khối 1/4 slot, chỉ lấy khối có tín hiệu
            for (size_t k0 = 0; k0 + sps / 4 <= ns; k0 += sps / 4) {
              double p = 0;
              for (size_t k = 0; k < sps / 4; ++k) p += std::norm(rxbuf[k0 + k]);
              p /= double(sps / 4);
              if (p <= 0) continue;
              if (getenv("CB_DEBUG_UL") && p > 1e3) {
                static int cnt = 0;
                if (cnt++ < 60)
                  std::printf("ULBURST g=%llu slot=%llu p=%.3e ul_g=%llu\n",
                              (unsigned long long)(u.ul_in.base + u.ul_in.size() - ns + k0),
                              (unsigned long long)((u.ul_in.base + u.ul_in.size() - ns + k0) / sps), p,
                              (unsigned long long)ul_g);
              }
              // Đường bao công suất UL của UE: tăng nhanh nhưng không nhảy thẳng theo 1 khối (một khối đột biến, vd lúc UE vừa
              // khởi động, từng làm ul_ref kẹt cao hàng chục dB -> UL bị chuẩn hoá quá nhỏ, SNR UL ~ -25 dB), và giảm dần
              // theo thời gian (~0.5 s mỗi 1/e) nên tự hồi phục sau đột biến.
              if (u.ul_ref <= 0) u.ul_ref = p;
              else if (p > u.ul_ref) u.ul_ref += 0.1 * (p - u.ul_ref);
              else if (p > 1e-4 * u.ul_ref) u.ul_ref *= 0.9995; // bỏ qua khối gần như im lặng (rò, làm tròn)
            }
            u.ul_bytes += n;
          }
        }
      }
      if (items[4 + 2 * i].revents & ZMQ_POLLIN) {
        char d[16];
        if (zmq_recv(u.rep_rx, d, sizeof(d), ZMQ_DONTWAIT) >= 0) {
          u.rx_pending = true;
          u.last_req_t = tnow;
        }
      }
    }
    // Kích hoạt UE (đã gửi yêu cầu DL) chỉ khi gNB đã chạy ổn định >= 2 s. UE vào ngay lúc gNB còn khởi tạo
    // làm gNB đứng/phát DL cực chậm hoặc UL của UE lệch mốc (đã đo trên cloud: UE trễ >=3 s sau gNB 5/5 attach, UE vào ngay 1/5).
    for (int i = 0; i < UE_N; ++i) {
      ue_ctx& u = ues[i];
      if (u.active || !u.rx_pending) continue;
      if (!(gnb_first_t >= 0 && tnow - gnb_first_t > 2.0)) continue;
      u.active = true;
      // UE vào muộn bắt đầu nhận DL từ ranh giới khung (10 slot) kế tiếp, để mốc thời gian UE khớp khung của gNB
      const uint64_t fr = 10 * sps;
      u.start  = cfg.align_start ? ((dl_in.base + 20 * sps + fr - 1) / fr) * fr : dl_in.base;
      u.dl_out.clear(u.start);
      u.ul_in.clear(u.start);
      std::printf("UE%d active from global sample %llu (t=%.2fs)\n", i, (unsigned long long)u.start,
                  double(u.start) / cfg.srate);
    }
    if (items[1].revents & ZMQ_POLLIN) {
      char d[16];
      if (zmq_recv(gnb_rx, d, sizeof(d), ZMQ_DONTWAIT) >= 0) {
        gnb_rx_pending = true;
        if (gnb_first_t < 0) gnb_first_t = tnow;
      }
    }

    // --- UE liveness
    for (int i = 0; i < UE_N; ++i) {
      ue_ctx& u = ues[i];
      // idle = UE không gửi yêu cầu mới dù không có yêu cầu nào đang chờ (UE đã thoát) hoặc tồn đọng quá lớn
      // UE còn sống nếu: còn gửi yêu cầu DL, hoặc còn trả lời yêu cầu UL, hoặc broker đang tạm ngừng hỏi UL (UE bị chặn ở tx)
      bool stale = !u.rx_pending && tnow - u.last_req_t > UE_IDLE_S && u.tx_outstanding && tnow - u.tx_sent_t > UE_IDLE_S;
      if (u.active && (stale || u.dl_out.size() > UE_MAX_Q)) {
        std::printf("UE%d inactive (idle %.1fs, backlog %zu)\n", i, tnow - u.last_req_t, u.dl_out.size());
        u.active = false;
        u.rx_pending = false;
        u.ul_started = false;
        u.tx_outstanding = false; // REQ_RELAXED: được gửi yêu cầu mới khi UE kết nối lại
        u.dl_out.clear(0);
        u.ul_in.clear(0);
      }
    }

    // --- process DL: apply per-UE beam gain + noise
    if (dl_in.size() > 0) {
      size_t    n   = dl_in.size();
      const cf* x   = dl_in.data();
      uint64_t  g0  = dl_in.base;
      // auto reference power: EMA of per-slot power over slots that look "loaded" (>= 50% of running max)
      size_t pos = 0;
      while (pos < n) {
        uint64_t g      = g0 + pos;
        uint32_t sl     = slot_of(g, cfg.dl_offset);
        size_t   to_end = static_cast<size_t>(sps - (static_cast<uint64_t>(static_cast<int64_t>(g) + cfg.dl_offset) % sps));
        size_t   m      = std::min(n - pos, to_end);
        for (auto& uu : ues)
          if (uu.active && g < uu.start) m = std::min<size_t>(m, uu.start - g);
        // power for calibration / auto reference
        double p = 0;
        for (size_t k = 0; k < m; ++k) p += std::norm(x[pos + k]);
        if (slot_cur != sl) {
          if (slot_cur != UINT64_MAX) {
            double ps = slot_acc / double(sps);
            if (calib && calib_left > 0) {
              float rec[2] = {static_cast<float>(slot_cur), static_cast<float>(ps)};
              std::fwrite(rec, sizeof(rec), 1, calib);
              if (--calib_left == 0) {
                std::fclose(calib);
                calib = nullptr;
                std::printf("calibration file written\n");
              }
            }
            if (ref_auto && ps > 0) {
              if (ps > ref_ema * 2) ref_ema = ps; // jump up quickly
              else if (ps > ref_ema * 0.5) ref_ema = 0.995 * ref_ema + 0.005 * ps;
              ref_power = ref_ema;
            }
          }
          slot_cur = sl;
          slot_acc = 0;
        }
        slot_acc += p;

        int b = beam_for(bdl, sl, last_dl_beam, st_hit_dl, st_miss_dl, tnow);
        st_beam_hist[0][b] += m;
        float nsig = static_cast<float>(std::sqrt(std::max(ref_power, 1e-12) / std::pow(10.0, cfg.snr_ref / 10.0)));
        size_t noff = rng_off() % (NT - m - 1);
        for (int i = 0; i < UE_N; ++i) {
          ue_ctx& u = ues[i];
          if (!u.active || g < u.start) continue;
          float s_db = snr_of(i, b);
          float a    = static_cast<float>(std::pow(10.0, (s_db - cfg.snr_ref) / 20.0));
          tmp.resize(m);
          size_t no = (noff + 7919 * (i + 1)) % (NT - m - 1);
          for (size_t k = 0; k < m; ++k) tmp[k] = a * x[pos + k] + nsig * noise[no + k];
          u.dl_out.push(tmp.data(), m);
          u.dl_bytes += m * sizeof(cf);
        }
        pos += m;
        st_dl += m;
      }
      dl_in.pop(n);
    }

    // --- serve UEs DL
    for (auto& u : ues) {
      if (u.active && u.rx_pending && u.dl_out.size() > 0) {
        size_t m = std::min(u.dl_out.size(), MAXCHUNK);
        if (zmq_send(u.rep_rx, u.dl_out.data(), m * sizeof(cf), ZMQ_DONTWAIT) < 0) {
          std::printf("UE DL reply failed: %s\n", zmq_strerror(zmq_errno()));
          continue; // giữ dữ liệu và thử lại ở vòng sau
        }
        u.dl_out.pop(m);
        u.rx_pending = false;
      }
    }

    // --- request more DL from gNB if any active UE runs low (or nobody listens: free-run)
    {
      bool need = true;
      bool any  = false;
      for (auto& u : ues)
        if (u.active) {
          any = true;
          if (u.dl_out.size() >= LOW_WATER) need = false;
        }
      for (auto& u : ues)
        if (u.active && u.dl_out.size() < LOW_WATER) need = true;
      if (!any) need = !cfg.wait_ue && (dl_in.base < ul_g + sps * 50); // without UEs, keep DL close to UL
      if (need && (!gnb_tx_out || tnow - gnb_tx_sent_t > 1.0)) {
        char d = 0;
        if (zmq_send(gnb_tx, &d, 1, ZMQ_DONTWAIT) >= 0) {
          gnb_tx_out    = true;
          gnb_tx_sent_t = tnow;
        }
      }
    }
    // --- request UL from active UEs
    for (auto& u : ues) {
      if (u.active && u.ul_in.size() < LOW_WATER * 2 && !u.tx_outstanding) {
        char d = 0;
        if (zmq_send(u.req_tx, &d, 1, ZMQ_DONTWAIT) >= 0) {
          u.tx_outstanding = true;
          u.tx_sent_t      = tnow;
        } else {
          static double last_err = 0;
          if (tnow - last_err > 1.0) {
            std::printf("UE tx request failed: %s\n", zmq_strerror(zmq_errno()));
            last_err = tnow;
          }
        }
      }
    }

    // --- mix UL for gNB
    bool any_active = false;
    for (auto& u : ues) any_active |= u.active;
    if ((gnb_rx_pending || gnb_ul_out.size() < LOW_WATER) && (any_active || !cfg.wait_ue || ul_g > 0)) {
      // how many UL samples can be produced from ul_g
      // bỏ mẫu UL của UE thuộc quá khứ (thời điểm gNB đã nhận rồi, vd. đoạn 0 đệm khi UE mới bắt đầu phát)
      for (auto& u : ues)
        if (u.active && u.ul_in.base < ul_g) u.ul_in.pop(std::min<uint64_t>(ul_g - u.ul_in.base, u.ul_in.size()));
      // UL không bao giờ được đi trước DL đã nhận từ gNB: gNB phát DL sớm hơn UL ~1 ms, UE chỉ có thể trả mẫu UL
      // cho thời điểm t sau khi nhận DL tới t. Nếu UL chạy trước (vì UE chưa vào) thì lúc UE vào sẽ deadlock.


      // Nếu gNB đứng >0.3 s không phát DL (số slot UL cần để phát DL ngẫu nhiên theo lần chạy), nới dần lead mỗi 50 ms
      // thêm 1 slot cho tới khi DL chảy lại. Các ràng buộc lockstep theo từng UE (lim_u) bên dưới vẫn giữ nguyên.
      if (last_dl_t < 0) last_dl_t = tnow;
      double lead_eff = cfg.lead_slots;
      if (tnow - last_dl_t > 0.3) lead_eff += (tnow - last_dl_t - 0.3) / 0.05;
      uint64_t limit = dl_in.base + static_cast<uint64_t>(lead_eff * double(sps)); // gNB cần UL dẫn trước khi khởi động
      for (auto& u : ues) {
        if (!u.active) continue;
        // srsUE chỉ trả lời yêu cầu UL sau khi bắt đầu phát (PRACH đầu tiên); trước đó UE đóng góp 0 và không được
        // chặn gNB (gNB cần mẫu UL đi trước DL). Khi UE đã phát, luồng UL của nó đi trước luồng thu ~4 ms nên chờ
        // đúng mẫu (lockstep như nối thẳng). Tuỳ chọn --ul-margin N: không chờ quá vị trí DL đã giao cho UE + N slot.
        if (!u.ul_started && cfg.ul_margin_slots < 0) continue;
        // UE chưa nhận DL nào (dl_out.base còn ở mốc bắt đầu) thì khối UL nó trả về chỉ là đệm 0 -> không chờ nó.
        // Nếu UE khởi động cùng lúc gNB, nó trả khối UL đầu ngay (ul_started=true) trong khi gNB cần UL đi trước
        // nhiều slot mới phát DL đầu tiên -> chờ UE sẽ deadlock (UE chờ DL, gNB chờ UL).
        if (u.dl_out.base <= u.start && cfg.ul_margin_slots < 0) continue;
        // UE chậm: đã nhận hết DL (dl_out rỗng, đang chờ DL mới) mà vẫn chưa trả khối UL đã hỏi > 2 s (ngưỡng 0.1 s làm hệ bò ở 0.05x thời gian thực vì lọt cả độ trễ tạm thời) thì UL của nó bị
        // coi là trễ: gNB chờ UL, UL chờ UE, UE chờ DL, DL chờ gNB (bắt được trên máy Ben khi 2 UE cùng tải). Bỏ qua ràng buộc
        // của UE này; mẫu UL nó trả về sau cho thời điểm đã qua sẽ bị loại (đúng mốc thời gian, chỉ mất mẫu trễ).
        if (cfg.ul_relax_s > 0 && u.rx_pending && u.dl_out.size() == 0 && u.tx_outstanding &&
            tnow - u.tx_sent_t > cfg.ul_relax_s) {
          static double last_w = 0;
          if (tnow - last_w > 2.0) {
            std::printf("UL của UE bị trễ quá --ul-relax (ul_g=%llu): bỏ ràng buộc UE đó\n", (unsigned long long)ul_g);
            last_w = tnow;
          }
          continue;
        }
        uint64_t avail_end = u.ul_in.base + u.ul_in.size();
        uint64_t lim_u     = std::max(avail_end, u.start);
        if (cfg.ul_margin_slots >= 0)
          lim_u = std::max(lim_u, u.dl_out.base + static_cast<uint64_t>(cfg.ul_margin_slots * double(sps)));
        limit = std::min(limit, lim_u);
      }
      if (limit > ul_g) {
        size_t n = static_cast<size_t>(std::min<uint64_t>(limit - ul_g, MAXCHUNK));
        tmp.assign(n, cf(0, 0));
        size_t pos = 0;
        while (pos < n) {
          uint64_t g      = ul_g + pos;
          uint32_t sl     = slot_of(g, cfg.ul_offset);
          size_t   to_end = static_cast<size_t>(sps - (static_cast<uint64_t>(static_cast<int64_t>(g) + cfg.ul_offset) % sps));
          size_t   m      = std::min(n - pos, to_end);
          int      b      = beam_for(bul, sl, last_ul_beam, st_hit_ul, st_miss_ul, tnow);
          st_beam_hist[1][b] += m;
          for (int i = 0; i < UE_N; ++i) {
            ue_ctx& u = ues[i];
            if (!u.active) continue;
            float s_db = std::min<float>(snr_of(i, b), static_cast<float>(cfg.ul_snr_cap));
            // Chuẩn hoá: UE phát ở thang biên độ riêng (tx_gain 50 dB) -> đưa về cùng công suất tham chiếu với DL
            // của gNB, rồi mới áp SNR của beam. Nhờ vậy SNR UL = snr_i(b) khi UE phát đầy tải.
            double nrm = u.ul_ref > 1e-12 ? std::sqrt(std::max(ref_power, 1e-12) / u.ul_ref) : 0.0;
            if (getenv("CB_UL_RAW")) nrm = 1.0;
            float a    = static_cast<float>(std::pow(10.0, (s_db - cfg.snr_ref) / 20.0) * nrm);
            for (size_t k = 0; k < m; ++k) {
              uint64_t gk = g + k;
              if (gk < u.ul_in.base) continue;
              uint64_t idx = gk - u.ul_in.base;
              if (idx < u.ul_in.size()) tmp[pos + k] += a * u.ul_in.data()[idx];
            }
          }
          float  nsig = static_cast<float>(std::sqrt(std::max(ref_power, 1e-12) / std::pow(10.0, cfg.snr_ref / 10.0)));
          if (getenv("CB_UL_RAW")) nsig = 0;
          size_t no   = rng_off() % (NT - m - 1);
          for (size_t k = 0; k < m; ++k) tmp[pos + k] += nsig * noise[no + k];
          pos += m;
        }
        ul_g += n;
        for (auto& u : ues)
          if (u.active && u.ul_in.base < ul_g) u.ul_in.pop(std::min<uint64_t>(ul_g - u.ul_in.base, u.ul_in.size()));
        gnb_ul_out.push(tmp.data(), n);
        st_ul += n;
      }
    }
    if (gnb_rx_pending && gnb_ul_out.size() > 0) {
      size_t m = std::min(gnb_ul_out.size(), MAXCHUNK);
      if (zmq_send(gnb_rx, gnb_ul_out.data(), m * sizeof(cf), ZMQ_DONTWAIT) < 0) {
        static double last_e = 0;
        if (tnow - last_e > 1.0) {
          std::printf("gNB UL reply failed: %s\n", zmq_strerror(zmq_errno()));
          last_e = tnow;
        }
      } else {
        gnb_ul_out.pop(m);
        gnb_rx_pending = false;
      }
    }

    // --- stats
    if (tnow - st_t0 >= 1.0) {
      double dt = tnow - st_t0;
      char   js[2048];
      int    w  = std::snprintf(js, sizeof(js),
                          "{\"type\":\"broker\",\"t\":%.3f,\"rt_factor_dl\":%.3f,\"rt_factor_ul\":%.3f,"
                          "\"beam_hit_dl\":%llu,\"beam_miss_dl\":%llu,\"beam_hit_ul\":%llu,\"beam_miss_ul\":%llu,"
                          "\"ref_power\":%.3e,\"ues\":[",
                          std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count(),
                          st_dl / dt / cfg.srate, st_ul / dt / cfg.srate, (unsigned long long)st_hit_dl,
                          (unsigned long long)st_miss_dl, (unsigned long long)st_hit_ul,
                          (unsigned long long)st_miss_ul, ref_power);
      for (int i = 0; i < UE_N; ++i)
        w += std::snprintf(js + w, sizeof(js) - w, "%s{\"i\":%d,\"active\":%s,\"dl_q\":%zu,\"ul_q\":%zu}",
                           i ? "," : "", i, ues[i].active ? "true" : "false", ues[i].dl_out.size(),
                           ues[i].ul_in.size());
      w += std::snprintf(js + w, sizeof(js) - w,
                         "],\"dbg\":{\"dl_base\":%llu,\"ul_g\":%llu,\"gnb_tx_out\":%d,\"gnb_rx_pend\":%d,"
                         "\"ul_out\":%zu,\"u0_ulref\":%.3e,\"u0_start\":%llu,\"u0_ulbase\":%llu,\"u0_rxp\":%d,\"u0_txo\":%d}",
                         (unsigned long long)dl_in.base, (unsigned long long)ul_g, (int)gnb_tx_out, (int)gnb_rx_pending,
                         gnb_ul_out.size(), ues[0].ul_ref, (unsigned long long)ues[0].start, (unsigned long long)ues[0].ul_in.base,
                         (int)ues[0].rx_pending, (int)ues[0].tx_outstanding);
      // chẩn đoán đứng (deadlock lockstep): trạng thái từng UE
      w += std::snprintf(js + w, sizeof(js) - w, ",\"ue_dbg\":[");
      for (int i = 0; i < UE_N; ++i) {
        const ue_ctx& u = ues[i];
        w += std::snprintf(js + w, sizeof(js) - w,
                           "%s{\"a\":%d,\"st\":%llu,\"dlb\":%llu,\"dlq\":%zu,\"ulb\":%llu,\"ulq\":%zu,\"rxp\":%d,\"txo\":%d,\"ulref\":%.3e}",
                           i ? "," : "", (int)u.active, (unsigned long long)u.start, (unsigned long long)u.dl_out.base,
                           u.dl_out.size(), (unsigned long long)u.ul_in.base, u.ul_in.size(), (int)u.rx_pending,
                           (int)u.tx_outstanding, u.ul_ref);
      }
      w += std::snprintf(js + w, sizeof(js) - w, "]");
      w += std::snprintf(js + w, sizeof(js) - w, ",\"beam_share_dl\":[");
      uint64_t tot = 0;
      for (int b = 0; b <= NB; ++b) tot += st_beam_hist[0][b];
      for (int b = 0; b <= NB; ++b)
        w += std::snprintf(js + w, sizeof(js) - w, "%s%.3f", b ? "," : "",
                           tot ? double(st_beam_hist[0][b]) / tot : 0.0);
      w += std::snprintf(js + w, sizeof(js) - w, "]}");
      std::puts(js);
      std::fflush(stdout);
      if (stats_on) ::sendto(ctl, js, w, 0, reinterpret_cast<sockaddr*>(&stats_dst), sizeof(stats_dst));
      st_dl = st_ul = st_hit_dl = st_miss_dl = st_hit_ul = st_miss_ul = 0;
      std::memset(st_beam_hist, 0, sizeof(st_beam_hist));
      st_t0 = tnow;
    }
  }
}
