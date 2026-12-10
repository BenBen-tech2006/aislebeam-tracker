"""API REST lịch sử + xuất CSV của backend MEC (W5).

Chạy: uvicorn mec.api:app --host 0.0.0.0 --port 8080
Tài liệu tương tác: http://<mec>:8080/docs
"""
from __future__ import annotations

import csv
import io
import os
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

PG_DSN = os.environ.get("PG_DSN", "postgresql://mec:mec@localhost:5432/mec")
MAX_ROWS = 200_000

pool = ConnectionPool(PG_DSN, min_size=1, max_size=8, open=False, kwargs={"row_factory": dict_row})
app = FastAPI(title="AisleBeam MEC API", version="1.0",
              description="Lịch sử dữ liệu AGV đã ghép (fused 1 s), KPI, cảnh báo, xuất CSV. Hợp đồng v1 ở system/contracts/.")
# dashboard (GitHub Pages hoặc file mở local) gọi trực tiếp
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])


@app.on_event("startup")
def _open():
    pool.open(wait=False)


@app.on_event("shutdown")
def _close():
    pool.close()


def iso(d: datetime | None) -> str | None:
    if d is None:
        return None
    d = d.astimezone(timezone.utc)
    return d.strftime("%Y-%m-%dT%H:%M:%S.") + f"{d.microsecond // 1000:03d}Z"


def _range(frm: datetime | None, to: datetime | None, minutes: float | None) -> tuple[datetime, datetime]:
    now = datetime.now(timezone.utc)
    to = to or now
    if frm is None:
        frm = to - timedelta(minutes=minutes if minutes is not None else 10)
    if frm.tzinfo is None:
        frm = frm.replace(tzinfo=timezone.utc)
    if to.tzinfo is None:
        to = to.replace(tzinfo=timezone.utc)
    if to <= frm:
        raise HTTPException(400, "to phải sau from")
    return frm, to


def q(sql: str, args: tuple | dict = ()) -> list[dict]:
    with pool.connection() as c:
        return c.execute(sql, args).fetchall()


def _num(v):
    return None if v is None else round(float(v), 3)


def fused_row(r: dict) -> dict:
    """Dòng fused_1s → bản tin đúng schema agv-fused (age_ms là độ cũ lúc ghi)."""
    pos = {"x": _num(r["x"]), "y": _num(r["y"])}
    if r["hd"] is not None:
        pos["hd"] = _num(r["hd"]) % 360
    if r["v"] is not None:
        pos["v"] = _num(r["v"])
    f = {
        "v": 1, "t": iso(r["t"]), "agv": r["agv"], "state": r["state"], "pos": pos,
        "batt": {"pct": _num(r["batt_pct"])} if r["batt_pct"] is not None else None,
        "task": r["task"], "imsi": r["imsi"], "rnti": r["rnti"], "node": r["node"],
        "beam_idx": r["beam_idx"], "beam_deg": _num(r["beam_deg"]),
        "rsrp": _num(r["rsrp"]), "rsrq": _num(r["rsrq"]), "sinr": _num(r["sinr"]),
        "cqi": r["cqi"], "mcs": r["mcs"], "bler": _num(r["bler"]),
        "dl_mbps": _num(r["dl_mbps"]), "ul_mbps": _num(r["ul_mbps"]),
        "rtt_ms": {"p50": _num(r["rtt_p50"]), "p99": _num(r["rtt_p99"])} if r["rtt_p99"] is not None else None,
        "alarms": list(r["alarms"] or []),
        "age_ms": {"agent": r["age_agent_ms"], "ran": r["age_ran_ms"], "node": r["age_node_ms"]},
    }
    if r["sim"]:
        f["sim"] = True
    return f


@app.get("/health")
def health():
    r = q("SELECT now() AS db_now, (SELECT max(t) FROM fused_1s) AS last_fused, (SELECT max(t) FROM telemetry_raw) AS last_telemetry")[0]
    return {"ok": True, "db_now": iso(r["db_now"]), "last_fused": iso(r["last_fused"]), "last_telemetry": iso(r["last_telemetry"])}


@app.get("/api/agvs", summary="Bản fused mới nhất của mỗi xe (trong 60 s gần nhất)")
def agvs(site: str = "wh1"):
    rows = q("""SELECT DISTINCT ON (agv) * FROM fused_1s
                WHERE site = %s AND t > now() - interval '60 seconds' ORDER BY agv, t DESC""", (site,))
    return [fused_row(r) for r in rows]


@app.get("/api/agv/{agv}/history", summary="Chuỗi fused 1 s của một xe")
def agv_history(agv: str, site: str = "wh1", frm: datetime | None = Query(None, alias="from"), to: datetime | None = None,
                minutes: float | None = Query(None, gt=0, le=60 * 24 * 30)):
    a, b = _range(frm, to, minutes)
    rows = q("SELECT * FROM fused_1s WHERE site=%s AND agv=%s AND t>=%s AND t<%s ORDER BY t LIMIT %s",
             (site, agv, a, b, MAX_ROWS))
    return [fused_row(r) for r in rows]


