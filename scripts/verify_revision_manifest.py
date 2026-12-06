"""Verify the files mapping of a documentation revision against the current checkout."""
import argparse
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import sys


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key: {key}")
        result[key] = value
    return result


def load_manifest(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def verify_files(root, files):
    if not isinstance(files, dict) or not files:
        raise ValueError("expected a nonempty files mapping")
    for name, expected in files.items():
        relative = Path(name)
        if (not relative.parts or relative.is_absolute() or ".." in relative.parts
                or relative.as_posix() != name or chr(92) in name
                or PureWindowsPath(name).drive or ".git" in relative.parts):
            raise ValueError(f"invalid relative path: {name!r}")
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise ValueError(f"invalid SHA-256: {name}")
        path = root / relative
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError(f"not a regular checkout file: {name}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"SHA-256 mismatch: {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    try:
        files = load_manifest(args.manifest)["files"]
        verify_files(Path.cwd().resolve(), files)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        sys.exit(f"FAIL: {exc}")
    print(f"PASS: {len(files)} files match {args.manifest}")
