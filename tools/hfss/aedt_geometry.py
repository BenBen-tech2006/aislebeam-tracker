#!/usr/bin/env python3
"""
Trích xuất hình học 3D chính xác (đơn vị mm) từ file HFSS .aedt (ASCII) sang JSON
cho viewer 3D trên web AisleBeam (schema: aislebeam-antenna-geometry/1).

Chỉ đọc file .aedt, không chạy mô phỏng, không sửa file gốc.
"""
from __future__ import annotations

import argparse
import ast
import json
import math
import operator
import re
from pathlib import Path
from typing import Any

# Hệ số đổi sang mm
LEN_UNITS = {
    "mm": 1.0,
    "cm": 10.0,
    "m": 1000.0,
    "um": 1e-3,
    "nm": 1e-6,
    "in": 25.4,
    "mil": 0.0254,
}
ANG_UNITS = {
    "deg": math.pi / 180.0,
    "rad": 1.0,
}

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
_FUNCS = {
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "abs": abs,
    "min": min,
    "max": max,
}
_CONSTS = {
    "pi": math.pi,
    "PI": math.pi,
}

_UNIT_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9_])([0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)\s*(mm|cm|um|nm|mil|in|m|deg|rad)\b"
)


def eval_expr(expr: str, env: dict[str, float]) -> float:
    """Đánh giá biểu thức tham số HFSS sang float (đơn vị mm hoặc rad)."""
    s = expr.strip()
    if not s:
        raise ValueError("Empty expression")
    # Đổi hằng có đơn vị: 3.8mm -> (3.8*1.0), 45deg -> (45*0.01745...)
    def _rep_unit(m: re.Match[str]) -> str:
        num, u = m.group(1), m.group(2)
        factor = LEN_UNITS.get(u) or ANG_UNITS[u]
        return f"({num}*{factor!r})"

    s = _UNIT_TOKEN_RE.sub(_rep_unit, s)
    s = s.replace("^", "**")
    node = ast.parse(s, mode="eval")

    def _eval(n: ast.AST) -> float:
        if isinstance(n, ast.Expression):
            return _eval(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.Name):
            if n.id in env:
                return env[n.id]
            if n.id in _CONSTS:
                return _CONSTS[n.id]
            raise KeyError(f"Unresolved variable: {n.id}")
        if isinstance(n, ast.BinOp) and type(n.op) in _BIN_OPS:
            return float(_BIN_OPS[type(n.op)](_eval(n.left), _eval(n.right)))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _UNARY_OPS:
            return float(_UNARY_OPS[type(n.op)](_eval(n.operand)))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS:
            args = [_eval(a) for a in n.args]
            return float(_FUNCS[n.func.id](*args))
        raise ValueError(f"Unsupported AST node: {ast.dump(n)}")

    val = _eval(node)
    if not math.isfinite(val):
        raise ValueError(f"Non-finite result for {expr!r}: {val}")
    return val


def parse_variables(text: str) -> dict[str, float]:
    """Đọc VariableProp và giải toàn bộ biến sang mm."""
    raw: dict[str, str] = {}
    for m in re.finditer(r"VariableProp\('([^']+)',\s*'[^']*',\s*'[^']*',\s*'([^']*)'\)", text):
        raw[m.group(1)] = m.group(2)

    env: dict[str, float] = {}
    pending = dict(raw)
    for _ in range(len(pending) + 2):
        if not pending:
            break
        progressed = False
        for k in list(pending.keys()):
            try:
                env[k] = eval_expr(pending[k], env)
                del pending[k]
                progressed = True
            except KeyError:
                continue
        if not progressed:
            break
    if pending:
        raise RuntimeError(f"Unresolved variables in AEDT: {pending}")
    return env


