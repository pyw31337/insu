#!/usr/bin/env python3
"""렛츠인슈 약관 원문 텍스트 Cloudflare R2 저장소.

2026-12-18: `insu-archive` 브랜치가 텍스트 8,867건(628MB)으로 커지자
`git fetch --depth 1` 조차 HTTP 413 으로 막혔다. 그래서 원문 텍스트의 본 저장소를
Cloudflare R2 버킷 `letsinsu-text` 로 옮긴다(GitHub 브랜치는 레거시 읽기 전용).

- 저장 키: `archive/document_text/<sha256>.txt`
- 공개 읽기: `https://pub-20fe4e60828440bda576eb7483739b9a.r2.dev/archive/document_text/<sha256>.txt`
- 쓰기: Cloudflare API 토큰(`.cf_r2_token`, 환경변수 `CF_R2_TOKEN`/`CLOUDFLARE_R2_TOKEN`/`CLOUDFLARE_API_TOKEN`)
- 레거시: `https://raw.githubusercontent.com/pyw31337/insu/insu-archive/insu/document_text/<sha256>.txt`

사용(검증)
    python3 scripts/insu/r2_archive.py --verify
    python3 scripts/insu/r2_archive.py --upload-dir <dir>     # 디렉터리의 *.txt 를 새 키만 올린다
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "data" / "insu_document_index.json"

DEFAULT_ACCOUNT_ID = "219da05ef86405073e2fa53d350a7716"
DEFAULT_BUCKET = "letsinsu-text"
DEFAULT_PREFIX = "archive/document_text"
DEFAULT_PUBLIC_BASE = "https://pub-20fe4e60828440bda576eb7483739b9a.r2.dev/archive/document_text"
LEGACY_RAW_BASE = "https://raw.githubusercontent.com/pyw31337/insu/insu-archive/insu/document_text"

API_ROOT = "https://api.cloudflare.com/client/v4"

_lock = threading.Lock()
_rate_lock = threading.Lock()
_next_allowed = [0.0]
_tls = threading.local()


def _pace() -> None:
    """Cloudflare API 레이트리밋(약 1,200회/5분 = 4회/초)에 걸리지 않게 요청 간격을 둔다."""
    try:
        interval = float(os.environ.get("R2_API_MIN_INTERVAL", "0.32"))
    except ValueError:
        interval = 0.32
    if interval <= 0:
        return
    with _rate_lock:
        now = time.monotonic()
        if now < _next_allowed[0]:
            wait = _next_allowed[0] - now
            _next_allowed[0] += interval
        else:
            wait = 0.0
            _next_allowed[0] = now + interval
    if wait > 0:
        time.sleep(wait)


def _session():
    """스레드별 requests.Session(연결 재사용) — 없으면 urllib 로 넘어간다."""
    try:
        import requests  # noqa: PLC0415
    except Exception:  # noqa: BLE001
        return None
    s = getattr(_tls, "session", None)
    if s is None:
        s = requests.Session()
        s.headers.update({"User-Agent": "letsinsu-r2-archive/1.0"})
        _tls.session = s
    return s


def account_id() -> str:
    return (os.environ.get("CF_ACCOUNT_ID") or DEFAULT_ACCOUNT_ID).strip()


def bucket() -> str:
    return (os.environ.get("INSU_R2_BUCKET") or DEFAULT_BUCKET).strip()


def prefix() -> str:
    return (os.environ.get("INSU_R2_PREFIX") or DEFAULT_PREFIX).strip().strip("/")


def public_base() -> str:
    return (os.environ.get("INSU_R2_PUBLIC_BASE") or DEFAULT_PUBLIC_BASE).rstrip("/")


def public_url(sha: str) -> str:
    return f"{public_base()}/{sha}.txt"


def legacy_url(sha: str) -> str:
    return f"{LEGACY_RAW_BASE}/{sha}.txt"


def object_key(sha: str) -> str:
    return f"{prefix()}/{sha}.txt"


def api_token() -> str:
    """Cloudflare API 토큰 — 환경변수 우선, 없으면 워크스페이스 파일."""
    for name in ("CF_R2_TOKEN", "CLOUDFLARE_R2_TOKEN", "CLOUDFLARE_API_TOKEN", "CF_API_TOKEN"):
        v = (os.environ.get(name) or "").strip()
        if v:
            return v
    for p in (Path("/workspace/.cf_r2_token"), ROOT / ".cf_r2_token", Path.home() / ".cf_r2_token"):
        try:
            v = p.read_text(encoding="utf-8").strip()
            if v:
                return v
        except OSError:
            continue
    return ""


def available() -> bool:
    return bool(api_token())


def _api(method: str, sub: str, data: bytes | None = None, ctype: str | None = None,
         timeout: int = 120) -> dict:
    """R2 오브젝트 API 호출. 429/5xx 는 잠시 쉬고 다시 시도한다."""
    token = api_token()
    if not token:
        raise RuntimeError("Cloudflare R2 토큰이 없습니다 (.cf_r2_token 또는 CF_R2_TOKEN)")
    url = f"{API_ROOT}/accounts/{account_id()}/r2/buckets/{bucket()}/{sub}"
    headers = {"Authorization": f"Bearer {token}"}
    if ctype:
        headers["Content-Type"] = ctype
    last: Exception | None = None
    sess = _session()
    for attempt in range(10):
        _pace()
        try:
            if sess is not None:
                r = sess.request(method, url, data=data, headers=headers, timeout=timeout)
                code, body = r.status_code, r.content
            else:
                req = urllib.request.Request(url, data=data, method=method, headers=headers)
                try:
                    with urllib.request.urlopen(req, timeout=timeout) as resp:
                        code, body = resp.status, resp.read()
                except urllib.error.HTTPError as e:
                    code, body = e.code, e.read()
            if code == 200:
                if not body:
                    return {"success": True}
                return json.loads(body)
            payload = body[:400].decode("utf-8", "ignore")
            last = RuntimeError(f"HTTP {code}: {payload}")
            if code == 429:
                time.sleep(min(8 + attempt * 4, 40))
                continue
            if code in (500, 502, 503, 504):
                time.sleep(min(2 ** attempt, 15))
                continue
            raise last
        except RuntimeError:
            raise
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(min(2 ** attempt, 15))
    raise RuntimeError(str(last))


def list_keys(prefix_override: str | None = None) -> dict[str, int]:
    """보관된 텍스트 키 {sha: bytes}. 1,000개씩 페이지를 넘긴다."""
    pfx = (prefix_override or prefix()).rstrip("/") + "/"
    out: dict[str, int] = {}
    cursor = ""
    while True:
        q = f"objects?prefix={urllib.parse.quote(pfx, safe='')}&per_page=1000"
        if cursor:
            q += f"&cursor={urllib.parse.quote(cursor, safe='')}"
        res = _api("GET", q)
        if not res.get("success"):
            raise RuntimeError(f"R2 목록 실패: {res.get('errors')}")
        for o in res.get("result") or []:
            k = o.get("key") or ""
            if k.endswith(".txt"):
                out[k.rsplit("/", 1)[-1][:-4]] = int(o.get("size") or 0)
        info = res.get("result_info") or {}
        if not info.get("is_truncated"):
            return out
        cursor = info.get("cursor") or ""
        if not cursor:
            return out


def put_text(sha: str, text_or_path, retries: int = 4) -> int:
    """텍스트 한 건을 R2 에 올린다(있으면 건너뜀). 돌려주는 값은 올린 바이트(0=이미 있음)."""
    key = object_key(sha)
    if isinstance(text_or_path, bytes):
        data = text_or_path
    elif isinstance(text_or_path, Path):
        data = text_or_path.read_bytes()
    else:
        data = str(text_or_path).encode("utf-8")
    quoted = urllib.parse.quote(key, safe="/")
    for attempt in range(retries):
        try:
            res = _api("PUT", f"objects/{quoted}", data=data, ctype="text/plain; charset=utf-8", timeout=180)
            if res.get("success"):
                return len(data)
            raise RuntimeError(f"R2 PUT 실패: {res.get('errors')}")
        except Exception:  # noqa: BLE001
            if attempt == retries - 1:
                raise
            time.sleep(2 * (attempt + 1))
    return 0


def upload_missing(text_files: dict[str, Path], workers: int = 6,
                   limit: int | None = None, budget_seconds: float = 0.0) -> tuple[int, list[tuple[str, str]]]:
    """로컬 텍스트 파일 중 R2 에 없는 것만 올린다. (올린 수, 실패 목록).

    budget_seconds 를 주면 그 시간이 지나면 새 제출을 멈추고 남은 것을 다음 실행에 맡긴다.
    """
    have = set(list_keys())
    new = sorted(sha for sha in text_files if sha not in have)
    if limit:
        new = new[:limit]
    if not new:
        return 0, []
    ok = 0
    failed: list[tuple[str, str]] = []
    t_start = time.time()
    print(f"R2 업로드 대상 {len(new)}건 (이미 보관 {len(have)}건 · workers {workers})", flush=True)

    def one(sha: str) -> tuple[str, str, int]:
        p = text_files[sha]
        try:
            n = put_text(sha, p.read_bytes())
            return sha, "", n
        except Exception as e:  # noqa: BLE001
            return sha, str(e)[:200], 0

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = []
        for sha in new:
            if budget_seconds and time.time() - t_start > budget_seconds:
                break
            futs.append(ex.submit(one, sha))
        for i, fut in enumerate(as_completed(futs), 1):
            sha, err, _n = fut.result()
            if err:
                failed.append((sha, err))
            else:
                ok += 1
            if i % 100 == 0:
                print(f"  R2 업로드 {i}/{len(futs)} · 성공 {ok} · 실패 {len(failed)} · {int(time.time()-t0)}s", flush=True)
    return ok, failed


def fetch_text(sha: str, timeout: int = 30) -> str:
    """공개 URL(R2) → Cloudflare API → 레거시 GitHub raw 순으로 원문 텍스트를 읽는다."""
    data = _fetch_bytes(sha, timeout=timeout)
    if not data:
        return ""
    for enc in ("utf-8", "cp949", "euc-kr"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "ignore")


def _fetch_bytes(sha: str, timeout: int = 30) -> bytes:
    try:
        req = urllib.request.Request(public_url(sha), headers={"User-Agent": "letsinsu-archive/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except Exception:  # noqa: BLE001
        pass
    try:
        if available():
            quoted = urllib.parse.quote(object_key(sha), safe="/")
            with urllib.request.urlopen(urllib.request.Request(
                    f"{API_ROOT}/accounts/{account_id()}/r2/buckets/{bucket()}/objects/{quoted}",
                    headers={"Authorization": f"Bearer {api_token()}"}), timeout=timeout) as r:
                return r.read()
    except Exception:  # noqa: BLE001
        pass
    try:
        with urllib.request.urlopen(urllib.request.Request(
                legacy_url(sha), headers={"User-Agent": "letsinsu-archive/1.0"}), timeout=timeout) as r:
            return r.read()
    except Exception:  # noqa: BLE001
        return b""


def index_shas(index_path: Path = INDEX, with_text_only: bool = True) -> set[str]:
    """색인 문서의 sha. 기본은 '텍스트가 있는 문서'만 — text_chars 0(추출 실패)은 대조에서 뺀다."""
    try:
        docs = json.loads(index_path.read_text(encoding="utf-8")).get("documents") or []
    except Exception:  # noqa: BLE001
        return set()
    if with_text_only:
        return {d["sha256"] for d in docs if d.get("sha256") and d.get("text_chars")}
    return {d["sha256"] for d in docs if d.get("sha256")}


def verify(index_path: Path = INDEX, text_dir: Path | None = None) -> int:
    """색인 문서 ↔ R2 보관 텍스트 대조. 누락이 있으면 1을 돌려준다."""
    shas = index_shas(index_path)
    try:
        have = list_keys()
    except Exception as e:  # noqa: BLE001
        print(f"::warning::R2 확인 실패: {e}")
        return 1
    miss = shas - set(have)
    local: set[str] = set()
    if text_dir and text_dir.exists():
        local = {p.stem for p in text_dir.glob("*.txt")}
    print(f"R2 아카이브 검증: 원격 텍스트 {len(have)}개 · 색인 {len(shas)}건 · "
          f"누락 {len(miss)}건(로컬 복구 가능 {len(miss & local)}건)")
    if miss:
        print("  누락 예시:", ", ".join(sorted(miss)[:5]))
    return 0 if not miss else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--upload-dir", help="이 디렉터리의 *.txt 를 R2 에 올린다")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--budget-seconds", type=float, default=0)
    args = ap.parse_args()
    if args.upload_dir:
        d = Path(args.upload_dir)
        files = {p.stem: p for p in d.glob("*.txt")}
        ok, failed = upload_missing(files, workers=args.workers, limit=args.limit or None,
                                    budget_seconds=args.budget_seconds)
        print(f"업로드 완료 {ok}건 · 실패 {len(failed)}건")
        for sha, err in failed[:10]:
            print("  실패", sha[:12], err)
        return 0 if not failed else 1
    if args.verify or True:
        return verify(text_dir=ROOT / "data" / "insu" / "document_text")


if __name__ == "__main__":
    sys.exit(main())
