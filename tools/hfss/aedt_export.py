# -*- coding: utf-8 -*-
"""Xuất kết quả HFSS ra thư mục: Touchstone + CSV far field (+ CSV từng beam cho mảng).

Chạy được ở 2 nơi, cùng một code (Python 2.7/IronPython của AEDT 2018 trở lên, và Python 3 qua PyAEDT):
  * upload_aedt.py tự gọi:  ansysedt.exe -ng -RunScriptAndExit <runner>.py  (runner do upload_aedt.py sinh ra)
  * hoặc PyAEDT: run_export(desktop.odesktop, cfg)
Chỉ dùng API scripting gốc của AEDT (oDesktop/oProject/oDesign) vì AEDT 2018 không chạy PyAEDT.
Không lưu project: sphere/report AB_* chỉ tồn tại trong phiên chạy.

cfg (dict):
  aedt, design, setup ("Setup1 : Sweep" hoặc ""), solve (bool), out_dir,
  f0_ghz, freqs_ghz [..], scan_phi, elev_phi,
  beams: [ {"idx":0, "col_amp":[8], "col_phase_deg":[8]}, ... ]   (mảng; [] với đơn phần tử)
  columns: [[chỉ số cổng 0-based của cột 1], ...] hoặc None (8 cổng: 1 cổng/cột; 16 cổng: 1–8 hàng 1, 9–16 hàng 2)
  export_existing (bool): xuất thêm mọi report có sẵn trong design ra CSV
"""
import os
import sys
import traceback

LOG = []


def log(*a):
    msg = " ".join([str(x) for x in a])
    LOG.append(msg)
    try:
        sys.stdout.write(msg + "\n")
    except Exception:
        pass


def _q(s):
    return '"' + str(s).replace("\\", "/").replace('"', "'") + '"'


def _write_manifest(path, d):
    """JSON tối giản (IronPython của AEDT 2018 có thể thiếu module json)."""
    def ser(v):
        if v is None:
            return "null"
        if v is True:
            return "true"
        if v is False:
            return "false"
        if isinstance(v, (int, float)):
            return repr(v)
        if isinstance(v, (list, tuple)):
            return "[" + ", ".join([ser(x) for x in v]) + "]"
        if isinstance(v, dict):
            return "{" + ", ".join([_q(k) + ": " + ser(v[k]) for k in v]) + "}"
        return _q(v)
    f = open(path, "w")
    f.write(ser(d))
    f.close()


def _open_project(oDesktop, aedt):
    want = os.path.splitext(os.path.basename(aedt))[0] if aedt else ""
    for p in oDesktop.GetProjects():
        if not want or p.GetName() == want:
            log("Dùng project đang mở:", p.GetName())
            return p
    if not aedt:
        p = oDesktop.GetActiveProject()
        if p is None:
            raise Exception("Không có project nào đang mở và không có đường dẫn .aedt")
        return p
    log("Mở project:", aedt)
    return oDesktop.OpenProject(aedt)


def _solution(oDesign, setup):
    if setup:
        return setup
    mod = oDesign.GetModule("AnalysisSetup")
    setups = list(mod.GetSetups())
    if not setups:
        raise Exception("Design không có setup nào")
    s = setups[0]
    try:
        sweeps = list(mod.GetSweeps(s))
    except Exception:
        sweeps = []
    return "%s : %s" % (s, sweeps[0]) if sweeps else "%s : LastAdaptive" % s


def _ports(oDesign):
    ex = list(oDesign.GetModule("BoundarySetup").GetExcitations())
    # Tuỳ phiên bản AEDT trả [tên, loại, tên, loại, ...] (loại = "Wave Port", "Lumped Port"…) hoặc chỉ [tên, ...]
    pairs = len(ex) % 2 == 0 and len(ex) > 1 and all(("Port" in str(t) or "Terminal" in str(t)) for t in ex[1::2])
    names = ex[0::2] if pairs else ex
    return [str(n) for n in names]


def _variations(oDesign):
    fam = []
    try:
        for v in oDesign.GetVariables():
            fam += [v + ":=", ["Nominal"]]
    except Exception:
        pass
    return fam


