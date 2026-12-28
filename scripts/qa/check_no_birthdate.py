#!/usr/bin/env python3
"""공개 코드/번들에 생년월일 값이 남았는지 검사한다. 출력은 파일:라인만."""
import pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
TARGETS = [ROOT / "scripts", ROOT / "data/site", ROOT / "data/insu/compare_public", ROOT / ".github/workflows"]
PATTERNS = [re.compile(r"생년월일\s*\(?\d{4}-\d{2}-\d{2}"), re.compile(r'"birth"\s*:\s*"\d{8}"'), re.compile(r'^BIRTH\s*=.*"\d{4}"')]
hits = 0
for base in TARGETS:
    if not base.exists():
        continue
    for p in sorted(base.rglob("*")):
        if not p.is_file() or p.resolve() == pathlib.Path(__file__).resolve():
            continue
        try:
            lines = p.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        for i, line in enumerate(lines, 1):
            if any(pat.search(line) for pat in PATTERNS):
                print(f"{p.relative_to(ROOT)}:{i}")
                hits += 1
sys.exit(1 if hits else 0)
