"""Chạy: python -m pytest system/contracts/tests  (hoặc python system/contracts/tests/test_contract.py)"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import beam_sched as bs  # noqa: E402
import contract  # noqa: E402


def test_selftest():
    assert contract.selftest() == 0


def test_beam_sched_roundtrip_matches_schema():
    rng = random.Random(1)
    for _ in range(500):
        n = rng.randint(1, bs.MAX_ENTRIES)
        ents = [{"sfn": rng.randint(0, 1023), "slot": rng.randint(0, 19),
                 "beam": rng.choice([*range(8), bs.BEAM_KEEP, bs.BEAM_IDLE]),
                 "rnti": rng.randint(0, 65535)} for _ in range(n)]
        pkt = bs.pack(rng.randint(1, 99), rng.randint(0, 65535), ents)
        assert len(pkt) == 8 + 6 * n
        d = bs.unpack(pkt)
        assert d["entries"] == ents
        assert contract.validate_file_kind("beam-schedule", d) == []


def test_beam_sched_wire_bytes():
    pkt = bs.pack(2, 7, [{"sfn": 1023, "slot": 19, "beam": 5, "rnti": 0x4601}])
    #                    magic  ver nd seq   cnt fl | sfn   sl bm rnti
    assert pkt.hex(" ") == "5a ab 01 02 07 00 01 00 ff 03 13 05 01 46"


def test_abs_slot_wrap():
    assert bs.from_abs(bs.abs_slot(1023, 19) + 1) == (0, 0)


def test_registry_semantics():
    reg = json.loads((contract.HERE / "config" / "registry.example.json").read_text(encoding="utf-8"))
    reg["agvs"].append(dict(reg["agvs"][0]))
    assert any("trùng" in e for e in contract.validate_file_kind("registry", reg))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("pass", name)
