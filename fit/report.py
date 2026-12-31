"""CSV, JSON, and simple genuine XLSX export without external dependencies."""
from __future__ import annotations
import csv
import json
import re
import uuid
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from xml.sax.saxutils import escape

COLS = ("path", "size", "sha256", "status", "detail", "duplicate_group")

def rows(report):
    groups = {p: i for i, g in enumerate(report["duplicate_groups"], 1) for p in g["paths"]}
    yield COLS
    for e in report["entries"]:
        yield tuple(e[k] for k in COLS[:-1]) + (groups.get(e["path"], ""),)

def safe_csv(value):
    # Prevent spreadsheet formula injection while preserving raw path in JSON.
    if isinstance(value, str) and (value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n"))):
        return "'" + value
    return "" if value is None else value

def xml_text(s):
    # Excel uses UTF-16 code units for its cell length limit. Avoid splitting
    # a surrogate pair and preserve literal OOXML escape-looking text.
    val = re.sub(r"[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "\ufffd", str(s))
    val = val.encode("utf-16-le")[:65534].decode("utf-16-le", errors="ignore")
    val = re.sub(r"_(?=[xX][0-9A-Fa-f]{4}_)", "_x005F_", val)
    return escape(val)

def write_xlsx(path, report):
    # XLSX stores every path/string as inlineStr, never as a formula.
    # Split at Excel's row limit. ZIP entries are streamed.
    sheets = max(1, (len(report["entries"]) + 1048574) // 1048575)
    xmlns = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    rel = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    pkg = 'http://schemas.openxmlformats.org/package/2006/relationships'
    with ZipFile(path, "x", ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' + ''.join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1,sheets+1)) + '</Types>')
        z.writestr("_rels/.rels", f'<Relationships xmlns="{pkg}"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{xmlns}" xmlns:r="{rel}"><sheets>' + ''.join(f'<sheet name="Inventory {i}" sheetId="{i}" r:id="rId{i}"/>' for i in range(1,sheets+1)) + '</sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", f'<Relationships xmlns="{pkg}">' + ''.join(f'<Relationship Id="rId{i}" Type="{rel}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1,sheets+1)) + '</Relationships>')
        it = iter(rows(report)); heading = next(it)
        def row_xml(vals, idx):
            cells = []
            for j, val in enumerate(vals):
                ref = chr(65+j) + str(idx)
                if isinstance(val, int) and abs(val) <= 999999999999999:
                    cells.append(f'<c r="{ref}"><v>{val}</v></c>')
                else:
                    cells.append(f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{xml_text("" if val is None else val)}</t></is></c>')
            return f'<row r="{idx}">' + ''.join(cells) + '</row>'
        for i in range(1, sheets+1):
            with z.open(f"xl/worksheets/sheet{i}.xml", "w", force_zip64=True) as f:
                f.write(f'<worksheet xmlns="{xmlns}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols><col min="1" max="1" width="55" customWidth="1"/><col min="2" max="2" width="16" customWidth="1"/><col min="3" max="3" width="68" customWidth="1"/><col min="4" max="6" width="22" customWidth="1"/></cols><sheetData>'.encode())
                f.write(row_xml(heading, 1).encode())
                last = 1
                for idx in range(2, 1048577):
                    val = next(it, None)
                    if val is None:
                        break
                    f.write(row_xml(val, idx).encode()); last = idx
                f.write(f'</sheetData><autoFilter ref="A1:F{last}"/></worksheet>'.encode())

def export(report, scanned_root, parent, verification=None):
    root = Path(scanned_root).resolve(strict=True)
    parent = Path(parent).resolve(strict=True)
    if not parent.is_dir():
        raise ValueError("Report destination must be a directory")
    if parent == root or root in parent.parents:
        raise ValueError("Select an output folder outside the scanned folder")
    # Unique new directory; never overwrite any existing file.
    out = parent / ("FIT-report-" + uuid.uuid4().hex[:12])
    out.mkdir(exist_ok=False)
    with (out / "manifest.json").open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=True, indent=2)
    with (out / "inventory.csv").open("x", encoding="utf-8-sig", errors="backslashreplace", newline="") as f:
        writer = csv.writer(f)
        for vals in rows(report):
            writer.writerow([safe_csv(v) for v in vals])
    with (out / "duplicates.csv").open("x", encoding="utf-8-sig", errors="backslashreplace", newline="") as f:
        w=csv.writer(f); w.writerow(["group","size","sha256","path","logical_redundant_bytes_group"])
        for i,g in enumerate(report["duplicate_groups"],1):
            for k,p in enumerate(g["paths"]):
                w.writerow([i,g["size"],g["sha256"],safe_csv(p),g["logical_redundant_bytes"] if k==0 else ""])
    write_xlsx(out / "inventory.xlsx", report)
    if verification is not None:
        with (out / "verification.json").open("x", encoding="utf-8") as f:
            json.dump(verification, f, ensure_ascii=True, indent=2)
    # A marker written last differentiates a successful export from partial files.
    with (out / "EXPORT_COMPLETE.json").open("x", encoding="utf-8") as f:
        json.dump({"export_complete": True, "scan_complete": report["complete"],
                   "verified": verification is not None}, f, indent=2)
    return out