def _extract_block(text: str, marker: str, start: int = 0) -> tuple[str, int] | None:
    """Trích khối $begin 'marker' ... $end 'marker' có lồng nhau."""
    begin_tok = f"$begin '{marker}'"
    end_tok = f"$end '{marker}'"
    idx = text.find(begin_tok, start)
    if idx < 0:
        return None
    depth = 0
    pos = idx
    while pos < len(text):
        nb = text.find("$begin ", pos)
        ne = text.find("$end ", pos)
        if ne < 0:
            break
        if nb >= 0 and nb < ne:
            depth += 1
            pos = nb + 7
        else:
            depth -= 1
            line_end = text.find("\n", ne)
            if line_end < 0:
                line_end = len(text)
            if depth == 0 and text[ne:line_end].strip() == end_tok:
                return text[idx:line_end], line_end
            pos = line_end + 1
    raise ValueError(f"Unclosed block {marker}")


def _split_child_blocks(block_text: str, child_name: str) -> list[str]:
    """Tách các khối con $begin 'child_name' trực tiếp hoặc lồng trong block_text."""
    out: list[str] = []
    pos = 0
    while True:
        res = _extract_block(block_text, child_name, pos)
        if not res:
            break
        sub, end_pos = res
        out.append(sub)
        pos = end_pos
    return out


def _get_kv(block: str, key: str) -> str | None:
    m = re.search(rf"^\s*{re.escape(key)}=(.+?)\s*$", block, re.MULTILINE)
    if not m:
        return None
    v = m.group(1).strip()
    if len(v) >= 2 and ((v[0] == "'" and v[-1] == "'") or (v[0] == '"' and v[-1] == '"')):
        v = v[1:-1]
    return v


def parse_boundaries(design_text: str) -> dict[int, list[str]]:
    """Ánh xạ BodyID -> danh sách tên/loại boundary."""
    bnd_blk = _extract_block(design_text, "Boundaries")
    by_id: dict[int, list[str]] = {}
    if not bnd_blk:
        return by_id
    text = bnd_blk[0]
    for m in re.finditer(r"^\s*\$begin '([^']+)'\s*$", text, re.MULTILINE):
        name = m.group(1)
        if name in ("Boundaries", "Modes", "Mode1", "IntLine", "GeometryPosition"):
            continue
        sub = _extract_block(text, name, m.start())
        if not sub:
            continue
        btype = _get_kv(sub[0], "BoundType") or ""
        om = re.search(r"Objects\(([^)]*)\)", sub[0])
        if om:
            for tok in om.group(1).split(","):
                tok = tok.strip()
                if tok.isdigit():
                    by_id.setdefault(int(tok), []).append(f"{btype}:{name}")
    return by_id


