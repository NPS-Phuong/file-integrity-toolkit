from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import scan, compare
from .report import export

def main(argv=None):
    parser = argparse.ArgumentParser(description="Offline read-only SHA-256 file inventory")
    parser.add_argument("root", nargs="?", help="Folder to scan; omit to open desktop interface")
    parser.add_argument("--output", help="Existing report folder outside scan root")
    parser.add_argument("--baseline", help="Compare against a previously exported complete manifest")
    args = parser.parse_args(argv)
    if not args.root:
        from .gui import launch
        launch(); return 0
    try:
        if not args.output:
            parser.error("--output is required in CLI mode")
        report = scan(args.root)
        verification = None
        if args.baseline:
            with Path(args.baseline).open(encoding="utf-8") as f:
                verification = compare(json.load(f), report)
        out = export(report, args.root, args.output, verification)
        print(f"Report: {out}")
        print(json.dumps({"complete":report["complete"], "counts":report["counts"], "duplicate_groups":len(report["duplicate_groups"])}, ensure_ascii=True))
        if not report["complete"]:
            return 2
        if verification and any(verification[k] for k in ("changed","missing","new")):
            return 3
        return 0
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"Error: {e}", file=sys.stderr); return 1

if __name__ == "__main__":
    raise SystemExit(main())