def export_touchstone(oDesign, sol, out_dir, n):
    path = os.path.join(out_dir, "%s.s%dp" % (oDesign.GetName(), n)).replace("\\", "/")
    mod = oDesign.GetModule("Solutions")
    variants = (
        ["", [sol], 3, path, ["All"], True, 50, "S", -1, 0, 15, True, False, False],
        ["", [sol], 3, path, ["All"], True, 50, "S", -1, 0, 15],
        ["", [sol], 3, path, ["All"]],
    )
    for args in variants:
        try:
            mod.ExportNetworkData(*args)
            if os.path.exists(path):
                log("Touchstone:", path)
                return path
        except Exception as e:
            log("ExportNetworkData (%d tham số) lỗi: %s" % (len(args), e))
    return None


def ensure_sphere(oDesign):
    mod = oDesign.GetModule("RadField")
    args = ["NAME:AB_Sphere", "UseCustomRadiationSurface:=", False,
            "ThetaStart:=", "-180deg", "ThetaStop:=", "180deg", "ThetaStep:=", "1deg",
            "PhiStart:=", "0deg", "PhiStop:=", "90deg", "PhiStep:=", "90deg", "UseLocalCS:=", False]
    try:
        mod.InsertFarFieldSphereSetup(args)
        log("Đã tạo infinite sphere AB_Sphere (θ −180…180°, φ = 0°, 90°)")
    except Exception:
        try:
            mod.EditFarFieldSphereSetup("AB_Sphere", args)
        except Exception as e:
            log("Không tạo/sửa được AB_Sphere:", e)


FF_QTY = ["dB(RealizedGainTotal)", "dB(GainTotal)", "re(rEL3X)", "im(rEL3X)", "re(rEL3Y)", "im(rEL3Y)"]


def export_ff(oDesign, sols, f_ghz, path, name="AB_ff"):
    """sols: thử lần lượt (LastAdaptive chỉ có trường ở tần số giải; sweep cần 'Save Fields')."""
    for sol in sols:
        p = _export_ff1(oDesign, sol, f_ghz, path, name)
        if p:
            return p
    return None


def _export_ff1(oDesign, sol, f_ghz, path, name):
    rep = oDesign.GetModule("ReportSetup")
    try:
        rep.DeleteReports([name])
    except Exception:
        pass
    fam = ["Theta:=", ["All"], "Phi:=", ["All"], "Freq:=", ["%gGHz" % f_ghz]] + _variations(oDesign)
    for qty in (FF_QTY, FF_QTY[:2], ["dB(GainTotal)"]):
        try:
            rep.CreateReport(name, "Far Fields", "Rectangular Plot", sol, ["Context:=", "AB_Sphere"], fam,
                             ["X Component:=", "Theta", "Y Component:=", qty], [])
            rep.ExportToFile(name, path.replace("\\", "/"))
            log("Far field:", path, "|", sol, "|", ", ".join(qty))
            return path
        except Exception as e:
            log("CreateReport far field lỗi (%d đại lượng): %s" % (len(qty), e))
            try:
                rep.DeleteReports([name])
            except Exception:
                pass
    return None


def export_antparams(oDesign, sol, path):
    rep = oDesign.GetModule("ReportSetup")
    var = _variations(oDesign)
    for fam in (["Freq:=", ["All"]] + var, ["Theta:=", ["0deg"], "Phi:=", ["0deg"], "Freq:=", ["All"]] + var):
        try:
            try:
                rep.DeleteReports(["AB_eff"])
            except Exception:
                pass
            rep.CreateReport("AB_eff", "Far Fields", "Rectangular Plot", sol, ["Context:=", "AB_Sphere"], fam,
                             ["X Component:=", "Freq", "Y Component:=", ["RadiationEfficiency", "PeakRealizedGain"]], [])
            rep.ExportToFile("AB_eff", path.replace("\\", "/"))
            log("Antenna params:", path)
            return path
        except Exception as e:
            log("Report hiệu suất lỗi: %s" % e)
    return None


def edit_sources(oDesign, sources):
    """sources: [[port, power_W, phase_deg], ...]. Thử cả tên cổng 'P' và 'P:1' (wave port nhiều mode)."""
    mod = oDesign.GetModule("Solutions")
    for suffix in ("", ":1"):
        items = [["IncludePortPostProcessing:=", False, "SpecifySystemPower:=", False]]
        for p, pw, ph in sources:
            nm = p if (":" in p or not suffix) else p + suffix
            items.append(["Name:=", nm, "Magnitude:=", "%.6gW" % pw, "Phase:=", "%.4gdeg" % ph])
        try:
            mod.EditSources(items)
            return True
        except Exception as e:
            log("EditSources (tên%s) lỗi: %s" % (suffix or " gốc", e))
    return False