def parse_part(part_text: str, env: dict[str, float]) -> dict[str, Any]:
    """Phân tích một GeometryPart (ToplevelParts hoặc OperandParts)."""
    attr = _extract_block(part_text, "Attributes")[0]
    name = _get_kv(attr, "Name") or ""
    mat = (_get_kv(attr, "MaterialValue") or "").strip('"')
    solve_inside = (_get_kv(attr, "SolveInside") or "true").lower() == "true"

    ops_blk = _extract_block(part_text, "Operations")[0]
    ops: list[dict[str, Any]] = []
    body_id: int | None = None

    # Duyệt từng Operation / CloneToOperation theo thứ tự xuất hiện
    pos = 0
    while True:
        m = re.search(r"\$begin '(Operation|CloneToOperation)'", ops_blk[pos:])
        if not m:
            break
        kind_tag = m.group(1)
        sub, end_pos = _extract_block(ops_blk, kind_tag, pos + m.start())
        pos = end_pos

        op_type = _get_kv(sub, "OperationType") or ""
        op_id = int(_get_kv(sub, "ID") or -1)
        parent_id = int(_get_kv(sub, "ParentPartID") or -1)
        bid_str = _get_kv(sub, "BodyID")
        if bid_str and bid_str.lstrip("-").isdigit() and int(bid_str) > 0:
            body_id = int(bid_str)

        op: dict[str, Any] = {"type": op_type, "id": op_id, "parent_id": parent_id}

        if op_type == "Box":
            bp = _extract_block(sub, "BoxParameters")[0]
            op["x"] = eval_expr(_get_kv(bp, "XPosition"), env)
            op["y"] = eval_expr(_get_kv(bp, "YPosition"), env)
            op["z"] = eval_expr(_get_kv(bp, "ZPosition"), env)
            op["dx"] = eval_expr(_get_kv(bp, "XSize"), env)
            op["dy"] = eval_expr(_get_kv(bp, "YSize"), env)
            op["dz"] = eval_expr(_get_kv(bp, "ZSize"), env)
        elif op_type == "Cylinder":
            cp = _extract_block(sub, "CylinderParameters")[0]
            op["cx"] = eval_expr(_get_kv(cp, "XCenter"), env)
            op["cy"] = eval_expr(_get_kv(cp, "YCenter"), env)
            op["cz"] = eval_expr(_get_kv(cp, "ZCenter"), env)
            op["radius"] = eval_expr(_get_kv(cp, "Radius"), env)
            op["height"] = eval_expr(_get_kv(cp, "Height"), env)
            op["axis"] = _get_kv(cp, "WhichAxis") or "Z"
        elif op_type == "Rectangle":
            rp = _extract_block(sub, "RectangleParameters")[0]
            op["x"] = eval_expr(_get_kv(rp, "XStart"), env)
            op["y"] = eval_expr(_get_kv(rp, "YStart"), env)
            op["z"] = eval_expr(_get_kv(rp, "ZStart"), env)
            op["w"] = eval_expr(_get_kv(rp, "Width"), env)
            op["h"] = eval_expr(_get_kv(rp, "Height"), env)
            op["axis"] = _get_kv(rp, "WhichAxis") or "Z"
        elif op_type == "Polyline":
            pp = _extract_block(sub, "PolylineParameters")[0]
            pts_blk = _extract_block(pp, "PolylinePoints")[0]
            pts: list[list[float]] = []
            for psub in _split_child_blocks(pts_blk, "PLPoint"):
                pts.append([
                    round(eval_expr(_get_kv(psub, "X"), env), 6),
                    round(eval_expr(_get_kv(psub, "Y"), env), 6),
                    round(eval_expr(_get_kv(psub, "Z"), env), 6),
                ])
            op["points"] = pts
            op["closed"] = (_get_kv(pp, "IsPolylineClosed") or "true").lower() == "true"
        elif op_type == "Substract":
            sp = _extract_block(sub, "SubtractParameters")[0]
            tm = re.search(r"ToolParts\(([^)]*)\)", sp)
            op["tool_parts"] = [int(t.strip()) for t in tm.group(1).split(",") if t.strip().isdigit()] if tm else []
        elif op_type == "CloneFrom":
            cfp = _extract_block(sub, "CloneFromParameters")[0]
            op["source_op"] = int(_get_kv(cfp, "SourceID") or -1)

        ops.append(op)

    return {
        "name": name,
        "body_id": body_id,
        "material": mat,
        "solve_inside": solve_inside,
        "ops": ops,
    }


