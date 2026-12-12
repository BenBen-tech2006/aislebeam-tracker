#!/usr/bin/env python3
"""upload_aedt.py: lấy kết quả anten từ file .aedt (HFSS) → tính metric → chấm theo spec → đưa lên web tracker.

Dùng (Windows, trong thư mục repo aislebeam-tracker):
  py tools/hfss/upload_aedt.py --aedt "D:/HFSS/Patch_v2.aedt" --design Single_Element --kind element --title "Patch v2 khe 6 mm"
  py tools/hfss/upload_aedt.py --aedt "D:/HFSS/Array.aedt" --design Array_2x8 --kind array --title "Mảng 2×8 taper B"
  py tools/hfss/upload_aedt.py --from-dir D:/HFSS/ab_export_Single_Element --kind element    # đã xuất sẵn, không mở HFSS
  py tools/hfss/upload_aedt.py --sample array --upload none                                 # thử bằng DỮ LIỆU MẪU GIẢ

Các bước:
  1. Xuất (trừ khi --from-dir): chạy ansysedt.exe -ng -RunScriptAndExit với tools/hfss/aedt_export.py
     (API scripting gốc, chạy được cả AEDT 2018.2). Tuỳ chọn --engine pyaedt cho AEDT ≥ 2022 R2 có PyAEDT.
     Kết quả: <thư mục .aedt>/ab_export_<design>/ gồm .sNp, ab_ff_*.csv, ab_eff.csv, manifest.json.
  2. Tính metric (tools/hfss/ab_antenna.py), chấm theo data/antenna/real/spec.json, in bảng tóm tắt.
  3. Ghi data/antenna/real/<id>/result.json (+ ảnh --image), cập nhật data/antenna/real/index.json.
  4. Đưa lên: --upload git (mặc định: pull --rebase, commit, push) | api (biến môi trường GITHUB_TOKEN) | none.

Không ghi số liệu nào ngoài những gì HFSS xuất ra. Thiếu đại lượng nào thì để null, web hiện "chưa có dữ liệu".
"""
import argparse
import base64
import datetime as dt
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ab_antenna as ab  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
REAL = "data/antenna/real"
VERSION = "upload_aedt.py 1.0"


# ------------------------------------------------------------------ export
def find_ansysedt(hint=None):
    if hint:
        return hint
    cands = []
    for k, v in os.environ.items():
        if k.upper().startswith("ANSYSEM_ROOT"):
            cands.append(os.path.join(v, "ansysedt.exe"))
    for pat in (r"C:\Program Files\AnsysEM\*\Win64\ansysedt.exe", r"C:\Program Files\AnsysEM\v*\Win64\ansysedt.exe",
                r"C:\Program Files\ANSYS Inc\v*\AnsysEM\ansysedt.exe"):
        cands += glob.glob(pat)
    cands = [c for c in cands if os.path.exists(c)]
    if not cands:
        sys.exit("Không tìm thấy ansysedt.exe. Truyền --ansysedt \"C:/Program Files/AnsysEM/AnsysEM19.2/Win64/ansysedt.exe\"")
    return sorted(cands)[-1]