def export_existing(oDesign, out_dir):
    rep = oDesign.GetModule("ReportSetup")
    files = []
    for rn in list(rep.GetAllReportNames()):
        if rn.startswith("AB_"):
            continue
        safe = "".join([ch if ch.isalnum() or ch in "-_." else "_" for ch in rn])
        p = os.path.join(out_dir, "report_" + safe + ".csv")
        try:
            rep.ExportToFile(rn, p.replace("\\", "/"))
            files.append(p)
        except Exception as e:
            log("Report có sẵn '%s' lỗi: %s" % (rn, e))
    return files


def run_export(oDesktop, cfg):
    out_dir = cfg["out_dir"]
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    man = {"ok": False, "files": {}, "beams": [], "ports": [], "aedt_version": ""}
    try:
        try:
            man["aedt_version"] = str(oDesktop.GetVersion())
        except Exception:
            pass
        oProject = _open_project(oDesktop, cfg.get("aedt"))
        names = list(oProject.GetTopDesignList())
        design = cfg.get("design") or names[0]
        if design not in names:
            raise Exception("Không có design '%s'. Các design: %s" % (design, ", ".join(names)))
        oDesign = oProject.SetActiveDesign(design)
        man["project"], man["design"] = oProject.GetName(), design
        if cfg.get("solve"):
            setup_only = (cfg.get("setup") or "").split(":")[0].strip() or list(oDesign.GetModule("AnalysisSetup").GetSetups())[0]
            log("Đang giải", setup_only, "(có thể lâu)…")
            oDesign.Analyze(setup_only)
        sol = _solution(oDesign, cfg.get("setup"))
        man["solution"] = sol
        ports = _ports(oDesign)
        man["ports"] = ports
        log("Design:", design, "| solution:", sol, "| cổng:", ", ".join(ports))
        ts = export_touchstone(oDesign, sol, out_dir, len(ports))
        if ts:
            man["files"]["touchstone"] = os.path.basename(ts)
        ff_sol = [sol.split(":")[0].strip() + " : LastAdaptive", sol]
        ensure_sphere(oDesign)
        beams = cfg.get("beams") or []
        if not beams:
            for f in cfg.get("freqs_ghz") or [cfg["f0_ghz"]]:
                p = export_ff(oDesign, ff_sol, f, os.path.join(out_dir, "ab_ff_%gGHz.csv" % f))
                if p:
                    man["files"].setdefault("ff", []).append(os.path.basename(p))
            p = export_antparams(oDesign, sol, os.path.join(out_dir, "ab_eff.csv"))
            if p:
                man["files"]["eff"] = os.path.basename(p)
        else:
            nx = len(beams[0]["col_amp"])
            cols = cfg.get("columns")
            if not cols:
                if len(ports) % nx:
                    raise Exception("%d cổng không chia đều cho %d cột: truyền --columns" % (len(ports), nx))
                rows = len(ports) // nx
                cols = [[c + r * nx for r in range(rows)] for c in range(nx)]
            man["columns"] = cols
            log("Ghép cổng → cột:", "; ".join(["cột %d: %s" % (c + 1, ",".join([ports[i] for i in cols[c]])) for c in range(nx)]))
            for b in beams:
                b["sources"] = []
                for c in range(nx):
                    for i in cols[c]:
                        b["sources"].append([ports[i], b["col_amp"][c] ** 2, b["col_phase_deg"][c]])
                if not edit_sources(oDesign, b["sources"]):
                    log("Bỏ qua beam", b["idx"], "vì không đặt được nguồn")
                    continue
                p = export_ff(oDesign, ff_sol, cfg["f0_ghz"], os.path.join(out_dir, "ab_ff_beam%d.csv" % b["idx"]))
                if p:
                    man["beams"].append({"idx": b["idx"], "file": os.path.basename(p)})
        if cfg.get("export_existing"):
            man["files"]["existing"] = [os.path.basename(p) for p in export_existing(oDesign, out_dir)]
        man["ok"] = True
    except Exception:
        log("LỖI:", traceback.format_exc())
        man["error"] = traceback.format_exc()
    man["log"] = LOG
    _write_manifest(os.path.join(out_dir, "manifest.json"), man)
    return man