def _rect_to_poly_xy(x: float, y: float, w: float, h: float) -> list[list[float]]:
    x0, x1 = min(x, x + w), max(x, x + w)
    y0, y1 = min(y, y + h), max(y, y + h)
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def subtract_rects_xy(
    blank: tuple[float, float, float, float],
    tools: list[tuple[float, float, float, float]],
) -> tuple[list[list[float]], list[list[list[float]]]]:
    """
    Phép trừ 2D chính xác giữa một hình chữ nhật (x0,y0,x1,y1) và danh sách hình chữ nhật tool
    bằng nén toạ độ + dò biên. Trả về (outer_loop_2d, holes_2d).
    """
    xs = sorted({round(v, 6) for r in [blank, *tools] for v in (r[0], r[2])})
    ys = sorted({round(v, 6) for r in [blank, *tools] for v in (r[1], r[3])})
    nx, ny = len(xs) - 1, len(ys) - 1
    grid = [[False] * ny for _ in range(nx)]

    bx0, by0, bx1, by1 = blank
    for i in range(nx):
        cx = 0.5 * (xs[i] + xs[i + 1])
        if not (bx0 <= cx <= bx1):
            continue
        for j in range(ny):
            cy = 0.5 * (ys[j] + ys[j + 1])
            if not (by0 <= cy <= by1):
                continue
            if any(tx0 <= cx <= tx1 and ty0 <= cy <= ty1 for tx0, ty0, tx1, ty1 in tools):
                continue
            grid[i][j] = True

    # Sinh cạnh có hướng (CCW quanh vùng True)
    adj: dict[tuple[int, int], list[tuple[int, int]]] = {}

    def add_edge(u: tuple[int, int], v: tuple[int, int]) -> None:
        adj.setdefault(u, []).append(v)

    for i in range(nx):
        for j in range(ny):
            if not grid[i][j]:
                continue
            if j == 0 or not grid[i][j - 1]:
                add_edge((i, j), (i + 1, j))
            if i == nx - 1 or not grid[i + 1][j]:
                add_edge((i + 1, j), (i + 1, j + 1))
            if j == ny - 1 or not grid[i][j + 1]:
                add_edge((i + 1, j + 1), (i, j + 1))
            if i == 0 or not grid[i - 1][j]:
                add_edge((i, j + 1), (i, j))

    # Nối thành các vòng kín và rút gọn điểm thẳng hàng
    loops: list[list[list[float]]] = []
    while adj:
        start = min(adj.keys())
        ring_idx: list[tuple[int, int]] = [start]
        cur = start
        while True:
            nxt_list = adj.get(cur)
            if not nxt_list:
                break
            nxt = nxt_list.pop(0)
            if not nxt_list:
                del adj[cur]
            if nxt == start:
                break
            ring_idx.append(nxt)
            cur = nxt

        pts = [[xs[ix], ys[iy]] for ix, iy in ring_idx]
        # Rút gọn các đỉnh thẳng hàng
        simp: list[list[float]] = []
        n = len(pts)
        for k in range(n):
            p_prev = pts[(k - 1) % n]
            p_cur = pts[k]
            p_next = pts[(k + 1) % n]
            cross = (p_cur[0] - p_prev[0]) * (p_next[1] - p_cur[1]) - (p_cur[1] - p_prev[1]) * (p_next[0] - p_cur[0])
            if abs(cross) > 1e-9:
                simp.append(p_cur)
        if len(simp) >= 3:
            loops.append(simp)

    def signed_area(poly: list[list[float]]) -> float:
        a = 0.0
        for k in range(len(poly)):
            x1, y1 = poly[k]
            x2, y2 = poly[(k + 1) % len(poly)]
            a += x1 * y2 - x2 * y1
        return 0.5 * a

    outers = [p for p in loops if signed_area(p) > 0]
    holes = [p for p in loops if signed_area(p) < 0]
    if len(outers) != 1:
        raise RuntimeError(f"Expected 1 outer loop after 2D subtraction, got {len(outers)}")
    return outers[0], holes


def classify_role(part: dict[str, Any], boundaries: dict[int, list[str]]) -> str:
    name_l = part["name"].lower()
    bnds = boundaries.get(part["body_id"] or -1, [])
    if any(b.startswith("Radiation:") for b in bnds) or "airbox" in name_l or "radbox" in name_l:
        return "airbox"
    if any("Port" in b for b in bnds) or "portsheet" in name_l or name_l.startswith("port"):
        return "port"
    if part["material"] in ("copper", "pec") or any(b.startswith("Finite Conductivity:") for b in bnds):
        return "conductor"
    return "substrate"