def py2_literal(v):
    """Literal đọc được bởi cả IronPython 2.7 và Python 3 (chuỗi u"..." với \\u escape)."""
    if v is None or isinstance(v, bool):
        return repr(v)
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(py2_literal(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ", ".join(py2_literal(k) + ": " + py2_literal(x) for k, x in v.items()) + "}"
    s = str(v)
    return 'u"' + "".join(c if 32 <= ord(c) < 127 and c not in '"\\' else "\\u%04x" % ord(c) for c in s) + '"'


def export_cfg(args, spec):
    band = spec["band"]
    cfg = {"aedt": os.path.abspath(args.aedt) if args.aedt else "", "design": args.design or "", "setup": args.setup or "",
           "solve": bool(args.solve), "out_dir": args.out, "f0_ghz": band["f0_ghz"], "freqs_ghz": [band["f0_ghz"]],
           "scan_phi": args.scan_phi, "elev_phi": args.elev_phi, "beams": [], "columns": parse_columns(args.columns),
           "export_existing": bool(args.export_existing)}
    if args.kind == "array":
        cfg["beams"] = [{"idx": b["idx"], "col_amp": b["col_amp"], "col_phase_deg": b["col_phase_deg"]}
                        for b in ab.beam_excitations(spec["array_design"], band["f0_ghz"])]
    return cfg


def write_runner(cfg, path):
    with open(path, "w", encoding="utf-8") as f:
        f.write("# -*- coding: utf-8 -*-\n# Sinh bởi %s. Chạy: ansysedt.exe -RunScriptAndExit <file này>, hoặc HFSS → Tools → Run Script.\n" % VERSION)
        f.write("import sys\nsys.path.insert(0, %s)\n" % py2_literal(HERE))
        f.write("try:\n    import ScriptEnv\n    ScriptEnv.Initialize('Ansoft.ElectronicsDesktop')\nexcept Exception:\n    pass\n")
        f.write("import aedt_export\nCFG = %s\naedt_export.run_export(oDesktop, CFG)\n" % py2_literal(cfg))


def run_native(args, cfg):
    exe = find_ansysedt(args.ansysedt)
    runner = os.path.join(args.out, "ab_runner.py")
    write_runner(cfg, runner)
    if args.emit_runner:
        print("Đã ghi", runner, "\nMở project trong HFSS → Tools → Run Script → chọn file này. Xong thì chạy lại với --from-dir", args.out)
        sys.exit(0)
    if cfg["aedt"] and os.path.exists(cfg["aedt"] + ".lock"):
        print("CẢNH BÁO: có file .lock, project đang mở trong HFSS. Đóng HFSS rồi chạy lại, hoặc dùng --emit-runner.")
    cmd = [exe] + ([] if args.gui else ["-ng"]) + ["-RunScriptAndExit", runner]
    print("Chạy:", " ".join('"%s"' % c if " " in c else c for c in cmd))
    subprocess.run(cmd)
    man = os.path.join(args.out, "manifest.json")
    if not os.path.exists(man) and not args.gui:
        print("Không thấy manifest.json, thử lại có giao diện (bỏ -ng)…")
        subprocess.run([exe, "-RunScriptAndExit", runner])


def run_pyaedt(args, cfg):
    try:
        from ansys.aedt.core import Desktop
    except ImportError:
        from pyaedt import Desktop
    import aedt_export
    d = None
    for kw in ({"version": args.aedt_version, "non_graphical": not args.gui, "new_desktop": True},
               {"specified_version": args.aedt_version, "non_graphical": not args.gui, "new_desktop_session": True}):
        try:
            d = Desktop(**kw)
            break
        except TypeError:
            continue
    try:
        aedt_export.run_export(d.odesktop, cfg)
    finally:
        try:
            d.release_desktop(True, True)
        except Exception:
            pass


# ------------------------------------------------------------------ analysis
def parse_columns(s):
    if not s:
        return None
    return [[int(p) - 1 for p in grp.split("+")] for grp in s.split(",")]


def decimate(xs, n=201):
    if len(xs) <= n:
        return list(range(len(xs)))
    step = (len(xs) - 1) / (n - 1)
    return sorted({round(i * step) for i in range(n)})


def analyze(d, kind, spec, args):
    band = spec["band"]
    man = {}
    if os.path.exists(os.path.join(d, "manifest.json")):
        with open(os.path.join(d, "manifest.json"), encoding="utf-8", errors="replace") as f:
            try:
                man = json.load(f)
            except ValueError:
                man = {}
    if man and not man.get("ok", True):
        print("Bước xuất HFSS báo lỗi:\n", man.get("error", ""))
    ts_files = sorted(glob.glob(os.path.join(d, "*.s*p")))
    ts = ab.read_touchstone(ts_files[0]) if ts_files else None
    csvs = {}
    for p in sorted(glob.glob(os.path.join(d, "*.csv"))):
        head, cols = ab.read_csv(p)
        csvs[os.path.basename(p)] = (ab.classify_csv(head), head, cols)
    metrics, curves, beams_tab, notes = {}, {}, [], []
    if ts:
        notes.append("S-parameter: %s (%d cổng: %s)" % (os.path.basename(ts_files[0]), len(ts["ports"]), ", ".join(ts["ports"])))
    if kind == "element":
        if ts:
            ports = [int(p) - 1 for p in args.ports.split(",")] if args.ports else None
            m, c = ab.element_sparams(ts, band, ports)
            metrics.update(m)
            idx = decimate(c["f_ghz"])
            curves["sparam"] = {k: [v[i] for i in idx] for k, v in c.items()}
        pats = [k for k, v in csvs.items() if v[0] == "pattern"]
        pats.sort(key=lambda k: (not k.startswith("ab_ff"), k))
        if pats:
            _, head, cols = csvs[pats[0]]
            theta, cuts = ab.pattern_cuts(head, cols)
            m, c = ab.element_pattern(theta, cuts, args.scan_phi, args.elev_phi, args.pol)
            metrics.update(m)
            curves["pattern"] = c
            notes.append("Far field: %s" % pats[0])
        effs = [k for k, v in csvs.items() if v[0] == "antparams"]
        if effs:
            _, head, cols = csvs[effs[0]]
            metrics["efficiency_pct"] = ab.efficiency_at(head, cols, band["f0_ghz"])
    else:
        ad = spec["array_design"]
        beams = ab.beam_excitations(ad, band["f0_ghz"])
        tl = ab.taper_loss_db(ad.get("taper") or [1] * ad["nx"])
        notes.append("Gain mảng = realized gain HFSS − tổn hao taper %.2f dB (π-pad trước cổng anten)" % tl)
        active = coupling = None
        if ts:
            cols_map = parse_columns(args.columns) or man.get("columns") or ab.default_columns(len(ts["ports"]), ad["nx"])
            notes.append("Ghép cổng → cột: " + "; ".join("cột %d: %s" % (c + 1, "+".join(ts["ports"][p] for p in g)) for c, g in enumerate(cols_map)))
            active, ac, coupling = ab.array_active_s11(ts, beams, cols_map, band)
            idx = decimate(ts["freq_ghz"])
            curves["active_s11"] = {"f_ghz": [round(ts["freq_ghz"][i], 4) for i in idx],
                                    "beams": [[c[i] for i in idx] for c in ac]}
        files = {b["idx"]: b["file"] for b in man.get("beams", [])}
        if not files:  # đặt tên tay: beam1.csv … beam8.csv (theo góc tăng dần) hoặc ab_ff_beam0..7.csv
            for k in csvs:
                mm = re.match(r"(?:ab_ff_)?beam_?(\d+)\.csv$", k, re.I)
                if mm:
                    i = int(mm.group(1))
                    files[i if k.lower().startswith("ab_ff") else i - 1] = k
        cuts = []
        for b in beams:
            k = files.get(b["idx"])
            if k and k in csvs:
                _, head, cols = csvs[k]
                cuts.append(ab.pattern_cuts(head, cols))
            else:
                cuts.append(None)
        if not any(cuts):
            notes.append("Không có CSV far field của beam nào → chưa chấm được gain/HPBW/SLL")
        m, beams_tab, sc = ab.array_metrics(cuts, beams, spec, active, coupling, tl, args.scan_phi, args.elev_phi)
        metrics.update(m)
        metrics["taper_loss_db"] = round(tl, 3)
        curves["beams_scan"] = [{"idx": c["idx"], "theta_deg": c["theta_deg"], "gain_db": c["gain_db"]} for c in sc]
    clean = {}
    for k, v in metrics.items():
        if isinstance(v, float):
            v = round(v, 3)
        elif isinstance(v, list):
            v = [round(x, 3) if isinstance(x, float) else x for x in v]
        clean[k] = v
    return clean, curves, beams_tab, notes, man


def slug(s):
    s = unicodedata.normalize("NFKD", s.replace("đ", "d").replace("Đ", "D")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()[:40] or "kq"


def build_result(args, spec, metrics, curves, beams_tab, notes, man):
    today = dt.date.today().isoformat()
    title = args.title or (man.get("design") or "Kết quả HFSS")
    rid = args.id or "%s-%s-%s" % ("dpt" if args.kind == "element" else "mang", today.replace("-", ""), slug(title))
    res = {
        "schema": ab.SCHEMA,
        "id": rid,
        "kind": args.kind,
        "title": title,
        "member": args.member,
        "date": today,
        "sample": bool(args.sample or man.get("sample")),
        "source": {
            "tool": man.get("aedt_version") or ("make_sample.py (MẪU GIẢ)" if args.sample else "HFSS"),
            "aedt": os.path.basename(args.aedt) if args.aedt else man.get("project", ""),
            "design": man.get("design", args.design or ""),
            "solution": man.get("solution", args.setup or ""),
            "script": VERSION,
        },
        "band": spec["band"],
        "metrics": metrics,
        "curves": curves,
        "notes": (args.note + ". " if args.note else "") + " · ".join(notes),
        "files": [],
    }
    if beams_tab:
        res["beams"] = beams_tab
    if getattr(args, "geometry", None):
        with open(args.geometry, encoding="utf-8") as f:
            res["geometry"] = json.load(f)
    res["score"] = ab.score(res, spec)
    return res


# ------------------------------------------------------------------ save + upload
def save_local(res, images, repo):
    rel = "%s/%s" % (REAL, res["id"])
    out = os.path.join(repo, rel)
    if os.path.exists(out) and not res.get("_overwrite"):
        n = 2
        while os.path.exists(out + "-%d" % n):
            n += 1
        res["id"] += "-%d" % n
        rel, out = rel + "-%d" % n, out + "-%d" % n
    os.makedirs(out, exist_ok=True)
    written = []
    for i, img in enumerate(images or []):
        p, _, cap = img.partition("=")
        ext = os.path.splitext(p)[1].lower()
        if ext not in (".png", ".jpg", ".jpeg", ".csv", ".s1p", ".s2p", ".svg"):
            print("Bỏ qua", p, "(chỉ nhận png/jpg/svg/csv/s1p/s2p)")
            continue
        if os.path.getsize(p) > 1_500_000:
            print("Bỏ qua", p, "(> 1.5 MB, hãy nén ảnh)")
            continue
        name = "%02d-%s%s" % (i + 1, slug(os.path.splitext(os.path.basename(p))[0]), ext)
        shutil.copyfile(p, os.path.join(out, name))
        res["files"].append({"path": "%s/%s" % (rel, name), "kind": "image" if ext in (".png", ".jpg", ".jpeg", ".svg") else "data", "caption": cap or os.path.basename(p)})
        written.append("%s/%s" % (rel, name))
    with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
        f.write("\n")
    written.append(rel + "/result.json")
    idx_path = os.path.join(repo, REAL, "index.json")
    idx = json.load(open(idx_path, encoding="utf-8")) if os.path.exists(idx_path) else {"results": []}
    idx["results"] = [e for e in idx["results"] if e["id"] != res["id"]]
    idx["results"].insert(0, index_entry(res, rel))
    with open(idx_path, "w", encoding="utf-8") as f:
        json.dump(idx, f, ensure_ascii=False, indent=1)
        f.write("\n")
    written.append(REAL + "/index.json")
    return written


def index_entry(res, rel):
    return {"id": res["id"], "kind": res["kind"], "title": res["title"], "member": res["member"], "date": res["date"],
            "sample": res["sample"], "path": rel + "/result.json", "total_pct": res["score"]["total_pct"],
            "verdict": res["score"]["verdict"]}


def git(repo, *a, check=True):
    print("git", " ".join(a))
    return subprocess.run(["git", "-C", repo] + list(a), check=check)


def upload_api(res, written, repo, repo_slug, token):
    def call(method, path, body=None):
        req = urllib.request.Request("https://api.github.com/repos/%s/contents/%s" % (repo_slug, path), method=method,
                                     data=json.dumps(body).encode() if body else None,
                                     headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req) as r:
            return json.load(r)
    for rel in written:
        sha = None
        try:
            cur = call("GET", rel + "?ref=main")
            sha = cur["sha"]
        except Exception:
            pass
        if rel.endswith("index.json"):  # gộp với bản trên GitHub để không đè kết quả người khác vừa đẩy
            remote = json.loads(base64.b64decode(cur["content"])) if sha else {"results": []}
            local = json.load(open(os.path.join(repo, rel), encoding="utf-8"))
            ids = {e["id"] for e in local["results"]}
            local["results"] += [e for e in remote["results"] if e["id"] not in ids]
            data = (json.dumps(local, ensure_ascii=False, indent=1) + "\n").encode()
        else:
            data = open(os.path.join(repo, rel), "rb").read()
        body = {"message": "anten thực tế: %s (%s)" % (res["title"], res["id"]), "content": base64.b64encode(data).decode(), "branch": "main"}
        if sha:
            body["sha"] = sha
        call("PUT", rel, body)
        print("Đã đẩy", rel)


def summary(res, spec):
    sc = res["score"]
    crit = {c["id"]: c for c in spec["criteria"]}
    print("\n" + "=" * 72)
    print("%s%s · %s" % ("[DỮ LIỆU MẪU GIẢ] " if res["sample"] else "", res["title"], "đơn phần tử" if res["kind"] == "element" else "mảng"))
    print("Tổng: %s%% · độ phủ dữ liệu %s%% · KẾT LUẬN: %s" % (sc["total_pct"], sc["coverage_pct"], sc["verdict_label"].upper()))
    for r in sc["rows"]:
        c = crit[r["id"]]
        st = "—" if r["pass"] is None else "ĐẠT" if r["pass"] else "chưa"
        print("  %-4s %-48s %10s  spec %-10s %6s  %s%s" % (r["id"], c["name"][:48], ab.fmt(r["value"]), ab.fmt_lim(c),
                                                       "" if r["pct"] is None else "%.0f%%" % r["pct"], st, " (giả định)" if c.get("assumed") else ""))
    for x in sc["reasons"]:
        print("  •", x)
    print("=" * 72)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--aedt", help="file .aedt")
    src.add_argument("--from-dir", help="thư mục đã xuất sẵn (Touchstone + CSV), bỏ qua bước mở HFSS")
    src.add_argument("--sample", choices=["element", "array"], help="sinh DỮ LIỆU MẪU GIẢ để thử đường ống")
    ap.add_argument("--kind", choices=["element", "array"], help="element = đơn phần tử, array = mảng 2×8")
    ap.add_argument("--design", help="tên design HFSS (mặc định design đầu tiên)")
    ap.add_argument("--setup", help='solution, vd "Setup1 : Sweep" (mặc định setup + sweep đầu tiên)')
    ap.add_argument("--solve", action="store_true", help="giải lại trước khi xuất (lâu)")
    ap.add_argument("--engine", choices=["native", "pyaedt"], default="native", help="native chạy được AEDT 2018; pyaedt cần AEDT ≥ 2022 R2")
    ap.add_argument("--aedt-version", default=None, help='cho --engine pyaedt, vd "2024.2"')
    ap.add_argument("--ansysedt", help="đường dẫn ansysedt.exe nếu không tự tìm được")
    ap.add_argument("--gui", action="store_true", help="mở AEDT có giao diện (không dùng -ng)")
    ap.add_argument("--emit-runner", action="store_true", help="chỉ ghi script để chạy tay trong HFSS (Tools → Run Script)")
    ap.add_argument("--out", help="thư mục xuất (mặc định <thư mục .aedt>/ab_export_<design>)")
    ap.add_argument("--export-existing", action="store_true", help="xuất thêm mọi report có sẵn ra CSV")
    ap.add_argument("--ports", help="đơn phần tử: cổng tính S11, vd 1,2 (mặc định mọi cổng)")
    ap.add_argument("--columns", help="mảng: cổng của từng cột, vd 1+9,2+10,…,8+16 (mặc định 1–8 hàng 1, 9–16 hàng 2)")
    ap.add_argument("--pol", default="auto", choices=["auto", "x", "y", "slant45", "slant-45"], help="phân cực chính để tính XPD")
    ap.add_argument("--scan-phi", type=float, default=0.0, help="φ của mặt phẳng quét (ngang), mặc định 0°")
    ap.add_argument("--elev-phi", type=float, default=90.0, help="φ của mặt phẳng đứng, mặc định 90°")
    ap.add_argument("--title", help="tên ngắn hiện trên web, vd 'Patch v2 khe 6 mm'")
    ap.add_argument("--member", default="tv2", help="id người upload (mặc định tv2 = Côsin)")
    ap.add_argument("--note", default="", help="ghi chú thêm")
    ap.add_argument("--geometry", help="file JSON kích thước anten (mm) để web dựng 3D, xem README mục geometry")
    ap.add_argument("--image", action="append", help="ảnh kèm theo: đường_dẫn.png=chú thích (lặp lại được)")
    ap.add_argument("--id", help="id kết quả (mặc định tự sinh)")
    ap.add_argument("--repo", default=REPO, help="thư mục repo aislebeam-tracker")
    ap.add_argument("--upload", choices=["git", "api", "none"], default="git")
    ap.add_argument("--dry-run", action="store_true", help="chỉ tính + in bảng chấm điểm, không ghi vào repo, không đẩy")
    ap.add_argument("--repo-slug", default="BenBen-tech2006/aislebeam-tracker")
    args = ap.parse_args()

    if args.sample:
        args.kind = args.kind or args.sample
        args.title = args.title or ("MẪU GIẢ – " + ("đơn phần tử" if args.kind == "element" else "mảng 2×8"))
    if not args.kind:
        ap.error("cần --kind element hoặc --kind array")
    spec = json.load(open(os.path.join(args.repo, REAL, "spec.json"), encoding="utf-8"))

    if args.dry_run:
        args.upload = "none"
    if args.upload == "git":
        git(args.repo, "pull", "--rebase", "origin", "main", check=False)

    if args.sample:
        import make_sample
        d = tempfile.mkdtemp(prefix="ab_sample_")
        (make_sample.element(d) if args.kind == "element" else make_sample.array(d, spec))
    elif args.from_dir:
        d = args.from_dir
    else:
        if not os.path.exists(args.aedt):
            sys.exit("Không thấy file " + args.aedt)
        args.out = os.path.abspath(args.out or os.path.join(os.path.dirname(os.path.abspath(args.aedt)), "ab_export_" + slug(args.design or os.path.splitext(os.path.basename(args.aedt))[0])))
        os.makedirs(args.out, exist_ok=True)
        cfg = export_cfg(args, spec)
        (run_pyaedt if args.engine == "pyaedt" else run_native)(args, cfg)
        d = args.out
        man = os.path.join(d, "manifest.json")
        if os.path.exists(man):
            print("Nhật ký bước xuất:\n  " + "\n  ".join(json.load(open(man, encoding="utf-8", errors="replace")).get("log", [])))

    metrics, curves, beams_tab, notes, man = analyze(d, args.kind, spec, args)
    if not metrics or all(v is None for v in metrics.values()):
        sys.exit("Không trích được metric nào từ %s. Xem manifest.json / log ở trên." % d)
    res = build_result(args, spec, metrics, curves, beams_tab, notes, man)
    summary(res, spec)
    if args.dry_run:
        prev = os.path.join(d, "result_preview.json")
        with open(prev, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
        print("Chạy thử (--dry-run): chưa ghi gì vào repo. Bản xem trước:", prev)
        print("Đưa lên web: chạy lại với --from-dir \"%s\" (không cần mở HFSS lần nữa), bỏ --dry-run." % d)
        return
    written = save_local(res, args.image, args.repo)
    print("Đã ghi:", ", ".join(written))
    if args.upload == "git":
        git(args.repo, "add", *written)
        git(args.repo, "commit", "-m", "anten thực tế: %s – %s %s%%%s" % (res["title"], res["score"]["verdict_label"], res["score"]["total_pct"], " (mẫu giả)" if res["sample"] else ""))
        if git(args.repo, "push", "origin", "HEAD:main", check=False).returncode:
            git(args.repo, "pull", "--rebase", "origin", "main")
            git(args.repo, "push", "origin", "HEAD:main")
        print("Xong. Web cập nhật sau ~1 phút: tab Anten → Anten thiết kế thực tế.")
    elif args.upload == "api":
        tok = os.environ.get("GITHUB_TOKEN")
        if not tok:
            sys.exit("Thiếu biến môi trường GITHUB_TOKEN (fine-grained token, quyền Contents: Read and write)")
        upload_api(res, written, args.repo, args.repo_slug, tok)


if __name__ == "__main__":
    main()
