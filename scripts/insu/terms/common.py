"""보험사 공시실 약관 수집 공통 모듈.

원칙 (README · insu-archive 워크플로와 동일)
- 보험사 **공식 공시실**의 공개 자료만 받는다. 약관·사업방법서·상품요약서는 보험업법 제124조(공시),
  보험업감독규정 제7-45조(상품공시)에 따라 판매중지 상품까지 누구나 볼 수 있도록 공시된 자료다.
- robots.txt 를 지키고, 수집기임을 숨기지 않는다(브라우저 위장 UA 금지).
- 로그인·캡차·요청 암호화 같은 접근 통제는 우회하지 않는다. 그런 사이트는 어댑터를 만들지 않고
  `BLOCKED_SOURCES` 에 사유를 남겨 공식 링크로만 안내한다.
- 사이트마다 요청 간격(기본 0.6초)을 두고, 실패는 재시도 후 기록만 한다(가짜 카운트 금지, RULE #75).
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
CATALOG_DIR = DATA / "terms"                      # 커밋: 보험사별 상품×판매기간 버전 카탈로그

# RULE #78 데이터 보관소 후보(먼저 연결된 곳을 쓴다). 2026-12-06 기준 실제 마운트는 LETS-Developer.
VAULT_CANDIDATES = [
    os.environ.get("INGEST_VAULT_ROOT", ""),
    "/Volumes/LETS-Developer/LETS_DATA_VAULT",
    "/Volumes/My Passport for Mac/LETS_DATA_VAULT",
]


def vault_root() -> Path | None:
    for c in VAULT_CANDIDATES:
        if c and Path(c, "services").is_dir():
            return Path(c)
    return None


def _work_dir() -> Path:
    """원본 PDF·텍스트·FTS·체크포인트(커밋 안 함). 보관소가 있으면 보관소, 없으면 로컬 대체 경로."""
    env = os.environ.get("INSU_TERMS_WORK_DIR")
    if env:
        return Path(env)
    v = vault_root()
    return v / "services" / "insu" / "data" / "terms_work" if v else DATA / "insu" / "terms_work"


WORK_DIR = _work_dir()

UA = os.environ.get(
    "INSU_USER_AGENT",
    "LetsInsu-PublicDisclosureArchiver/1.0 (+https://pyw31337.github.io/insu/)",
)
MIN_INTERVAL = float(os.environ.get("INSU_MIN_INTERVAL", "0.6"))
# 요청 제한이 확인된 호스트는 더 천천히(메리츠화재: 0.6초 간격 90회 후 빈 응답으로 제한, 2026-12-06)
HOST_INTERVAL = {"www.meritzfire.com": 3.0, "www.heungkukfire.co.kr": 1.2,
                 # 2026-12-06 어댑터 추가분: 요청이 많은 곳(KB·한화생명·교보)은 1초 간격
                 "www.hi.co.kr": 1.0, "www.kbinsure.co.kr": 1.0, "www.lotteins.co.kr": 1.0,
                 "www.hanwhalife.com": 1.0, "www.kyobo.com": 1.0, "api.lina.co.kr": 1.0,
                 "www.aig.co.kr": 1.0, "www.nhlife.co.kr": 1.0,
                 "life.miraeasset.com": 1.0, "pbano.myangel.co.kr": 1.0,
                 "www.hanainsure.co.kr": 1.0,
                 "www.idblife.com": 1.0, "www.chubblife.co.kr": 1.0,
                 "www.cardif.co.kr": 1.0,
                 "www.hanalife.co.kr": 1.0, "www.abllife.co.kr": 1.0}

# 세션 쿠키가 있어야 목록 요청(CSRF 토큰 확인)이 되는 공시실 — 로그인이 아니라 화면을 연 누구에게나 주는 세션이다
COOKIE_HOSTS = {"www.idblife.com"}

# 오래된 암호 스위트만 받는 서버(접근 통제가 아니라 TLS 호환 문제): AIG 는 기본 SECLEVEL 에서 핸드셰이크를 끊는다
LEGACY_TLS_HOSTS = {"www.aig.co.kr", "www.idblife.com"}   # DB생명: WRONG_SIGNATURE_TYPE


def _ssl_context(host: str):
    import ssl
    if host not in LEGACY_TLS_HOSTS:
        return None
    ctx = ssl.create_default_context()
    ctx.set_ciphers("DEFAULT:@SECLEVEL=0")
    return ctx


class Throttled(RuntimeError):
    """사이트가 빈 응답·차단 페이지로 요청을 제한함 — 오늘 수집을 멈추고 체크포인트에서 이어간다."""

# 자동 수집을 하지 않는 공시실과 그 사유(공식 링크로만 안내)
BLOCKED_SOURCES = {
    "insurer-003": "robots.txt 가 공시실 경로 수집을 금지",
    "insurer-013": "목록 요청 파라미터를 브라우저에서 암호화해 전송(접근 통제 우회 금지)",
    "insurer-024": "robots.txt 가 사이트 전체 수집을 금지",
    # 2026-12-20 맥(한국 IP)에서 확인
    "insurer-009": "웹 방화벽이 수집기 식별 UA 요청(robots.txt 포함)을 차단(403) — 위장하지 않음",
    "insurer-010": "보험상품공시 목록 API(SCNST3408R1·R2) 응답 본문을 암호화(vestweb jsrose)해 브라우저에서 복호화(접근 통제 우회 금지)",
    "insurer-018": "robots.txt 가 사이트 전체 수집을 금지(Yeti 만 허용)",
    "insurer-020": "robots.txt 가 DRM 으로 암호화돼 내용을 읽을 수 없음(복호화하지 않음)",
    "insurer-029": "robots.txt 가 허용 경로 화이트리스트 방식이며 공시 경로가 목록에 없음",
    "insurer-006": "공시 화면 본문을 난독화 스크립트로 내려보내 브라우저에서 복호화하고(접근 통제 우회 금지), "
                   "robots.txt 가 허용 목록 밖 경로(목록 요청 포함)를 모두 금지",
    # 2026-12-21 맥(한국 IP)에서 재확인: 첫 화면은 응답하지만(신한 302 즉시, KB 200 약 68초) robots.txt 만 100초까지
    # 무응답. RFC 9309 는 robots.txt 에 닿을 수 없으면 전체 금지로 보라고 하므로 수집하지 않는다(응답하면 다시 확인).
    "insurer-025": "robots.txt 요청이 무응답(100초, 2026-12-21) — 허용 여부를 확인할 수 없어 RFC 9309에 따라 전체 금지로 간주",
    "insurer-028": "robots.txt 요청이 무응답(100초, 2026-12-21) — 허용 여부를 확인할 수 없어 RFC 9309에 따라 전체 금지로 간주",
}

# 목록은 받을 수 있지만 원문 PDF 서버를 robots.txt 가 금지한 공시실(카탈로그만 수집, 문서는 공식 링크로 안내)
DOCS_BLOCKED = {
    "insurer-014": "원문 PDF 서버(file.hanwhalife.com)의 robots.txt 가 전체 수집을 금지",
    "insurer-027": "원문 다운로드 경로(/www/downloadChk.do)를 robots.txt 가 금지(공시 목록 /BA/ 만 허용)",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def raw_root() -> Path:
    """원본 PDF 저장 위치(파일명 = SHA-256)."""
    return Path(os.environ["INSU_TERMS_RAW_DIR"]) if os.environ.get("INSU_TERMS_RAW_DIR") else WORK_DIR / "raw"


class PoliteClient:
    """호스트별 최소 간격·robots.txt·재시도를 지키는 HTTP 클라이언트."""

    def __init__(self, min_interval: float = MIN_INTERVAL):
        self.min_interval = min_interval
        self._last: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self._lock = threading.Lock()
        self.stats = {"requests": 0, "ok": 0, "errors": 0, "robots_blocked": 0}
        import http.cookiejar
        self.cookies = http.cookiejar.CookieJar()
        self._cookie_openers: dict = {}

    def _robots_ok(self, url: str) -> bool:
        p = urllib.parse.urlparse(url)
        host = f"{p.scheme}://{p.netloc}"
        if host not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                req = urllib.request.Request(host + "/robots.txt", headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=20, context=_ssl_context(p.netloc)) as r:
                    body = r.read().decode("utf-8", "ignore")
                # HTML 오류 페이지를 robots 로 내주는 사이트는 '규칙 없음'으로 본다
                if "<html" in body[:400].lower():
                    self._robots[host] = None
                else:
                    rp.parse(body.splitlines())
                    self._robots[host] = rp
            except urllib.error.HTTPError as e:
                # RFC 9309 §2.3.1: 4xx(없음) = 규칙 없음, 5xx = 전체 금지
                if 400 <= e.code < 500:
                    self._robots[host] = None
                else:
                    rp.parse(["User-agent: *", "Disallow: /"])
                    self._robots[host] = rp
            except Exception:  # noqa: BLE001 — 시간 초과·연결 실패: 닿을 수 없으면 전체 금지(RFC 9309 §2.3.1.4)
                rp.parse(["User-agent: *", "Disallow: /"])
                self._robots[host] = rp
        rp = self._robots[host]
        return True if rp is None else rp.can_fetch(UA, url)

    def _wait(self, host: str) -> None:
        with self._lock:
            need = max(self.min_interval, HOST_INTERVAL.get(host, 0.0))
            gap = time.monotonic() - self._last.get(host, 0.0)
            if gap < need:
                time.sleep(need - gap)
            self._last[host] = time.monotonic()

    def request(self, url: str, *, data: bytes | None = None, headers: dict | None = None,
                timeout: int = 60, retries: int = 2, max_bytes: int = 80_000_000) -> tuple[int, dict, bytes]:
        if not self._robots_ok(url):
            self.stats["robots_blocked"] += 1
            raise PermissionError(f"robots.txt disallow: {url}")
        host = urllib.parse.urlparse(url).netloc
        h = {"User-Agent": UA, "Accept": "*/*"}
        h.update(headers or {})
        last_err: Exception | None = None
        for attempt in range(retries + 1):
            self._wait(host)
            self.stats["requests"] += 1
            try:
                req = urllib.request.Request(url, data=data, headers=h)
                if host in COOKIE_HOSTS and host not in self._cookie_openers:
                    self._cookie_openers[host] = urllib.request.build_opener(
                        urllib.request.HTTPCookieProcessor(self.cookies),
                        urllib.request.HTTPSHandler(context=_ssl_context(host)))
                opener = self._cookie_openers[host].open if host in COOKIE_HOSTS else \
                    (lambda q, timeout: urllib.request.urlopen(q, timeout=timeout, context=_ssl_context(host)))
                with opener(req, timeout=timeout) as r:
                    body = r.read(max_bytes)
                    self.stats["ok"] += 1
                    return r.status, dict(r.headers), body
            except urllib.error.HTTPError as e:  # 4xx 는 재시도해도 같다
                last_err = e
                if 400 <= e.code < 500:
                    break
            except Exception as e:  # noqa: BLE001
                last_err = e
            time.sleep(1.5 * (attempt + 1))
        self.stats["errors"] += 1
        raise last_err  # type: ignore[misc]

    def get_json(self, url: str, **kw):
        _, _, body = self.request(url, **kw)
        return json.loads(body.decode("utf-8"))

    def post_json(self, url: str, payload, headers: dict | None = None, **kw):
        h = {"Content-Type": "application/json; charset=UTF-8", "Accept": "application/json"}
        h.update(headers or {})
        _, _, body = self.request(url, data=json.dumps(payload).encode("utf-8"), headers=h, **kw)
        if not body.strip():
            raise Throttled(f"빈 응답: {url}")
        return json.loads(body.decode("utf-8"))


def ymd(s: str | None) -> str | None:
    """'20261030' → '2026-10-30'. '99991231'·'00000000'·빈 값은 None."""
    s = (s or "").strip().replace(".", "").replace("-", "")
    if len(s) != 8 or not s.isdigit() or s in ("99991231", "00000000"):
        return None
    return f"{s[:4]}-{s[4:6]}-{s[6:]}"


# RULE #77 인슈 분류: 상품명·분류명으로 1차 태깅(약관 다운로드 우선순위에도 쓴다)
TOPIC_RULES = [
    ("실손의료비", ["실손", "실비", "의료비"]),
    ("암·3대진단", ["암", "뇌", "심장", "심혈관", "뇌혈관", "3대", "중대질병", "CI"]),
    ("배상책임", ["배상책임", "일상생활", "배상"]),
    ("자동차·운전자", ["자동차", "운전자", "운전"]),
    ("치매·간병", ["치매", "간병", "요양", "장기간병"]),
    ("상해·질병", ["상해", "질병", "건강", "통합", "어린이", "자녀"]),
    ("화재·재물", ["화재", "재물", "주택", "재산", "패키지"]),
    ("치아", ["치아", "덴탈"]),
    ("연금·저축", ["연금", "저축", "퇴직"]),
    ("종신·정기", ["종신", "정기", "사망"]),
]
PRIORITY_TOPICS = ["실손의료비", "암·3대진단", "배상책임", "자동차·운전자", "치매·간병"]


_INSURER_WORDS = re.compile(r"(삼성|메리츠|흥국|현대|한화|롯데|DB|KB|NH|MG|하나|AIG|농협|교보|신한)\s*(화재|손해보험|생명|해상)")


def topics_of(*texts: str) -> list[str]:
    t = _INSURER_WORDS.sub(" ", " ".join(x for x in texts if x))   # '삼성화재'의 '화재'를 분야로 오인하지 않게
    out = [name for name, keys in TOPIC_RULES if any(k in t for k in keys)]
    return out or ["기타"]
