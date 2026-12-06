#!/usr/bin/env python3
"""Mirror compact public catalog indexes to the external Insu vault, without deleting old files."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from common import CATALOG_DIR, vault_root


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".terms-", delete=False) as f:
        f.write(data)
        temp = Path(f.name)
    os.replace(temp, path)


def main() -> int:
    root = vault_root()
    if root is None:
        raise SystemExit("external data vault is not mounted; keeping catalog local and skipping publish")
    dest = root / "services" / "insu" / "data" / "terms_work" / "catalogs"
    files = sorted(CATALOG_DIR.glob("*.json")) + sorted((CATALOG_DIR / "toc").glob("*.json"))
    if not files:
        raise SystemExit("no terms catalogs found")

    entries = []
    for source in files:
        # Fail before mirroring if a partial or malformed catalog would replace a good copy.
        json.loads(source.read_text(encoding="utf-8"))
        data = source.read_bytes()
        rel = Path("toc") / source.name if source.parent.name == "toc" else Path(source.name)
        target = dest / rel
        atomic_write(target, data)
        entries.append({"path": rel.as_posix(), "sha256": digest(data), "bytes": len(data)})

    manifest = {
        "schema": "letsinsu.terms_catalog_vault_manifest.v1",
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "local data/terms; original PDFs remain in terms_work/raw",
        "files": entries,
    }
    atomic_write(dest / "manifest.json", (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode())
    print(f"mirrored {len(entries)} catalog files ({sum(x['bytes'] for x in entries):,} bytes) to {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
