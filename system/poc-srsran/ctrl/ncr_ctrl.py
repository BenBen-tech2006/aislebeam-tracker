#!/usr/bin/env python3
"""AisleBeam PoC (W3): bộ điều khiển beam kiểu NCR Rel-18 cho gNB srsRAN chạy qua ZMQ.

Luồng dữ liệu
  gNB (vá scheduler) --UDP "ABS1" mỗi slot: danh sách rnti được cấp PDSCH/PUSCH--> ncr_ctrl
  srsUE (ue_runner.py) --UDP "ABUE" JSON: ue, rnti, ip--> ncr_ctrl
  ncr_ctrl --UDP "ABBM" lịch beam (slot, dir, beam, rnti)--> chanbroker  (+ các MCU nút, W2)
  ncr_ctrl --UDP "ABSN" bảng SNR[ue][beam] 10 Hz--> chanbroker
  ncr_ctrl --MQTT wh1/ran/{node}/ue, wh1/node/{node}/status (schema tạm, chờ W0)

Chế độ beam (--mode, đổi lúc chạy được qua UDP lệnh "ABCM <mode>"):
  sync    : mỗi slot, beam = beam tốt nhất của UE được cấp phát trong slot đó (NCR đồng bộ gNB).
  nosync  : beam đổi theo chu kỳ --nosync-period (mặc định 100 ms), quay vòng giữa các UE,
            mô phỏng cách điều khiển qua MQTT đã bỏ ở v7.
  fixed   : một beam cố định --fixed-beam.
"""
import argparse, json, math, os, queue, socket, struct, sys, threading, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
NB = 8


# ---------------------------------------------------------------- channel model
class BeamMaps:
    """SINR (dB) theo vị trí và beam, từ data/beam_maps_v7.npz (tools/export_beam_maps.py)."""

    def __init__(self, path, node):
        d = np.load(path, allow_pickle=False)
        self.xs, self.ys = d['xs'], d['ys']
        pw = d['pw_dbm'][node].astype(np.float32)                 # (8, Ny, Nx)
        intf = d['intf_dbm'].astype(np.float32)
        nf = float(d['noise_dbm'])
        i_n = 10 * np.log10(10 ** (intf / 10) + 10 ** (nf / 10))
        self.sinr = pw - i_n[None]                                  # (8, Ny, Nx)
        self.aisle = d['aisle']
        self.meta = json.loads(str(d['meta']))
        self.node_x = self.meta['nodes_x'][node]

    def at(self, x, y):
        ix = int(np.clip(round((x - self.xs[0]) / 0.5), 0, len(self.xs) - 1))
        iy = int(np.clip(round((y - self.ys[0]) / 0.5), 0, len(self.ys) - 1))
        return self.sinr[:, iy, ix].copy()


class Mover:
    """Di chuyển UE theo danh sách điểm (m), lặp vòng, tốc độ m/s."""

    def __init__(self, path, speed):
        self.p = np.array(path, float)
        self.speed = speed
        seg = np.linalg.norm(np.diff(np.vstack([self.p, self.p[:1]]), axis=0), axis=1)
        self.seg = seg
        self.L = seg.sum()

    def pos(self, t):
        if self.L == 0 or self.speed == 0:
            return tuple(self.p[0])
        s = (t * self.speed) % self.L
        for i, l in enumerate(self.seg):
            if s <= l:
                a, b = self.p[i], self.p[(i + 1) % len(self.p)]
                return tuple(a + (b - a) * (s / l if l else 0))
            s -= l
        return tuple(self.p[0])


# ---------------------------------------------------------------- packets
def parse_abs1(pkt):
    if len(pkt) < 24 or pkt[:4] != b'ABS1':
        return None
    cnt, sfn, slot, mu, cell, ndl, nul, _, tns = struct.unpack_from('<IHBBBBBBQ', pkt, 4)
    ents = []
    off = 24
    for _ in range(ndl + nul):
        if off + 8 > len(pkt):
            break
        rnti, d, mcs, tbs = struct.unpack_from('<HBBI', pkt, off)
        ents.append((rnti, d, mcs, tbs))
        off += 8
    return dict(count=cnt, sfn=sfn, slot=slot, mu=mu, cell=cell, t_ns=tns, ents=ents)


def make_abbm(node, ents):
    """W0-tạm: 'ABBM' u8 ver=1, u8 node, u16 n, n x {u32 slot_count, u8 dir, u8 beam, u16 rnti}."""
    return b'ABBM' + struct.pack('<BBH', 1, node, len(ents)) + b''.join(
        struct.pack('<IBBH', s, d, b, r) for s, d, b, r in ents)


