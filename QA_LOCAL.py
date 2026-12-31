"""One-click offline QA, restricted to synthetic temporary folders.

Creates a new QA receipt next to this program. No user files, host name,
credentials, application data or network traffic are collected.
"""
from __future__ import annotations
import csv, hashlib, io, json, platform, sys, tempfile, time, unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from xml.etree import ElementTree
from fit import __version__
from fit.core import scan, compare
from fit.report import export

HERE = Path(__file__).resolve().parent

def require(condition, message):
    if not condition:
        raise AssertionError(message)

def gui_smoke(root_dir, output):
    try:
        import tkinter as tk
        from fit.gui import App
    except ImportError:
        return {"status":"skipped","reason":"Tkinter unavailable"}
    try:
        win=tk.Tk()
    except tk.TclError:
        return {"status":"skipped","reason":"No interactive Tk display"}
    try:
        win.withdraw()
        app=App(win)
        app.folder.set(str(root_dir))
        def wait():
            deadline=time.monotonic()+20
            while app.busy and time.monotonic()<deadline:
                win.update()
                time.sleep(.02)
            require(app.busy is None,"GUI worker timed out")
        with patch("fit.gui.messagebox.showerror") as scan_err:
            app.start_scan()
            wait()
            require(not scan_err.called,"GUI scan reported error")
        require(app.report is not None and app.report["complete"],"GUI scan did not complete")
        require(app.report["counts"]["ok"]==5,"GUI file count mismatch")
        app.set_filter("dups")
        require(len(app.table.get_children())==2,"GUI duplicates filter mismatch")
        app.lang.set("en");app.translate()
        require(app.start.cget("text")=="Read-only scan","GUI translation failed")
        with patch("fit.gui.filedialog.askdirectory",return_value=str(output)), patch("fit.gui.messagebox.showinfo"), patch("fit.gui.messagebox.showerror") as err:
            app.start_export()
            wait()
            require(not err.called,"GUI export reported error")
        return {"status":"passed","checks":["Tk construction","background scan","duplicate filter","language switch","background export"]}
    finally:
        win.destroy()

def smoke():
    result={}
    with tempfile.TemporaryDirectory(prefix="FIT-QA-synthetic-") as td:
        base=Path(td);root=base/"scan";root.mkdir();destination=base/"reports";destination.mkdir()
        fixture={"a.txt":b"same", "b.txt":b"same", "c.txt":b"else", "empty.txt":b"", "Tiếng Việt.txt":b"unicode"}
        for name,val in fixture.items():
            with (root/name).open("xb") as f:f.write(val)
        original={p.name:(p.read_bytes(),p.stat().st_mtime_ns) for p in root.iterdir()}
        baseline=scan(root)
        require(baseline["complete"] and baseline["counts"]["ok"]==5,"Scan count")
        require(len(baseline["duplicate_groups"])==1,"Duplicate count")
        require(baseline["duplicate_groups"][0]["paths"]==["a.txt","b.txt"],"Duplicate paths")
        out=export(baseline,root,destination)
        require(json.loads((out/"manifest.json").read_text())==baseline,"Manifest readback")
        require(json.loads((out/"EXPORT_COMPLETE.json").read_text())["export_complete"],"Missing export marker")
        with (out/"inventory.csv").open(encoding="utf-8-sig",newline="") as f:require(len(list(csv.DictReader(f)))==5,"CSV rows")
        with ZipFile(out/"inventory.xlsx") as z:
            require(z.testzip() is None,"Invalid XLSX archive")
            for name in z.namelist():ElementTree.fromstring(z.read(name))
            require(b"<f>" not in z.read("xl/worksheets/sheet1.xml"),"Unexpected formula")
        require(compare(baseline,scan(root))["unchanged"]==sorted(fixture),"Comparison")
        result["scan"]={"status":"passed","hashed":5,"duplicate_groups":1,"errors":0}
        result["exports"]={"status":"passed","formats":["CSV","JSON","XLSX"],"xlsx_check":"OOXML structure; not Microsoft Excel"}
        try:result["gui"]=gui_smoke(root,destination)
        except Exception as exc:result["gui"]={"status":"failed","error_type":type(exc).__name__}
        after={p.name:(p.read_bytes(),p.stat().st_mtime_ns) for p in root.iterdir()}
        require(after==original,"Source fixture changed")
        result["source_unchanged"]={"status":"passed","checks":["content","mtime","names"]}
    return result

def main():
    # Tests use synthetic temporary files. Report saved to a unique directory.
    out=Path(tempfile.mkdtemp(prefix="FIT-QA-RESULT-",dir=HERE))
    suite=unittest.defaultTestLoader.discover(str(HERE/"tests"))
    stream=io.StringIO()
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    report={"tool_version":__version__,"utc":datetime.now(timezone.utc).isoformat(),
            "os":platform.system(),"os_release":platform.release(),"python":platform.python_version(),
            "test_results":{"run":result.testsRun,"passed":result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),
                            "failures":len(result.failures),"errors":len(result.errors),"skipped":len(result.skipped)},
            "scope":"synthetic data only"}
    try:report["smoke"]=smoke()
    except Exception as exc:report["smoke"]={"status":"failed","error_type":type(exc).__name__}
    smoke_ok=all(report["smoke"].get(k,{}).get("status")=="passed" for k in ("scan","exports","source_unchanged"))
    gui=report["smoke"].get("gui",{}).get("status")
    report["overall"]="PASS" if result.wasSuccessful() and smoke_ok and gui=="passed" else "PASS_CORE_GUI_PENDING" if result.wasSuccessful() and smoke_ok and gui=="skipped" else "FAIL"
    with (out/"QA_REPORT.json").open("x",encoding="utf-8") as f:json.dump(report,f,indent=2,ensure_ascii=True)
    # Per-test diagnostics contain only QA data; inspect before sharing.
    with (out/"QA_TEST_LOG.txt").open("x",encoding="utf-8") as f:f.write(stream.getvalue())
    print("QA RESULT:",report["overall"]);print("Tests:",report["test_results"]);print("Report:",out/"QA_REPORT.json")
    return 0 if report["overall"]=="PASS" else 2 if report["overall"]=="PASS_CORE_GUI_PENDING" else 1

if __name__=="__main__":
    raise SystemExit(main())
