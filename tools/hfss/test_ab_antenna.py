"""Kiểm thử phần tính metric + chấm điểm. Chạy: python tools/hfss/test_ab_antenna.py   (in OK)
Có node thì so thêm kết quả chấm của Python với assets/antenna-real.js (web) trên dữ liệu mẫu giả."""
import cmath
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import ab_antenna as ab  # noqa: E402
import make_sample  # noqa: E402

SPEC = json.load(open(os.path.join(ROOT, "data", "antenna", "real", "spec.json"), encoding="utf-8"))


def close(a, b, tol=1e-6):
    assert abs(a - b) <= tol, (a, b)


def test_touchstone_2port_order():
    txt = "# GHZ S DB R 50\n3.8 -20 0 -30 0 -40 0 -25 0\n"
    t = ab.read_touchstone(txt)
    close(ab.db(t["S"][0][0][0]), -20)
    close(ab.db(t["S"][0][1][0]), -30)  # S21 đứng thứ 2 trong dòng
    close(ab.db(t["S"][0][0][1]), -40)
    close(ab.db(t["S"][0][1][1]), -25)


def test_butler_angles():
    b = ab.beam_excitations(SPEC["array_design"], 3.8)
    ang = [round(x["design_deg"], 1) for x in b]
    assert ang == [-67.0, -41.1, -23.2, -7.6, 7.6, 23.2, 41.1, 67.0], ang
    close(ab.taper_loss_db([0.8, 0.8, 1, 1, 1, 1, 0.8, 0.8]), 10 * math.log10(8 / 6.56))


def test_active_equals_sii_without_coupling():
    n = 8
    ts = {"freq_ghz": [3.8], "ports": [str(i) for i in range(n)],
          "S": [[[cmath.rect(0.1, 0) if p == q else 0j for q in range(n)] for p in range(n)]]}
    beams = ab.beam_excitations(SPEC["array_design"], 3.8)
    act, _, coup = ab.array_active_s11(ts, beams, ab.default_columns(n, 8), SPEC["band"])
    for a in act:
        close(a, -20, 1e-9)


def test_score_rules():
    c = {"id": "X", "dir": "max", "limit": -10, "tol": 5}
    assert ab.score_criterion(c, -12)["pct"] == 100
    assert ab.score_criterion(c, -7.5)["pct"] == 50
    assert ab.score_criterion(c, -3)["pct"] == 0
    assert ab.score_criterion(c, None)["pct"] is None
    r = {"id": "R", "dir": "range", "limit": [13, 16], "tol": 4}
    assert ab.score_criterion(r, [14, 17])["pct"] == 75
    res = {"kind": "array", "metrics": {}}
    assert ab.score(res, SPEC)["verdict"] == "thieu"
    good = {"kind": "array", "metrics": {c["key"]: (c["limit"] if c["dir"] != "range" else c["limit"]) for c in SPEC["criteria"] if c["kind"] == "array"}}
    assert ab.score(good, SPEC)["verdict"] == "kha_thi"
    miss = dict(good, metrics={k: v for k, v in good["metrics"].items() if k != "active_s11_max_db"})
    assert ab.score(miss, SPEC)["verdict"] == "thieu"


def sample_results():
    out = []
    for kind in ("element", "array"):
        d = tempfile.mkdtemp()
        r = os.path.join(d, "repo")
        os.makedirs(os.path.join(r, "data", "antenna", "real"))
        shutil.copy(os.path.join(ROOT, "data", "antenna", "real", "spec.json"), os.path.join(r, "data", "antenna", "real"))
        subprocess.run([sys.executable, os.path.join(HERE, "upload_aedt.py"), "--sample", kind, "--upload", "none", "--repo", r, "--id", "t"],
                       check=True, capture_output=True)
        out.append(json.load(open(os.path.join(r, "data", "antenna", "real", "t", "result.json"), encoding="utf-8")))
        shutil.rmtree(d)
    return out