@app.get("/api/replay", summary="Mọi xe theo từng giây, để dashboard phát lại (mặc định 10 phút gần nhất)")
def replay(site: str = "wh1", frm: datetime | None = Query(None, alias="from"), to: datetime | None = None,
           minutes: float | None = Query(None, gt=0, le=120)):
    a, b = _range(frm, to, minutes)
    rows = q("SELECT * FROM fused_1s WHERE site=%s AND t>=%s AND t<%s ORDER BY t, agv LIMIT %s", (site, a, b, MAX_ROWS))
    frames: list[dict] = []
    for r in rows:
        t = iso(r["t"])
        if not frames or frames[-1]["t"] != t:
            frames.append({"t": t, "agvs": []})
        frames[-1]["agvs"].append(fused_row(r))
    return {"site": site, "from": iso(a), "to": iso(b), "frames": frames}


@app.get("/api/kpi", summary="Chuỗi KPI 1 s")
def kpi(site: str = "wh1", frm: datetime | None = Query(None, alias="from"), to: datetime | None = None,
        minutes: float | None = Query(None, gt=0, le=60 * 24 * 30)):
    a, b = _range(frm, to, minutes)
    rows = q("SELECT * FROM kpi_1s WHERE site=%s AND t>=%s AND t<%s ORDER BY t LIMIT %s", (site, a, b, MAX_ROWS))
    out = []
    for r in rows:
        k = {"v": 1, "t": iso(r["t"]), "win_s": r["win_s"], "agv_total": r["agv_total"], "agv_online": r["agv_online"],
             "agv_pass": r["agv_pass"], "dl_p5_mbps": _num(r["dl_p5_mbps"]), "sinr_p5_db": _num(r["sinr_p5_db"]),
             "rtt_p99_ms": _num(r["rtt_p99_ms"]), "alarms_active": r["alarms_active"]}
        if r["sim"]:
            k["sim"] = True
        out.append(k)
    return out


@app.get("/api/alarms", summary="Cảnh báo; active=1 chỉ lấy cái đang bật")
def alarms(site: str | None = None, active: int = 0, limit: int = Query(200, ge=1, le=5000),
           frm: datetime | None = Query(None, alias="from"), to: datetime | None = None):
    where, args = [], []
    if site:
        where.append("site=%s"); args.append(site)  # noqa: E702
    if active:
        where.append("cleared_t IS NULL")
    if frm:
        where.append("raised_t>=%s"); args.append(frm)  # noqa: E702
    if to:
        where.append("raised_t<%s"); args.append(to)  # noqa: E702
    sql = "SELECT * FROM alarms" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY raised_t DESC LIMIT %s"
    rows = q(sql, (*args, limit))
    return [{"id": r["id"], "site": r["site"], "type": r["type"], "severity": r["severity"],
             "target": {"kind": r["target_kind"], "id": r["target_id"]}, "raised_t": iso(r["raised_t"]),
             "cleared_t": iso(r["cleared_t"]), "value": _num(r["value"]), "clear_value": _num(r["clear_value"]),
             "threshold": _num(r["threshold"]), "msg": r["msg"],
             "pos": {"x": _num(r["x"]), "y": _num(r["y"])} if r["x"] is not None else None, "sim": r["sim"]} for r in rows]


@app.get("/api/stats", summary="Sức khoẻ ingest (mỗi 10 s) và số dòng trong DB")
def stats(minutes: float = Query(10, gt=0, le=1440)):
    rows = q("SELECT * FROM ingest_stats WHERE t > now() - %s * interval '1 minute' ORDER BY t", (minutes,))
    return [{**r, "t": iso(r["t"])} for r in rows]


EXPORT_TABLES = {"fused": "fused_1s", "telemetry": "telemetry_raw", "ran": "ran_ue_raw", "node": "node_status_raw",
                 "kpi": "kpi_1s", "state": "agv_state_log"}


@app.get("/api/export.csv", summary="Xuất CSV (fused 1 s 30 ngày; telemetry/ran/node thô 24 h)")
def export_csv(kind: Literal["fused", "telemetry", "ran", "node", "kpi", "state"] = "fused", site: str = "wh1",
               agv: str | None = None, frm: datetime | None = Query(None, alias="from"), to: datetime | None = None,
               minutes: float | None = Query(None, gt=0, le=60 * 24 * 30)):
    a, b = _range(frm, to, minutes)
    table = EXPORT_TABLES[kind]
    where, args = ["site=%s", "t>=%s", "t<%s"], [site, a, b]
    if agv and kind in ("fused", "telemetry", "ran", "state"):
        where.append("agv=%s"); args.append(agv)  # noqa: E702
    sql = f"SELECT * FROM {table} WHERE {' AND '.join(where)} ORDER BY t LIMIT {MAX_ROWS * 5}"

    def gen():
        with pool.connection() as c, c.cursor(name="exp") as cur:
            cur.execute(sql, args)
            buf = io.StringIO()
            w = csv.writer(buf)
            header = False
            while True:
                rows = cur.fetchmany(2000)
                if not rows:
                    break
                for r in rows:
                    if not header:
                        w.writerow(r.keys()); header = True  # noqa: E702
                    w.writerow([iso(v) if isinstance(v, datetime) else ("|".join(map(str, v)) if isinstance(v, list) else v)
                                for v in r.values()])
                yield buf.getvalue()
                buf.seek(0); buf.truncate()  # noqa: E702

    name = f"aislebeam_{kind}_{site}{'_' + agv if agv else ''}_{a:%Y%m%dT%H%M%S}.csv"
    return StreamingResponse(gen(), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{name}"'})
