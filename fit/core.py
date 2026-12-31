"""Read-only file inspection. Reports contain relative paths, never file contents."""
from __future__ import annotations
import hashlib
import os
import stat
import threading
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

SCHEMA = 1
CHUNK = 1024 * 1024
REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)

class Cancelled(Exception):
    pass

@dataclass
class Entry:
    path: str
    size: int | None = None
    sha256: str | None = None
    status: str = "ok"
    detail: str = ""

def is_link(st: os.stat_result) -> bool:
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & REPARSE)

def signature(st: os.stat_result) -> tuple:
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns

def check_cancel(cancel: threading.Event | None):
    if cancel is not None and cancel.is_set():
        raise Cancelled()

def hash_file(path: Path, expected: os.stat_result, cancel: threading.Event | None) -> str:
    # O_NOFOLLOW protects the last component on supporting systems. Recheck
    # opened file identity and final path metadata; not a security sandbox.
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as handle:
        initial = os.fstat(handle.fileno())
        if not stat.S_ISREG(initial.st_mode) or signature(initial) != signature(expected):
            raise OSError("File changed before hashing")
        digest = hashlib.sha256()
        while True:
            check_cancel(cancel)
            block = handle.read(CHUNK)
            if not block:
                break
            digest.update(block)
        if signature(os.fstat(handle.fileno())) != signature(initial):
            raise OSError("File changed during hashing")
    final = path.lstat()
    if is_link(final) or signature(final) != signature(expected):
        raise OSError("File changed after hashing")
    return digest.hexdigest()

def scan(root: str | Path, cancel: threading.Event | None = None,
         progress: Callable[[int, str], None] | None = None) -> dict:
    requested = Path(root).expanduser().absolute()
    if is_link(requested.lstat()):
        raise ValueError("Root must not be a symlink or reparse point")
    root = requested.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Root must be a directory")
    entries: list[Entry] = []
    stack = [root]
    cancelled = False

    def append(e: Entry):
        entries.append(e)
        if progress:
            progress(len(entries), e.path)

    try:
        while stack:
            check_cancel(cancel)
            folder = stack.pop()
            relfolder = folder.relative_to(root).as_posix()
            try:
                st = folder.lstat()
                if is_link(st) or not stat.S_ISDIR(st.st_mode):
                    append(Entry(relfolder, status="skipped", detail="Link or non-directory"))
                    continue
                with os.scandir(folder) as items:
                    children = []
                    for item in items:
                        check_cancel(cancel)
                        children.append(item)
                    children.sort(key=lambda i: i.name)
            except OSError as exc:
                append(Entry(relfolder, status="error", detail=type(exc).__name__))
                continue
            for item in children:
                check_cancel(cancel)
                p = Path(item.path)
                rel = p.relative_to(root).as_posix()
                try:
                    st = p.lstat()
                    if is_link(st):
                        append(Entry(rel, status="skipped", detail="Symlink/reparse point"))
                    elif stat.S_ISDIR(st.st_mode):
                        stack.append(p)
                    elif not stat.S_ISREG(st.st_mode):
                        append(Entry(rel, status="skipped", detail="Not a regular file"))
                    else:
                        try:
                            h = hash_file(p, st, cancel)
                            append(Entry(rel, st.st_size, h))
                        except OSError as exc:
                            # Deliberately avoid absolute paths in exception text.
                            reason = str(exc) if exc.errno is None and str(exc).startswith("File changed ") else type(exc).__name__
                            append(Entry(rel, st.st_size, status="error", detail=reason))
                except OSError as exc:
                    append(Entry(rel, status="error", detail=type(exc).__name__))
    except Cancelled:
        cancelled = True

    entries.sort(key=lambda e: e.path)
    groups = defaultdict(list)
    for e in entries:
        if e.status == "ok":
            groups[(e.size, e.sha256)].append(e.path)
    duplicates = [{"size": size, "sha256": digest, "paths": paths,
                   "logical_redundant_bytes": size * (len(paths) - 1)}
                  for (size, digest), paths in sorted(groups.items()) if len(paths) > 1]
    counts = {s: sum(e.status == s for e in entries) for s in ("ok", "error", "skipped")}
    return {"schema": SCHEMA, "algorithm": "SHA-256",
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "complete": not cancelled and counts["error"] == 0 and counts["skipped"] == 0,
            "cancelled": cancelled, "counts": counts,
            "total_hashed_bytes": sum(e.size or 0 for e in entries if e.status == "ok"),
            "duplicate_groups": duplicates, "entries": [asdict(e) for e in entries]}

def _manifest_index(report: dict) -> dict:
    if (not isinstance(report, dict) or type(report.get("schema")) is not int
            or report["schema"] != SCHEMA or report.get("algorithm") != "SHA-256"
            or report.get("complete") is not True or report.get("cancelled") is not False):
        raise ValueError("Manifest must be a complete SHA-256 scan (schema 1)")
    entries = report.get("entries")
    if not isinstance(entries, list):
        raise ValueError("Invalid manifest entries")
    counts = report.get("counts")
    if not isinstance(counts, dict) or any(type(counts.get(k)) is not int for k in ("ok", "error", "skipped")) or counts != {"ok": len(entries), "error": 0, "skipped": 0}:
        raise ValueError("Manifest counts are inconsistent")
    result = {}
    for e in entries:
        if not isinstance(e, dict):
            raise ValueError("Invalid manifest entry")
        p, n, digest = e.get("path"), e.get("size"), e.get("sha256")
        if (not isinstance(p, str) or not p or "\x00" in p or p in result
                or any(part in ("", ".", "..") for part in p.split("/"))
                or e.get("status") != "ok" or type(n) is not int or n < 0
                or not isinstance(digest, str) or len(digest) != 64
                or any(c not in "0123456789abcdef" for c in digest)):
            raise ValueError("Invalid manifest entry")
        result[p] = (n, digest)
    total = report.get("total_hashed_bytes")
    if type(total) is not int or total != sum(n for n, _ in result.values()):
        raise ValueError("Manifest total size is inconsistent")
    return result

def compare(baseline: dict, current: dict) -> dict:
    # Never use paths from an imported manifest to open or modify files.
    a, b = _manifest_index(baseline), _manifest_index(current)
    return {"unchanged": sorted(p for p in a.keys() & b.keys() if a[p] == b[p]),
            "changed": sorted(p for p in a.keys() & b.keys() if a[p] != b[p]),
            "missing": sorted(a.keys() - b.keys()), "new": sorted(b.keys() - a.keys())}
