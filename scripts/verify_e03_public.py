"""Verify the public E03 checkout against its dated snapshot."""
import hashlib
import json
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
snapshot = root / "docs/E03_PUBLIC_SNAPSHOT_20261205.json"
expected = json.loads(snapshot.read_text(encoding="utf-8"))["sha256"]
tracked = subprocess.check_output(
    ["git", "ls-files", "-z", "--", "deliverables/E/E03"], cwd=root
).decode().split("\0")
actual = {
    path: hashlib.sha256((root / path).read_bytes()).hexdigest()
    for path in tracked if path and (root / path).is_file()
}
errors = sorted(p for p in actual.keys() | expected.keys() if actual.get(p) != expected.get(p))
if errors:
    raise SystemExit("E03 snapshot mismatch: " + ", ".join(errors))
print(f"PASS: {len(actual)} public E03 files")