def make_absn(snr):  # snr: (n_ue, 8)
    n_ue = snr.shape[0]
    return b'ABSN' + struct.pack('<BB', n_ue, NB) + snr.astype('<f4').tobytes()


# ---------------------------------------------------------------- controller
class Ctrl:
    def __init__(self, a):
        self.a = a
        self.maps = BeamMaps(a.maps, a.node_index)
        sc = json.load(open(a.scenario))
        self.ues = sc['ues'][:a.n_ue]
        self.n = len(self.ues)
        self.movers = [Mover(u['path'], u.get('speed', 0.0)) for u in self.ues]
        self.mode = a.mode
        self.rnti2ue = {}
        self.ue_info = [dict(rnti=None, ip=None, attached=False) for _ in range(self.n)]
        self.snr = np.full((self.n, NB), a.default_snr, np.float32)
        self.best = np.zeros(self.n, int)
        self.pos = [(0.0, 0.0)] * self.n
        self.lock = threading.Lock()
        self.t0 = time.time()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(('0.0.0.0', a.listen_port))
        self.out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.broker = (a.broker_host, a.broker_port)
        self.mcus = [(h.split(':')[0], int(h.split(':')[1])) for h in a.mcu] if a.mcu else []
        # stats (reset every report)
        self.st = self._new_stats()
        self.metrics_q = queue.Queue()
        self.gnb_ue_metrics = {}   # rnti -> dict from gNB JSON metrics
        self.mqtt = None
        self.last_rr = (0.0, 0)

    def _new_stats(self):
        return dict(pkts=0, empty=0, lat=[], dl_bytes=np.zeros(self.n), ul_bytes=np.zeros(self.n),
                    dl_slots=np.zeros(self.n), ul_slots=np.zeros(self.n), beam_ok=np.zeros(self.n),
                    beam_slots=np.zeros(self.n), unknown=0, snr_used=[[] for _ in range(self.n)],
                    last_count=None, gaps=0)

    # ---- position + SNR update (10 Hz)
    def update_channel(self):
        t = time.time() - self.t0
        with self.lock:
            for i, m in enumerate(self.movers):
                x, y = m.pos(t)
                self.pos[i] = (x, y)
                s = self.maps.at(x, y)
                s = np.clip(s + self.a.snr_offset, -10, self.a.snr_cap)
                self.snr[i] = s
                self.best[i] = int(np.argmax(s))
            pkt = make_absn(self.snr)
        self.out.sendto(pkt, self.broker)

    def beam_for_slot(self, count, ue):
        """Beam của slot theo chế độ hiện tại. ue: chỉ số UE được cấp phát (hoặc None)."""
        if self.mode == 'fixed':
            return self.a.fixed_beam
        if self.mode == 'nosync':
            now = time.time()
            t_last, k = self.last_rr
            if now - t_last >= self.a.nosync_period:
                act = [i for i in range(self.n) if self.ue_info[i]['attached']] or list(range(self.n))
                k = act[(act.index(k) + 1) % len(act)] if k in act else act[0]
                self.last_rr = (now, k)
            return int(self.best[self.last_rr[1]])
        return None if ue is None else int(self.best[ue])  # None -> slot quảng bá, broker dùng SWEEP

    def handle_sched(self, p):
        st = self.st
        st['pkts'] += 1
        if st['last_count'] is not None:
            gap = (p['count'] - st['last_count']) % (10240 << p['mu'])
            if gap > 1:
                st['gaps'] += gap - 1
        st['last_count'] = p['count']
        ents = []
        seen = {0: False, 1: False}
        for rnti, d, mcs, tbs in p['ents']:
            ue = self.rnti2ue.get(rnti)
            if ue is None:
                st['unknown'] += 1
            else:
                if d == 0:
                    st['dl_bytes'][ue] += tbs; st['dl_slots'][ue] += 1
                else:
                    st['ul_bytes'][ue] += tbs; st['ul_slots'][ue] += 1
            if seen[d] or (d == 1 and not self.a.ul_beam):
                continue          # 1 beam / hướng / slot: UE đầu tiên quyết định; UL mặc định = SWEEP
            b = self.beam_for_slot(p['count'], ue)
            if b is None:
                continue
            seen[d] = True
            ents.append((p['count'], d, b, rnti))
            if ue is not None:
                st['beam_slots'][ue] += 1
                st['beam_ok'][ue] += (b == self.best[ue])
                st['snr_used'][ue].append(float(self.snr[ue][b]))
        if not p['ents']:
            st['empty'] += 1
        if ents:
            pkt = make_abbm(self.a.node, ents)
            self.out.sendto(pkt, self.broker)
            for m in self.mcus:
                self.out.sendto(pkt, m)
        st['lat'].append(time.time_ns() - p['t_ns'])

    def handle_ue(self, msg):
        i = int(msg.get('ue', -1))
        if not 0 <= i < self.n:
            return
        info = self.ue_info[i]
        if 'rnti' in msg:
            for r, u in list(self.rnti2ue.items()):
                if u == i:
                    del self.rnti2ue[r]
            r = int(msg['rnti'], 0) if isinstance(msg['rnti'], str) else int(msg['rnti'])
            self.rnti2ue[r] = i
            info['rnti'] = r
            print(f'UE{i} rnti=0x{r:04x}', flush=True)
        if 'ip' in msg:
            info['ip'] = msg['ip']; info['attached'] = True
            print(f'UE{i} attached ip={msg["ip"]}', flush=True)
        if msg.get('event') == 'detached':
            info['attached'] = False

    def handle_cmd(self, txt):
        parts = txt.split()
        if len(parts) >= 2 and parts[1] in ('sync', 'nosync', 'fixed'):
            self.mode = parts[1]
            if len(parts) >= 3:
                self.a.fixed_beam = int(parts[2]) % NB
            print('mode ->', self.mode, flush=True)

    # ---- report (1 Hz)
    def report(self):
        st, self.st = self.st, self._new_stats()
        now = time.time()
        lat = np.array(st['lat']) / 1e6 if st['lat'] else np.array([0.0])
        node_status = dict(node=self.a.node_name, ts=round(now, 3), mode=self.mode,
                           sched_pkts_per_s=st['pkts'], sched_gap_slots=st['gaps'],
                           sched_lat_ms_p50=round(float(np.percentile(lat, 50)), 3),
                           sched_lat_ms_p99=round(float(np.percentile(lat, 99)), 3),
                           unknown_rnti_grants=st['unknown'])
        ues = []
        for i in range(self.n):
            info = self.ue_info[i]
            u = self.ues[i]
            g = self.gnb_ue_metrics.get(info['rnti'], {}) if info['rnti'] is not None else {}
            ues.append(dict(
                node=self.a.node_name, ts=round(now, 3), ue=i, agv_id=u.get('agv_id'), imsi=u.get('imsi'),
                rnti=info['rnti'], ip=info['ip'], attached=info['attached'],
                pos=[round(self.pos[i][0], 2), round(self.pos[i][1], 2)],
                best_beam=int(self.best[i]), sinr_best_db=round(float(self.snr[i].max()), 1),
                sinr_used_db=round(float(np.mean(st['snr_used'][i])), 1) if st['snr_used'][i] else None,
                beam_match=round(float(st['beam_ok'][i] / st['beam_slots'][i]), 3) if st['beam_slots'][i] else None,
                dl_mbps=round(st['dl_bytes'][i] * 8 / 1e6, 2), ul_mbps=round(st['ul_bytes'][i] * 8 / 1e6, 2),
                dl_slots=int(st['dl_slots'][i]), ul_slots=int(st['ul_slots'][i]),
                cqi=g.get('cqi'), dl_mcs=g.get('dl_mcs'), ul_mcs=g.get('ul_mcs'),
                pusch_snr_db=g.get('pusch_snr_db'), dl_bler=g.get('dl_bler'), ul_bler=g.get('ul_bler')))
        line = dict(status=node_status, ues=ues)
        print(json.dumps(line, ensure_ascii=False), flush=True)
        if self.a.log_jsonl:
            with open(self.a.log_jsonl, 'a') as f:
                f.write(json.dumps(line) + '\n')
        if self.mqtt:
            try:
                self.mqtt.publish(f'wh1/node/{self.a.node_name}/status', json.dumps(node_status), qos=0)
                for u in ues:
                    self.mqtt.publish(f'wh1/ran/{self.a.node_name}/ue', json.dumps(u), qos=0)
            except Exception as e:  # noqa: BLE001
                print('mqtt publish error', e, flush=True)

    # ---- gNB JSON metrics via remote control websocket (optional)
    def gnb_metrics_thread(self):
        try:
            from websockets.sync.client import connect
        except ImportError:
            print('websockets chưa cài: bỏ qua metrics gNB', flush=True)
            return
        url = self.a.gnb_ws
        while True:
            try:
                with connect(url, open_timeout=5) as ws:
                    ws.send(json.dumps({'cmd': 'metrics_subscribe'}))
                    print('gNB metrics: subscribed', url, flush=True)
                    for raw in ws:
                        self._ingest_gnb_metrics(json.loads(raw))
            except Exception as e:  # noqa: BLE001
                time.sleep(3)

    def _ingest_gnb_metrics(self, m):
        cells = m.get('cells') or (m.get('du', {}).get('du_high', {}).get('mac', {}).get('dl', [])) or []
        for c in cells:
            for u in c.get('ue_list', []):
                u = u.get('ue_container', u)
                r = u.get('rnti')
                if r is None:
                    continue
                self.gnb_ue_metrics[int(r)] = dict(
                    cqi=u.get('cqi'), dl_mcs=u.get('dl_mcs'), ul_mcs=u.get('ul_mcs'),
                    pusch_snr_db=u.get('pusch_snr_db'),
                    dl_bler=(u.get('dl_nof_nok', 0) / max(1, u.get('dl_nof_ok', 0) + u.get('dl_nof_nok', 0))),
                    ul_bler=(u.get('ul_nof_nok', 0) / max(1, u.get('ul_nof_ok', 0) + u.get('ul_nof_nok', 0))))

    def run(self):
        if self.a.mqtt:
            try:
                import paho.mqtt.client as mqtt
                h, p = self.a.mqtt.split(':')
                try:
                    cl = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f'ncr-{self.a.node_name}')
                except AttributeError:  # paho-mqtt 1.x
                    cl = mqtt.Client(client_id=f'ncr-{self.a.node_name}')
                cl.connect_async(h, int(p)); cl.loop_start()
                self.mqtt = cl
            except Exception as e:  # noqa: BLE001
                print('MQTT không dùng được:', e, flush=True)
        if self.a.gnb_ws:
            threading.Thread(target=self.gnb_metrics_thread, daemon=True).start()
        print(f'ncr_ctrl: node {self.a.node_name} (x={self.maps.node_x} m), {self.n} UE, mode={self.mode}', flush=True)
        t_ch = t_rep = 0.0
        self.sock.settimeout(0.01)
        while True:
            now = time.time()
            if now - t_ch >= 0.1:
                self.update_channel(); t_ch = now
            if now - t_rep >= 1.0:
                if t_rep:
                    self.report()
                t_rep = now
            try:
                pkt, _ = self.sock.recvfrom(65536)
            except socket.timeout:
                continue
            if pkt[:4] == b'ABS1':
                p = parse_abs1(pkt)
                if p:
                    self.handle_sched(p)
            elif pkt[:4] == b'ABUE':
                try:
                    self.handle_ue(json.loads(pkt[4:]))
                except ValueError:
                    pass
            elif pkt[:4] == b'ABCM':
                self.handle_cmd(pkt.decode(errors='ignore'))
            elif pkt[:1] == b'{':
                pass  # broker stats JSON (bỏ qua, chỉ log ở broker)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--maps', default=os.path.join(HERE, '..', 'data', 'beam_maps_v7.npz'))
    ap.add_argument('--scenario', default=os.path.join(HERE, '..', 'configs', 'scenario_4ue.json'))
    ap.add_argument('--n-ue', type=int, default=4)
    ap.add_argument('--node-index', type=int, default=1, help='0/1/2 = nút x=11.35/29.35/47.35 m')
    ap.add_argument('--node', type=int, default=2, help='id nút trong gói lịch beam')
    ap.add_argument('--node-name', default='N2')
    ap.add_argument('--listen-port', type=int, default=5500)
    ap.add_argument('--broker-host', default='127.0.0.1')
    ap.add_argument('--broker-port', type=int, default=5600)
    ap.add_argument('--mcu', action='append', help='ip:port MCU nhận lịch beam (W2), lặp được')
    ap.add_argument('--mode', choices=['sync', 'nosync', 'fixed'], default='sync')
    ap.add_argument('--nosync-period', type=float, default=0.1)
    ap.add_argument('--ul-beam', action='store_true',
                    help='mô phỏng cả beam UL theo PUSCH (mặc định UL = beam tốt nhất mỗi UE, xem README)')
    ap.add_argument('--fixed-beam', type=int, default=0)
    ap.add_argument('--default-snr', type=float, default=25.0)
    ap.add_argument('--snr-offset', type=float, default=0.0, help='cộng thêm vào SINR bản đồ (dB)')
    ap.add_argument('--snr-cap', type=float, default=30.0, help='trần SNR (= snr_ref của broker)')
    ap.add_argument('--mqtt', default=os.environ.get('MQTT', ''), help='host:port, rỗng = tắt')
    ap.add_argument('--gnb-ws', default=os.environ.get('GNB_WS', ''), help='ws://gnb:8001 (remote_control)')
    ap.add_argument('--log-jsonl', default='')
    Ctrl(ap.parse_args()).run()


if __name__ == '__main__':
    main()
