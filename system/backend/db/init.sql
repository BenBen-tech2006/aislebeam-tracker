-- AisleBeam MEC (W5): lược đồ TimescaleDB.
-- Thô (telemetry/ran/node/state): giữ 24 h. Gộp 1 s (fused_1s, kpi_1s): giữ 30 ngày, nén sau 1 ngày.
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- ---------- thô, 24 h ----------
CREATE TABLE IF NOT EXISTS telemetry_raw (
  t        timestamptz NOT NULL,      -- thời điểm đo (trường t)
  rx       timestamptz NOT NULL,      -- lúc ingest nhận
  site     text        NOT NULL,
  agv      text        NOT NULL,
  seq      bigint      NOT NULL,
  x real, y real, hd real, v real,
  batt_pct real, task text,
  rsrp real, rsrq real, sinr real, pci int, ssb_idx int,
  rtt_p50 real, rtt_p99 real, rtt_loss real,
  sim boolean NOT NULL DEFAULT false
);
SELECT create_hypertable('telemetry_raw', 't', chunk_time_interval => interval '1 hour', if_not_exists => true);
CREATE INDEX IF NOT EXISTS telemetry_raw_agv_t ON telemetry_raw (site, agv, t DESC);

CREATE TABLE IF NOT EXISTS ran_ue_raw (
  t timestamptz NOT NULL, site text NOT NULL, cell text NOT NULL,
  rnti int NOT NULL, imsi text, agv text, node text, beam_idx smallint,
  slot_share real, cqi smallint, mcs_dl smallint, mcs_ul smallint,
  bler_dl real, bler_ul real, dl_mbps real, ul_mbps real, pusch_snr real,
  sim boolean NOT NULL DEFAULT false
);
SELECT create_hypertable('ran_ue_raw', 't', chunk_time_interval => interval '1 hour', if_not_exists => true);
CREATE INDEX IF NOT EXISTS ran_ue_raw_agv_t ON ran_ue_raw (site, agv, t DESC);

CREATE TABLE IF NOT EXISTS node_status_raw (
  t timestamptz NOT NULL, site text NOT NULL, node text NOT NULL,
  mode text, sync text, beam_cur smallint, beam_share real[],
  switches_1s int, sched_rx_1s int, sched_late_1s int, sched_miss_1s int, sched_miss_total bigint,
  temp_c real, sim boolean NOT NULL DEFAULT false
);
SELECT create_hypertable('node_status_raw', 't', chunk_time_interval => interval '1 hour', if_not_exists => true);

CREATE TABLE IF NOT EXISTS agv_state_log (
  t timestamptz NOT NULL, site text NOT NULL, agv text NOT NULL,
  state text NOT NULL, task text, err_code text, err_msg text, lwt boolean NOT NULL DEFAULT false,
  sim boolean NOT NULL DEFAULT false
);
SELECT create_hypertable('agv_state_log', 't', chunk_time_interval => interval '1 day', if_not_exists => true);

-- ---------- gộp 1 s, 30 ngày ----------
-- Một dòng = một bản fused (mỗi xe mỗi giây). API dựng lại đúng định dạng agv-fused từ các cột này.
CREATE TABLE IF NOT EXISTS fused_1s (
  t timestamptz NOT NULL, site text NOT NULL, agv text NOT NULL,
  state text NOT NULL, x real NOT NULL, y real NOT NULL, hd real, v real,
  batt_pct real, task text, imsi text, rnti int, node text, beam_idx smallint, beam_deg real,
  rsrp real, rsrq real, sinr real, cqi smallint, mcs smallint, bler real,
  dl_mbps real, ul_mbps real, rtt_p50 real, rtt_p99 real,
  alarms text[] NOT NULL DEFAULT '{}',
  age_agent_ms int, age_ran_ms int, age_node_ms int,
  sim boolean NOT NULL DEFAULT false
);
SELECT create_hypertable('fused_1s', 't', chunk_time_interval => interval '1 day', if_not_exists => true);
CREATE INDEX IF NOT EXISTS fused_1s_agv_t ON fused_1s (site, agv, t DESC);

CREATE TABLE IF NOT EXISTS kpi_1s (
  t timestamptz NOT NULL, site text NOT NULL, win_s real NOT NULL,
  agv_total int, agv_online int, agv_pass int,
  dl_p5_mbps real, sinr_p5_db real, rtt_p99_ms real, alarms_active int,
  sim boolean NOT NULL DEFAULT false
);
SELECT create_hypertable('kpi_1s', 't', chunk_time_interval => interval '1 day', if_not_exists => true);

-- ---------- cảnh báo: giữ hết ----------
CREATE TABLE IF NOT EXISTS alarms (
  id text PRIMARY KEY, site text NOT NULL, type text NOT NULL, severity text NOT NULL,
  target_kind text NOT NULL, target_id text NOT NULL,
  raised_t timestamptz NOT NULL, cleared_t timestamptz,
  value real, clear_value real, threshold real, msg text, x real, y real,
  sim boolean NOT NULL DEFAULT false
);
CREATE INDEX IF NOT EXISTS alarms_active ON alarms (site) WHERE cleared_t IS NULL;
CREATE INDEX IF NOT EXISTS alarms_raised ON alarms (raised_t DESC);

-- ---------- sức khoẻ ingest, mỗi 10 s ----------
CREATE TABLE IF NOT EXISTS ingest_stats (
  t timestamptz NOT NULL, rx_total bigint, rx_telemetry bigint, rx_invalid bigint,
  seq_gaps bigint, seq_lost bigint, rows_written bigint, queue_max int, fused_pub bigint,
  fuse_lag_p99_ms real
);
SELECT create_hypertable('ingest_stats', 't', chunk_time_interval => interval '1 day', if_not_exists => true);

-- ---------- lưu giữ & nén ----------
SELECT add_retention_policy('telemetry_raw',   interval '24 hours', if_not_exists => true);
SELECT add_retention_policy('ran_ue_raw',      interval '24 hours', if_not_exists => true);
SELECT add_retention_policy('node_status_raw', interval '24 hours', if_not_exists => true);
SELECT add_retention_policy('agv_state_log',   interval '30 days',  if_not_exists => true);
SELECT add_retention_policy('fused_1s',        interval '30 days',  if_not_exists => true);
SELECT add_retention_policy('kpi_1s',          interval '30 days',  if_not_exists => true);
SELECT add_retention_policy('ingest_stats',    interval '30 days',  if_not_exists => true);

ALTER TABLE fused_1s SET (timescaledb.compress, timescaledb.compress_segmentby = 'site, agv', timescaledb.compress_orderby = 't DESC');
SELECT add_compression_policy('fused_1s', interval '1 day', if_not_exists => true);
ALTER TABLE kpi_1s SET (timescaledb.compress, timescaledb.compress_segmentby = 'site', timescaledb.compress_orderby = 't DESC');
SELECT add_compression_policy('kpi_1s', interval '1 day', if_not_exists => true);