def test_js_parity():
    if not shutil.which("node"):
        print("(bỏ qua so sánh với web: không có node)")
        return
    results = sample_results()
    # thêm vài biến thể để thử các nhánh kết luận
    v = json.loads(json.dumps(results[1]))
    v["metrics"]["active_s11_max_db"] = -10.5
    results.append(v)
    v2 = json.loads(json.dumps(results[0]))
    v2["metrics"]["s11_max_db"] = None
    results.append(v2)
    js = """
globalThis.getComputedStyle = () => ({ getPropertyValue: () => "" });
globalThis.document = { documentElement: {} };
const m = await import(process.argv[1]);
const data = JSON.parse(require("fs").readFileSync(0, "utf8"));
console.log(JSON.stringify(data.results.map((r) => { const s = m.score(r, data.spec); return [s.total_pct, s.coverage_pct, s.verdict, s.rows.map((x) => x.pct)]; })));
"""
    path = os.path.join(ROOT, "assets", "antenna-real.js")
    p = subprocess.run(["node", "--input-type=module", "-e", js.replace("require(\"fs\")", "(await import('fs'))"), "file://" + path],
                       input=json.dumps({"spec": SPEC, "results": results}), capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    got = json.loads(p.stdout)
    for r, g in zip(results, got):
        s = ab.score(r, SPEC)
        want = [s["total_pct"], s["coverage_pct"], s["verdict"], [x["pct"] for x in s["rows"]]]
        assert want == g, (want, g)
    print("Web và Python chấm giống nhau trên %d kết quả mẫu" % len(results))


class _Mod:
    """Giả lập module AEDT (oDesign.GetModule) để chạy thử aedt_export.run_export không cần HFSS."""
    def __init__(self, d, name):
        self.d, self.name = d, name

    def __getattr__(self, fn):
        def call(*a):
            self.d.calls.append((self.name, fn, a))
            if fn == "GetSetups":
                return ["Setup1"]
            if fn == "GetSweeps":
                return ["Sweep"]
            if fn == "GetExcitations":
                return [x for i in range(self.d.n) for x in ("P%d" % (i + 1), "Wave Port")]
            if fn == "ExportNetworkData":
                open(a[3], "w").write("# GHZ S MA R 50\n")
            if fn == "ExportToFile":
                open(a[1], "w").write('"Theta [deg]","dB(GainTotal) [] - Phi=\'0deg\'"\n0,1\n')
            if fn == "GetAllReportNames":
                return []
            return None
        return call


class _Design:
    def __init__(self, n):
        self.n, self.calls = n, []

    def GetName(self):
        return "D"

    def GetModule(self, m):
        return _Mod(self, m)

    def GetVariables(self):
        return ["patch_mm"]

    def Analyze(self, s):
        self.calls.append(("Design", "Analyze", (s,)))


class _Project:
    def __init__(self, d):
        self.d = d

    def GetName(self):
        return "P"

    def GetTopDesignList(self):
        return ["D"]

    def SetActiveDesign(self, n):
        return self.d


class _Desktop:
    def __init__(self, n):
        self.p = _Project(_Design(n))

    def GetProjects(self):
        return [self.p]

    def GetVersion(self):
        return "2018.2.0"


def test_export_with_mock_aedt():
    import aedt_export
    import upload_aedt
    for kind, n in (("element", 2), ("array", 16)):
        out = tempfile.mkdtemp()
        args = type("A", (), {"aedt": "", "design": "D", "setup": "", "solve": False, "out": out, "scan_phi": 0.0, "elev_phi": 90.0,
                              "columns": None, "export_existing": True, "kind": kind})()
        cfg = upload_aedt.export_cfg(args, SPEC)
        runner = os.path.join(out, "r.py")
        upload_aedt.write_runner(cfg, runner)
        compile(open(runner, encoding="utf-8").read(), runner, "exec")
        dk = _Desktop(n)
        aedt_export.LOG[:] = []
        man = aedt_export.run_export(dk, cfg)
        assert man["ok"], man.get("error")
        calls = [c[1] for c in dk.p.d.calls]
        assert "ExportNetworkData" in calls and "InsertFarFieldSphereSetup" in calls
        if kind == "array":
            assert calls.count("EditSources") == 8 and len(man["beams"]) == 8, calls
            es = [c[2][0] for c in dk.p.d.calls if c[1] == "EditSources"][3]  # beam 4 (+... ) nguồn cổng 1 và 9 cùng cột
            assert es[1][1] == "P1" and es[2][1] == "P9" and abs(float(es[1][3][:-1]) - 0.64) < 1e-6, es[:3]
        json.load(open(os.path.join(out, "manifest.json")))
        shutil.rmtree(out)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("OK")
