"""Verify public D04 inventory and the permitted differences from the handoff."""
from pathlib import Path
import sys

from verify_revision_manifest import load_manifest, verify_files


PUBLIC_NOTICES = {"README.md", "C08_runtime_geocoding.md", "regional_prediction_notes.md"}


def verify():
    repo = Path(__file__).resolve().parents[1]
    root = repo / "deliverables/D/D04"
    snapshot = load_manifest(repo / "docs/D04_PUBLIC_SNAPSHOT_20261206.json")
    # The original inventory and all data digests stay fixed. Only the three
    # existing public notices received the updated map link on 12/23.
    links = load_manifest(repo / "docs/D04_PUBLIC_NOTICES_20261223.json")["files"]
    if set(links) != PUBLIC_NOTICES or not PUBLIC_NOTICES <= set(snapshot["files"]):
        raise ValueError("unexpected D04 notice changes")
    files = {**snapshot["files"], **links}
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*")
              if p.is_symlink() or not p.is_dir()}
    if actual != set(files):
        raise ValueError(f"file inventory differs: {sorted(actual ^ set(files))}")
    verify_files(root, files)
    if snapshot["original_manifest_sha256"] != files["manifest.json"]:
        raise ValueError("original manifest digest differs")
    original = load_manifest(root / "manifest.json")["sha256"]
    if set(original) | {"manifest.json"} != actual:
        raise ValueError("original and public inventories differ")
    changed = {name for name, digest in original.items() if digest != files[name]}
    if changed != PUBLIC_NOTICES or set(snapshot["changed_public_documents"]) != changed:
        raise ValueError(f"unexpected original/public differences: {sorted(changed)}")
    print(f"PASS: {len(files)} public D04 files; only three handoff notices differ")


if __name__ == "__main__":
    try:
        verify()
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        sys.exit(f"FAIL: {exc}")
