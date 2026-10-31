"""Read-only package hash verification; does not rewrite original validation/seals."""

import hashlib, json
from pathlib import Path

root = Path(__file__).resolve().parents[2] / "data/synthetic/mvp1"
for version in ["v1", "v1.1"]:
    manifest = json.loads((root / version / "manifest.json").read_text())
    mapping = manifest.get("files", {})
    if not mapping:
        raise SystemExit("Manifest hash layout not recognized; no preservation claim")
    bad = [
        name
        for name, h in mapping.items()
        if hashlib.sha256((root / version / name).read_bytes()).hexdigest() != h
    ]
    print(
        version,
        "PASS" if not bad else "FAIL",
        len(mapping),
        "manifest file hashes checked",
    )
    if bad:
        raise SystemExit("Package hash mismatch")
