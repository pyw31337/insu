#!/usr/bin/env python3
"""공시실 문서 대량 수집(초기 1회용). 볼트·git·외부 서비스를 쓰지 않고 로컬 폴더에만 저장한다(RULE #79).

- 보험사마다 한 줄기씩 동시에 받되, 한 보험사에는 최소 2초 간격으로만 요청한다. robots.txt 를 지킨다.
- 순서: 판매 중(약관 → 요약서 → 방법서) → 판매중지 상품의 마지막 판매분(약관 → 요약서).
- 차단 신호(401·403·429, 빈 응답)나 연속 실패가 나오면 그 보험사만 이번 실행에서 멈춘다. 우회하지 않는다.
- 문서 1건마다 state/<보험사>.jsonl 에 기록하므로 언제 꺼져도 그 자리에서 이어진다.
- --text-only: PDF 는 글자를 뽑는 동안만 임시로 두고 남기지 않는다. 글자는 .txt.gz 로 압축해 둔다.
  주소·해시·크기·받은 시각은 똑같이 기록하므로 공시가 살아 있는 동안은 다시 받을 수 있다. 이미 받은 PDF 는 지우지 않는다.
- 디스크 여유가 --min-free-gb 아래로 내려가면 전체를 멈춘다.

사용: python3 scripts/insu/terms/bulk_fetch.py --out <폴더> [--insurer insurer-001] [--stage 1|2] [--limit N]
      python3 scripts/insu/terms/bulk_fetch.py --out <폴더> --status
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import sys
import threading
import urllib.error
from collections import Counter
from pathlib import Path

OUT = Path(sys.argv[sys.argv.index("--out") + 1]).expanduser().resolve() if "--out" in sys.argv else None
if OUT:   # common 이 볼트 경로를 찾지 않도록 불러오기 전에 정한다
    os.environ["INSU_TERMS_WORK_DIR"] = str(OUT)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from adapters import PAUSED, download_spec, resolve_doc  # noqa: E402
from common import BLOCKED_SOURCES, CATALOG_DIR, DOCS_BLOCKED, PoliteClient, Throttled, now_iso  # noqa: E402
from fetch_terms import pdf_to_pages  # noqa: E402

STAGES = {1: ("terms", "summary", "method"), 2: ("terms", "summary")}
MAX_CONSECUTIVE = 8
_print = threading.Lock()
_extract = threading.Semaphore(3)   # 글자 추출은 CPU를 많이 쓴다. 쓰는 사람이 있는 컴퓨터라 동시에 3개까지만


def log(msg: str) -> None:
    with _print:
        print(f"{now_iso()} {msg}", flush=True)


def plan(versions: list[dict], stages=(1, 2)) -> list[tuple[int, str, dict]]:
    """받을 문서 목록 [(단계, 종류, 버전)]. 이미 원문이 있는 것은 뺀다."""
    latest: dict[str, dict] = {}
    for v in versions:
        p = v.get("product_code") or v["product_name"]
        if p not in latest or (v.get("sale_start") or "") > (latest[p].get("sale_start") or ""):
            latest[p] = v
    groups = {1: [v for v in versions if v.get("on_sale")],
              2: [v for v in latest.values() if not v.get("on_sale")]}
    out = []
    for stage in stages:
        rows = sorted(groups[stage], key=lambda v: v.get("sale_start") or "", reverse=True)
        for kind in STAGES[stage]:
            out += [(stage, kind, v) for v in rows
                    if (v.get("docs") or {}).get(kind) and not (v.get("fetched") or {}).get(kind)]
    return out


def read_state(path: Path) -> tuple[dict, Counter, dict]:
    """(받은 것, 실패 횟수, 문서주소→결과). 끊겨서 잘린 마지막 줄은 무시한다."""
    done, fails, by_doc = {}, Counter(), {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            key = (r["id"], r["kind"])
            if r.get("sha256"):
                done[key] = r
                by_doc[r["doc"]] = r
            else:
                fails[key] += 1
    return done, fails, by_doc


def blocked_signal(e: Exception) -> bool:
    return isinstance(e, (Throttled, PermissionError)) or \
        (isinstance(e, urllib.error.HTTPError) and e.code in (401, 403, 429))


def is_pdf(blob: bytes) -> bool:
    """PDF 머리표 앞에 다른 글자가 조금 붙은 파일도 규격상 정상이다(앞 1KB 안)."""
    return b"%PDF-" in blob[:1024]


def save_text(sha: str, text: str, packed: bool) -> None:
    """글자를 저장한다. 끊겨도 반쪽 파일이 남지 않게 임시 이름으로 쓰고 바꾼다."""
    plain = OUT / "text" / f"{sha}.txt"
    if not packed:
        plain.write_text(text, encoding="utf-8")
        return
    if plain.exists():
        return
    dest = OUT / "text" / f"{sha}.txt.gz"
    tmp = dest.with_name(f"{sha}.{threading.get_ident()}.part")
    tmp.write_bytes(gzip.compress(text.encode("utf-8"), 6, mtime=0))
    tmp.replace(dest)


def free_gb(path: Path) -> float:
    return shutil.disk_usage(path).free / 1e9


def run_insurer(iid: str, args, stop: threading.Event, client=None) -> dict:
    cat = json.loads((CATALOG_DIR / f"{iid}.json").read_text(encoding="utf-8"))
    state = OUT / "state" / f"{iid}.jsonl"
    done, fails, by_doc = read_state(state)
    todo = [(s, k, v) for s, k, v in plan(cat["versions"], args.stage or (1, 2))
            if (v["id"], k) not in done and fails[(v["id"], k)] < 2]
    if args.limit:
        todo = todo[:args.limit]
    client = client or PoliteClient(min_interval=args.interval)
    log(f"[{cat['insurer']}] 시작 — 남은 {len(todo)}건")
    n = Counter()
    streak = empty = 0
    cut = state.exists() and state.stat().st_size and not state.read_bytes().endswith(b"\n")
    with state.open("a", encoding="utf-8") as fh:
        if cut:   # 전원이 꺼져 잘린 줄 뒤에 새 기록이 붙지 않게
            fh.write("\n")
        for stage, kind, v in todo:
            if stop.is_set():
                break
            if free_gb(OUT) < args.min_free_gb:
                log(f"디스크 여유가 {args.min_free_gb}GB 아래라 전체를 멈춤")
                stop.set()
                break
            doc = v["docs"][kind]
            if isinstance(doc, str):
                doc = {"url": (cat.get("base") or "") + doc}
            dkey = hashlib.sha1(json.dumps(doc, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            row = {"id": v["id"], "kind": kind, "stage": stage, "doc": dkey, "at": now_iso()}
            try:
                if dkey in by_doc:
                    row.update({k: by_doc[dkey][k] for k in ("sha256", "bytes", "pages", "text_chars")})
                else:
                    url, body, headers = download_spec(resolve_doc(client, doc))
                    _, hdr, blob = client.request(url, data=body, headers=headers, timeout=120)
                    if not blob:
                        # 서버에 0바이트로 올라간 파일이 있다(라이나 R03179). 한 번은 그 문서 탓으로 보고 넘어가되,
                        # 바로 다음 문서도 비어 있으면 요청 제한으로 보고 멈춘다.
                        empty += 1
                        if empty >= 2:
                            raise Throttled("빈 응답이 이어짐")
                        raise ValueError("빈 파일(0B)")
                    empty = 0
                    if not is_pdf(blob):
                        raise ValueError(f"PDF 아님({hdr.get('Content-Type')}, {len(blob)}B)")
                    sha = hashlib.sha256(blob).hexdigest()
                    dest = kept = OUT / "raw" / f"{sha}.pdf"
                    if args.text_only and not kept.exists():
                        dest = OUT / "tmp" / f"{sha}.{iid}.pdf"
                        dest.write_bytes(blob)
                    elif not dest.exists():
                        tmp = dest.with_name(f"{sha}.{iid}.part")
                        tmp.write_bytes(blob)
                        tmp.replace(dest)
                    try:
                        with _extract:
                            pages = pdf_to_pages(dest)
                    except Exception as e:  # noqa: BLE001 — 글자 추출은 나중에 다시 할 수 있다. 기록에 남긴다
                        pages = []
                        row["extract_error"] = f"{type(e).__name__}: {str(e)[:120]}"
                    finally:
                        if dest != kept:   # 이번에 만든 임시 파일만 지운다
                            dest.unlink(missing_ok=True)
                    text = "\f".join(pages)
                    save_text(sha, text, args.text_only)
                    if args.text_only and not kept.exists():
                        row["pdf_kept"] = False
                    row.update(sha256=sha, bytes=len(blob), pages=len(pages), text_chars=len(text))
                by_doc[dkey] = row
                n["받음"] += 1
                streak = 0
            except Exception as e:  # noqa: BLE001 — 실패도 기록하고 넘어간다
                row["error"] = f"{type(e).__name__}: {str(e)[:160]}"
                n["실패"] += 1
                streak += 1
                if blocked_signal(e) or streak >= MAX_CONSECUTIVE:
                    # 차단은 문서 탓이 아니므로 실패 횟수로 세지 않는다
                    if not blocked_signal(e):
                        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                    log(f"[{cat['insurer']}] 멈춤 — {row['error']}")
                    n["멈춤"] = 1
                    break
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            if (n["받음"] + n["실패"]) % 100 == 0:
                log(f"[{cat['insurer']}] {n['받음'] + n['실패']}/{len(todo)} · 실패 {n['실패']}")
    log(f"[{cat['insurer']}] 끝 — {dict(n)}")
    return dict(n)


def targets(only: list[str] | None) -> list[str]:
    ids = only or sorted(p.stem for p in CATALOG_DIR.glob("insurer-*.json"))
    return [i for i in ids if i not in PAUSED and i not in DOCS_BLOCKED and i not in BLOCKED_SOURCES]


def status() -> None:
    total = Counter()
    for iid in targets(None):
        cat = json.loads((CATALOG_DIR / f"{iid}.json").read_text(encoding="utf-8"))
        done, fails, _ = read_state(OUT / "state" / f"{iid}.jsonl")
        cells = []
        for stage in (1, 2):
            keys = {(v["id"], k) for _, k, v in plan(cat["versions"], (stage,))}
            got, bad = len(keys & set(done)), sum(1 for k in keys if k not in done and fails[k])
            total[f"{stage}받음"] += got
            total[f"{stage}전체"] += len(keys)
            total[f"{stage}실패"] += bad
            cells.append(f"{'판매중' if stage == 1 else '판매중지'} {got}/{len(keys)}(실패 {bad})")
        print(f"{cat['insurer']}: " + " · ".join(cells))
    raw = list((OUT / "raw").glob("*.pdf"))
    print(f"합계 판매중 {total['1받음']}/{total['1전체']}(실패 {total['1실패']}) · "
          f"판매중지 {total['2받음']}/{total['2전체']}(실패 {total['2실패']}) · "
          f"PDF {len(raw)}개 {sum(p.stat().st_size for p in raw) / 1e9:.1f}GB · 디스크 여유 {free_gb(OUT):.0f}GB")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--insurer", action="append")
    ap.add_argument("--stage", type=int, action="append", choices=[1, 2])
    ap.add_argument("--limit", type=int, default=0, help="보험사당 최대 건수(0=전부)")
    ap.add_argument("--interval", type=float, default=2.0)
    ap.add_argument("--min-free-gb", type=float, default=25.0)
    ap.add_argument("--text-only", action="store_true", help="PDF 를 남기지 않고 글자와 기록만 저장")
    ap.add_argument("--status", action="store_true")
    args = ap.parse_args()
    for d in ("raw", "text", "state", "tmp"):
        (OUT / d).mkdir(parents=True, exist_ok=True)
    if args.status:
        status()
        return 0
    import fcntl
    lock = (OUT / "bulk.lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("이미 실행 중")
        return 0
    for f in (OUT / "tmp").glob("*.pdf"):   # 꺼지면서 남은 임시 파일
        f.unlink()
    stop = threading.Event()

    def guarded(i: str) -> None:
        try:
            run_insurer(i, args, stop)
        except Exception as e:  # noqa: BLE001 — 한 곳의 오류가 다른 보험사를 멈추지 않게
            log(f"[{i}] 오류로 중단 {type(e).__name__}: {e}")

    threads = [threading.Thread(target=guarded, args=(i,)) for i in targets(args.insurer)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    status()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