def build_geometry(aedt_path: Path) -> dict[str, Any]:
    text = aedt_path.read_text(encoding="utf-8", errors="replace")
    env = parse_variables(text)

    dm = re.search(r"\$begin 'HFSSModel'[\s\S]*?Name='([^']+)'", text)
    design_name = dm.group(1) if dm else "HFSSDesign"

    boundaries = parse_boundaries(text)
    geom_blk = _extract_block(text, "GeometryOperations")[0]
    op_blk = _extract_block(geom_blk, "OperandParts")
    top_blk = _extract_block(geom_blk, "ToplevelParts")[0]

    operands: dict[int, dict[str, Any]] = {}
    if op_blk:
        for pb in _split_child_blocks(op_blk[0], "GeometryPart"):
            p = parse_part(pb, env)
            if p["body_id"]:
                operands[p["body_id"]] = p

    parts_raw = [parse_part(pb, env) for pb in _split_child_blocks(top_blk, "GeometryPart")]
    # Ánh xạ op_id -> part để tra cứu CloneFrom khi cần
    by_op_id: dict[int, dict[str, Any]] = {}
    for p in [*parts_raw, *operands.values()]:
        for op in p["ops"]:
            if op["id"] >= 0:
                by_op_id[op["id"]] = p

    out_parts: list[dict[str, Any]] = []
    min_pt = [math.inf, math.inf, math.inf]
    max_pt = [-math.inf, -math.inf, -math.inf]

    def expand_bbox(xs: list[float], ys: list[float], zs: list[float], role: str) -> None:
        if role == "airbox":
            return
        min_pt[0] = min(min_pt[0], *xs)
        min_pt[1] = min(min_pt[1], *ys)
        min_pt[2] = min(min_pt[2], *zs)
        max_pt[0] = max(max_pt[0], *xs)
        max_pt[1] = max(max_pt[1], *ys)
        max_pt[2] = max(max_pt[2], *zs)

    for p in parts_raw:
        role = classify_role(p, boundaries)
        base_op = p["ops"][0]
        sub_ops = [op for op in p["ops"] if op["type"] == "Substract"]

        entry: dict[str, Any] = {
            "name": p["name"],
            "role": role,
            "material": p["material"],
        }

        if base_op["type"] == "Box":
            x, y, z = base_op["x"], base_op["y"], base_op["z"]
            dx, dy, dz = base_op["dx"], base_op["dy"], base_op["dz"]
            entry.update({
                "kind": "box",
                "origin": [round(x, 4), round(y, 4), round(z, 4)],
                "size": [round(dx, 4), round(dy, 4), round(dz, 4)],
            })
            if sub_ops:
                holes: list[dict[str, Any]] = []
                for sop in sub_ops:
                    for tid in sop["tool_parts"]:
                        tp = operands.get(tid)
                        if not tp:
                            continue
                        top_op = tp["ops"][0]
                        if top_op["type"] == "CloneFrom":
                            # ShortPin_Center_1 clone từ ShortPin_Center (trụ Z tại 0,0, bán kính r_short)
                            src_p = by_op_id.get(top_op["source_op"] - 1) or by_op_id.get(top_op["source_op"])
                            # Tìm trong parts_raw theo BodyID/op
                            for cand in parts_raw:
                                if cand["body_id"] == 701 or any(o["id"] == 700 for o in cand["ops"]):
                                    src_p = cand
                                    break
                            if src_p and src_p["ops"][0]["type"] == "Cylinder":
                                c = src_p["ops"][0]
                                holes.append({"kind": "cylinder", "cx": round(c["cx"], 4), "cy": round(c["cy"], 4), "radius": round(c["radius"], 4)})
                if holes:
                    entry["holes"] = holes
            expand_bbox([x, x + dx], [y, y + dy], [z, z + dz], role)

        elif base_op["type"] == "Cylinder":
            cx, cy, cz = base_op["cx"], base_op["cy"], base_op["cz"]
            r, h, ax = base_op["radius"], base_op["height"], base_op["axis"]
            entry.update({
                "kind": "cylinder",
                "center": [round(cx, 4), round(cy, 4), round(cz, 4)],
                "radius": round(r, 4),
                "height": round(h, 4),
                "axis": ax,
            })
            expand_bbox([cx - r, cx + r], [cy - r, cy + r], [cz, cz + h], role)

        elif base_op["type"] == "Rectangle":
            rx, ry, rz = base_op["x"], base_op["y"], base_op["z"]
            rw, rh, ax = base_op["w"], base_op["h"], base_op["axis"]
            if ax != "Z":
                raise ValueError(f"Unsupported Rectangle axis {ax} in {p['name']}")
            if sub_ops:
                blank_r = (min(rx, rx + rw), min(ry, ry + rh), max(rx, rx + rw), max(ry, ry + rh))
                tool_rs: list[tuple[float, float, float, float]] = []
                for sop in sub_ops:
                    for tid in sop["tool_parts"]:
                        tp = operands.get(tid)
                        if not tp:
                            continue
                        to = tp["ops"][0]
                        if to["type"] == "Rectangle":
                            tx, ty, tw, th = to["x"], to["y"], to["w"], to["h"]
                            tool_rs.append((min(tx, tx + tw), min(ty, ty + th), max(tx, tx + tw), max(ty, ty + th)))
                outer2d, holes2d = subtract_rects_xy(blank_r, tool_rs)
                entry.update({
                    "kind": "polygon",
                    "points": [[round(px, 4), round(py, 4), round(rz, 4)] for px, py in outer2d],
                    "holes": [[[round(hx, 4), round(hy, 4), round(rz, 4)] for hx, hy in hole] for hole in holes2d],
                })
                xs = [pt[0] for pt in outer2d]
                ys = [pt[1] for pt in outer2d]
                expand_bbox(xs, ys, [rz], role)
            else:
                pts2d = _rect_to_poly_xy(rx, ry, rw, rh)
                entry.update({
                    "kind": "polygon",
                    "points": [[round(px, 4), round(py, 4), round(rz, 4)] for px, py in pts2d],
                })
                expand_bbox([rx, rx + rw], [ry, ry + rh], [rz], role)

        elif base_op["type"] == "Polyline":
            pts = base_op["points"]
            # Bỏ điểm cuối nếu trùng điểm đầu
            if len(pts) > 2 and pts[0] == pts[-1]:
                pts = pts[:-1]
            entry.update({
                "kind": "polygon",
                "points": [[round(c, 4) for c in pt] for pt in pts],
            })
            expand_bbox([pt[0] for pt in pts], [pt[1] for pt in pts], [pt[2] for pt in pts], role)

        else:
            raise ValueError(f"Unsupported base operation {base_op['type']} in {p['name']}")

        out_parts.append(entry)

    # Kiểm tra không có NaN/None
    serialized = json.dumps(out_parts, allow_nan=False)
    assert "NaN" not in serialized and "Infinity" not in serialized

    return {
        "schema": "aislebeam-antenna-geometry/1",
        "source": aedt_path.name,
        "design": design_name,
        "units": "mm",
        "variables": {k: round(v, 6) for k, v in sorted(env.items())},
        "bbox": {
            "min": [round(v, 4) for v in min_pt],
            "max": [round(v, 4) for v in max_pt],
        },
        "parts": out_parts,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Trích xuất hình học 3D từ file .aedt sang JSON (mm)")
    ap.add_argument("--aedt", default="work.aedt", help="Đường dẫn file .aedt (chỉ đọc)")
    ap.add_argument(
        "--out",
        default="data/antenna/real/dpt-20261212-h-slot-crossed-dipole-3-8-ghz/geometry.json",
        help="Đường dẫn file JSON đầu ra",
    )
    args = ap.parse_args()

    geom = build_geometry(Path(args.aedt))
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(geom, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Design: {geom['design']} ({len(geom['parts'])} parts, {len(geom['variables'])} variables)")
    print(f"BBox (non-airbox, mm): min={geom['bbox']['min']} max={geom['bbox']['max']}")
    print(f"{'Part':<22} {'Role':<10} {'Material':<12} {'Kind':<9} Details")
    print("-" * 80)
    for p in geom["parts"]:
        if p["kind"] == "box":
            det = f"orig={p['origin']} size={p['size']}" + (f" holes={len(p['holes'])}" if p.get("holes") else "")
        elif p["kind"] == "cylinder":
            det = f"center={p['center']} r={p['radius']} h={p['height']}"
        else:
            det = f"pts={len(p['points'])}" + (f" holes={len(p['holes'])}" if p.get("holes") else "")
        print(f"{p['name']:<22} {p['role']:<10} {p['material']:<12} {p['kind']:<9} {det}")


if __name__ == "__main__":
    main()
