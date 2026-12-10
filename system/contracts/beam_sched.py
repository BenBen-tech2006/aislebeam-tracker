#!/usr/bin/env python3
"""Mã hoá/giải mã gói UDP lịch beam gNB → MCU (contract v1). Khớp beam_sched.h.

    from beam_sched import pack, unpack
    pkt = pack(node=2, seq=7, entries=[{"sfn": 10, "slot": 4, "beam": 5, "rnti": 0x4601}])
    d = unpack(pkt)   # dict theo schemas/beam-schedule.schema.json
"""
from __future__ import annotations

import struct

MAGIC = 0xAB5A
VERSION = 1
UDP_PORT = 50050
SLOTS_PER_FRAME = 20
ABS_SLOT_MOD = 1024 * SLOTS_PER_FRAME
MAX_ENTRIES = 32
BEAM_KEEP, BEAM_IDLE = 0xFE, 0xFF
_HDR = struct.Struct("<HBBHBB")
_ENT = struct.Struct("<HBBH")
assert _HDR.size == 8 and _ENT.size == 6


def abs_slot(sfn: int, slot: int) -> int:
    return sfn * SLOTS_PER_FRAME + slot


def from_abs(a: int) -> tuple[int, int]:
    a %= ABS_SLOT_MOD
    return a // SLOTS_PER_FRAME, a % SLOTS_PER_FRAME


def pack(node: int, seq: int, entries: list[dict]) -> bytes:
    if not 1 <= len(entries) <= MAX_ENTRIES:
        raise ValueError("entries phải có 1..32 mục")
    if not 1 <= node <= 99:
        raise ValueError("node 1..99")
    out = bytearray(_HDR.pack(MAGIC, VERSION, node, seq & 0xFFFF, len(entries), 0))
    for e in entries:
        b = e["beam"]
        if not (0 <= b <= 7 or b in (BEAM_KEEP, BEAM_IDLE)):
            raise ValueError(f"beam {b} không hợp lệ")
        if not (0 <= e["sfn"] <= 1023 and 0 <= e["slot"] < SLOTS_PER_FRAME):
            raise ValueError(f"sfn/slot ngoài phạm vi: {e}")
        out += _ENT.pack(e["sfn"], e["slot"], b, e.get("rnti", 0))
    return bytes(out)


def unpack(buf: bytes) -> dict:
    if len(buf) < _HDR.size:
        raise ValueError("gói ngắn hơn header")
    magic, ver, node, seq, count, _flags = _HDR.unpack_from(buf)
    if magic != MAGIC or ver != VERSION:
        raise ValueError(f"magic/ver sai: {magic:#06x}/{ver}")
    if not 1 <= count <= MAX_ENTRIES or len(buf) != _HDR.size + count * _ENT.size:
        raise ValueError("count không khớp độ dài gói")
    ents = []
    for i in range(count):
        sfn, slot, beam, rnti = _ENT.unpack_from(buf, _HDR.size + i * _ENT.size)
        ents.append({"sfn": sfn, "slot": slot, "beam": beam, "rnti": rnti})
    return {"ver": ver, "node": node, "seq": seq, "entries": ents}


if __name__ == "__main__":
    p = pack(2, 7, [{"sfn": 1023, "slot": 19, "beam": 5, "rnti": 0x4601},
                    {"sfn": 0, "slot": 0, "beam": BEAM_IDLE, "rnti": 0}])
    print(p.hex(" "))
    print(unpack(p))
