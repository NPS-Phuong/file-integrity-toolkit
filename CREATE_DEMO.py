"""Create a new, entirely synthetic demo folder; never overwrite existing data."""
from pathlib import Path
import tempfile
base = Path(tempfile.mkdtemp(prefix="FIT-demo-", dir=Path.cwd()))
source = base / "input"
output = base / "output"
source.mkdir()
output.mkdir()
for name, data in {
    "sample-a.txt": b"synthetic duplicate\n",
    "sample-b.txt": b"synthetic duplicate\n",
    "different.txt": b"synthetic distinct\n",
    "empty.txt": b"",
    "Tiếng Việt.txt": "Du lieu thu nghiem\n".encode("utf-8"),
}.items():
    with (source/name).open("xb") as f:
        f.write(data)
print(f"Scan folder: {source}")
print(f"Output folder: {output}")
