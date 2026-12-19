#!/usr/bin/env python3
"""상품 요약 LLM 승급 — 집 아이맥의 로컬 Ollama 로 요약서를 다시 읽혀 구조화 요약을 올린다.

2026-12-18 신설. 배경(`docs/INSURANCE_PDF_ANALYSIS.md` §4):
규칙 파서로 더 못 올리는 두 구간이 있다. ① 글자 사이 공백이 아예 없는 PDF(표본 16%,
`space_ratio < 0.06`) ② 담보/지급사유/지급금액 열이 병합된 표·특약 20개 넘는 생보 요약서처럼
표만 보고는 "무엇이 핵심 보장인가"를 정하기 어려운 문서. 여기서는 그 문서들만 골라
요약서 텍스트(최대 6,000자)와 표 JSON 을 Ollama 에 보내고, **원문에 없는 말은 버리는 검증**을
통과한 항목만 `src.method="llm"` 으로 저장한다.

검증(환각 방지) — 통과한 항목만 쓴다
1. 문장: 공백을 지운 뒤 원문(텍스트+표+구획)의 부분 문자열이어야 한다.
2. 숫자: 문장 안의 모든 숫자가 원문 숫자에 있고, `1억 2,000만원` 같은 금액은 환산값도 원문에 있어야 한다.
3. 항목이 하나도 안 남거나 검증 통과율이 낮으면 규칙 요약을 그대로 둔다(퇴행 금지).
4. 규칙 결과와 크게 다르면 `review=true` 로 표시한다(사람 검수 대상).

실행 (집 아이맥 — Ollama 가 127.0.0.1:11434 에서 돈다)
    python3 scripts/insu/summarize_with_llm.py --stats                 # 대상 규모만 본다
    python3 scripts/insu/summarize_with_llm.py --limit 3 --dry-run      # 프롬프트만 확인
    python3 scripts/insu/summarize_with_llm.py --limit 3 --write        # 소량 검증
    python3 scripts/insu/summarize_with_llm.py --limit 400 --write --budget-seconds 5400   # 일일 배치

산출물
    data/site/summary/<k>.json   같은 스키마 + `src.method="llm"`, `src.llm={...}`
    data/insu/llm_summary_state.json   실행 이력(최근 20회) — 일일 배치가 모니터링에 쓴다
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
SITE_SUMMARY = DATA / "site" / "summary"
TEXT_DIR = Path(os.environ.get("INSU_TEXT_DIR") or (DATA / "insu" / "document_text"))
RAW_DIR = DATA / "insu" / "raw_documents"
STATE = DATA / "insu" / "llm_summary_state.json"
DOC_INDEX = DATA / "insu" / "llm_doc_index.json"     # {sha: [공백비율, 글자수]} — 아이맥엔 원문 파일이 없다
TEXT_CACHE = Path(os.environ.get("INSU_TEXT_CACHE", str(Path.home() / ".cache" / "insu_text")))
ARCHIVE_BRANCH = "origin/insu-archive"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import product_summary as ps  # noqa: E402

MAX_TEXT = 5000          # 프롬프트에 넣는 원문 길이 상한
MAX_TABLES = 3           # 넣는 표 개수
MAX_TABLE_ROWS = 14      # 표 하나의 행 상한
NOSPACE_RATIO = 0.06     # 이보다 공백이 적으면 '공백 없는 PDF'
MIN_ITEMS = 2            # 검증 통과 항목이 이보다 적으면 규칙 요약 유지

NUM_RE = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
UNIT_VALUE = {"억": 100_000_000, "만": 10_000, "천": 1_000}


# ---------------------------------------------------------------- 공통
def log(msg: str) -> None:
    print(msg, flush=True)


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def norm_text(s: str) -> str:
    """비교용 정규화 — NFKC + 공백·문장부호·기호 제거. 글자와 숫자만 남겨 '같은 문장인가'를 본다.

    PDF 조판에서 붙는 기호(▶ ● ㆍ ·, ①)와 조판 줄바꿈은 원문에 없는 글자가 아니라 표기 차이이므로
    검증에서 무시한다. 반대로 단어·숫자가 달라지면(환각) 남는 글자가 달라져 통과하지 못한다.
    """
    s = unicodedata.normalize("NFKC", s or "")
    return re.sub(r"[^0-9A-Za-z가-힣]", "", s)


def nums_in(s: str) -> set[str]:
    """숫자 토큰(쉼표 제거) 집합."""
    return {m.group(0).replace(",", "") for m in NUM_RE.finditer(s or "")}


def won_values(s: str) -> set[int]:
    """`1억 2,000만원` → 120000000 처럼 금액 표기를 환산한 값 집합."""
    out: set[int] = set()
    for m in re.finditer(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(억|만|천)", s or ""):
        try:
            out.add(int(float(m.group(1).replace(",", "")) * UNIT_VALUE[m.group(2)]))
        except ValueError:
            continue
    return out


def space_ratio(text: str) -> float:
    """한글 글자 수 대비 공백 수 — 공백 없는 PDF 판별(분석 문서와 같은 정의)."""
    ko = len(re.findall(r"[가-힣]", text or ""))
    return (text or "").count(" ") / max(ko, 1)


# ---------------------------------------------------------------- 입력 만들기
def doc_text(sha: str, summary: dict) -> tuple[str, str]:
    """요약서 텍스트 — 조판 복원(PDF) → 로컬 텍스트 → 아카이브 → 규칙 구획 순.

    LLM 에 넣는 것은 '원문에서 복원한 텍스트'다. 검증도 같은 텍스트를 기준으로 한다.
    """
    raw = RAW_DIR / f"{sha}.bin"
    if sha and raw.exists():
        try:
            blocks = ps._blocks_from_pdf(raw)
            parts: list[str] = []
            for b in blocks:
                if b["t"] == "p":
                    parts.append(b["text"])
                elif b["t"] == "h":
                    parts.append(f"\n[{b['text']}]")
            text = "\n".join(parts).strip()
            if len(text) >= 200:
                return text, "pdf"
        except Exception:  # noqa: BLE001  (pymupdf 없음·깨진 PDF)
            pass
    if sha:
        p = TEXT_DIR / f"{sha}.txt"
        if p.exists():
            try:
                text = p.read_text(encoding="utf-8", errors="ignore").strip()
                if text:
                    return text, "text"
            except Exception:  # noqa: BLE001
                pass
        text = archive_text(sha).strip()
        if text:
            return text, "archive"
    # 마지막 수단 — 규칙 파서가 되살린 구획(문단+표)
    parts = [sec.get("h") or "" for sec in summary.get("sections") or []]
    for sec in summary.get("sections") or []:
        parts.extend(sec.get("p") or [])
    text = "\n".join(x for x in parts if x).strip()
    return text, "sections"


def tables_of(sha: str, summary: dict) -> list[list[list[str]]]:
    """표 JSON — PDF 표를 먼저, 없으면 규칙 구획의 표."""
    out: list[list[list[str]]] = []
    raw = RAW_DIR / f"{sha}.bin"
    if sha and raw.exists():
        try:
            for b in ps._blocks_from_pdf(raw):
                if b["t"] != "tb":
                    continue
                rows = [[c for c in r if c][:5] for r in b["rows"]]
                rows = [r for r in rows if len(r) >= 2]
                if len(rows) >= 2:
                    out.append(rows[:MAX_TABLE_ROWS])
                if len(out) >= MAX_TABLES:
                    return out
        except Exception:  # noqa: BLE001
            out = []
    if not out:
        for sec in summary.get("sections") or []:
            for tb in sec.get("t") or []:
                rows = [[c for c in r if c][:5] for r in tb]
                rows = [r for r in rows if len(r) >= 2]
                if len(rows) >= 2:
                    out.append(rows[:MAX_TABLE_ROWS])
                if len(out) >= MAX_TABLES:
                    return out
    return out


def needs_llm(summary: dict, ratio: float, chars: int) -> str:
    """LLM 이 필요한 문서인가 — 이유 문자열 또는 빈 문자열."""
    if (summary.get("src") or {}).get("match") == "other":
        return ""       # 남의 상품 요약서는 손대지 않는다
    if chars < 200:
        return ""
    bens = len(summary.get("benefits") or [])
    rows = sum(len(tb) for sec in summary.get("sections") or [] for tb in (sec.get("t") or []))
    if ratio < NOSPACE_RATIO:
        return "nospace"
    if bens < 3:
        return "coarse"          # 핵심 보장을 못 뽑았다
    if rows >= 8 and bens < 6:
        return "coarse-table"    # 표는 큰데 담보 행을 못 읽었다
    return ""


def sale_rank(summary: dict) -> int:
    """최근 판매분 먼저 — 1년 안 0, 그 밖 1, 판매기간 없음 2."""
    sale = (summary.get("src") or {}).get("sale") or ""
    if not re.match(r"^\d{4}-\d{2}-\d{2}", sale):
        return 2
    try:
        d = datetime.strptime(sale[:10], "%Y-%m-%d")
    except ValueError:
        return 2
    return 0 if d >= datetime.now() - timedelta(days=365) else 1


# ---------------------------------------------------------------- 프롬프트
PROMPT = """당신은 한국 보험 상품요약서를 읽고 구조화하는 도구입니다.

규칙:
- 원문에 적힌 문장만 그대로 골라 쓰세요. 요약·의역·추측·새 문장은 금지입니다.
- 띄어쓰기가 빠진 원문은 읽기 좋게 띄어쓰기만 되살려도 됩니다. 단어를 바꾸지 마세요.
- 숫자·금액·비율은 원문 표기 그대로 쓰세요. 없는 숫자를 만들면 그 항목은 버려집니다.
- 원문에 없는 항목은 빈 배열 "" 로 두세요. 억지로 채우지 마세요.

아래 JSON 형식만 출력하세요.
{"lead":"상품을 한 문장으로 소개하는 원문 문장",
 "elig":["가입 대상 문장"],
 "benefits":[{"n":"담보·보장 이름","a":"지급금액(예: 1억원, 가입금액의 100%)","d":"지급사유 원문 문장"}],
 "limits":["지급 한도·자기부담금 문장"],
 "excl":["보장하지 않는 경우(면책) 문장"],
 "reduc":["감액·대기기간 문장"],
 "feat":["상품 특이사항 문장"],
 "spec":{"age":"가입연령","pay":"납입기간","term":"보험기간","renew":"갱신주기"}}

규칙(출력 크기 — 작을수록 빠릅니다):
- benefits 는 최대 6개, 나머지 배열은 최대 3개, spec 은 원문에 있는 값만.
- d(지급사유)는 원문 문장을 60자 안에서 끊어 쓰세요.
- 위 형식 예시의 문구("담보·보장 이름", "지급금액(예: 1억원…)")를 그대로 출력하지 마세요.
- 담보 이름은 원문 표·본문에 있는 이름만 쓰세요.

=== 상품 ===
__PRODUCT__
=== 원문 텍스트 ===
__TEXT__
=== 표 (행 단위 JSON) ===
__TABLES__
"""


def prompt_coverage(text: str, tables: list) -> dict:
    """프롬프트에 실제로 들어간 원문 범위 — 절단을 숨기지 않고 src.llm 에 남긴다."""
    tabs = json.dumps(tables, ensure_ascii=False) if tables else "[]"
    return {"input_chars": len(text), "used_chars": min(len(text), MAX_TEXT),
            "truncated": len(text) > MAX_TEXT,
            "coverage": round(min(len(text), MAX_TEXT) / len(text), 4) if text else 1.0,
            "table_chars": len(tabs), "tables_truncated": len(tabs) > 2500}


def build_prompt(summary: dict, text: str, tables: list[list[list[str]]]) -> str:
    body = text[:MAX_TEXT] + ((chr(10) + f"[원문 절단: 전체 {len(text)}자 중 앞 {MAX_TEXT}자만 제공 — 뒤 내용은 판단 근거가 아님]") if len(text) > MAX_TEXT else "")
    tabs = json.dumps(tables, ensure_ascii=False) if tables else "[]"
    if len(tabs) > 2500:
        tabs = tabs[:2500] + f" …[표 절단: 전체 {len(tabs)}자 중 앞 2500자만 제공]"
    name = (summary.get("src") or {}).get("doc") or summary.get("k") or ""
    kind = (summary.get("src") or {}).get("kind") or ""
    return (PROMPT.replace("__PRODUCT__", f"{name} ({kind})".strip())
            .replace("__TEXT__", body).replace("__TABLES__", tabs))


# ---------------------------------------------------------------- Ollama
def ollama_chat(base: str, model: str, prompt: str, timeout: int, keep_alive: str) -> tuple[str, float]:
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "format": "json",
        "keep_alive": keep_alive,
        "options": {"temperature": 0, "top_p": 0.9, "num_ctx": 6144, "num_predict": 900},
    }
    req = urllib.request.Request(base.rstrip("/") + "/api/chat",
                                 data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        out = json.loads(r.read().decode())
    return ((out.get("message") or {}).get("content") or ""), time.time() - t0


def repair_json(raw: str) -> dict:
    """num_predict 로 잘린 JSON 을 닫아서라도 살린다 — 남은 필드는 어차피 검증을 거친다."""
    text = (raw or "").strip()
    if not text.startswith("{"):
        return {}
    out: list[str] = []
    in_str = False
    esc = False
    stack: list[str] = []
    for ch in text:
        out.append(ch)
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            stack.append(ch)
        elif ch in "}]" and stack:
            stack.pop()
    if in_str:
        out.append('"')
    tail = "".join(out).rstrip()
    if tail.endswith(","):
        tail = tail[:-1]
    for opener in reversed(stack):
        tail += "}" if opener == "{" else "]"
    try:
        obj = json.loads(tail)
        return obj if isinstance(obj, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def parse_json_obj(raw: str) -> dict:
    raw = (raw or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-zA-Z]*\s*", "", raw)
        raw = re.sub(r"```\s*$", "", raw).strip()
    try:
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else {}
    except Exception:  # noqa: BLE001
        m = re.search(r"\{.*\}", raw, re.S)
        if not m:
            return {}
        try:
            obj = json.loads(m.group(0))
            return obj if isinstance(obj, dict) else {}
        except Exception:  # noqa: BLE001
            return repair_json(m.group(0))


# ---------------------------------------------------------------- 검증
class Verifier:
    """원문 부분 문자열·숫자 일치 검사. 통과한 항목만 통과시킨다."""

    def __init__(self, text: str, tables: list[list[list[str]]], summary: dict):
        parts = [text, json.dumps(tables, ensure_ascii=False)]
        for sec in summary.get("sections") or []:
            parts.append(sec.get("h") or "")
            parts.extend(sec.get("p") or [])
        self.src_norm = norm_text("\n".join(parts))
        self.src_digits = re.sub(r"[,\s]", "", unicodedata.normalize("NFKC", "\n".join(parts)))
        self.src_won = won_values("\n".join(parts)) | won_values(text)
        self.ok_items = 0
        self.attempted = 0
        self.dropped: list[str] = []

    def numbers_ok(self, item: str) -> bool:
        for m in NUM_RE.finditer(item or ""):
            token = m.group(0).replace(",", "")
            if token not in self.src_digits:
                return False
        for m in re.finditer(r"(\d+(?:,\d{3})*)\s*(억|만|천)", item or ""):
            try:
                val = int(float(m.group(1).replace(",", "")) * UNIT_VALUE[m.group(2)])
            except ValueError:
                return False
            if val in self.src_won:
                continue
            # 원문이 '100,000,000원'처럼 풀어 쓴 경우
            if str(val) in self.src_digits:
                continue
            return False
        return True

    def check(self, item: str, field: str, min_len: int = 8, need_space: bool = True) -> bool:
        item = (item or "").strip()
        self.attempted += 1
        if len(item) < min_len or len(item) > 400:
            self._drop(field, item, "len")
            return False
        if norm_text(item) not in self.src_norm:
            self._drop(field, item, "nosrc")
            return False
        if not self.numbers_ok(item):
            self._drop(field, item, "num")
            return False
        # 화면에 그대로 보이는 문장은 띄어쓰기가 살아 있어야 한다(공백 없는 PDF 원문 그대로는
        # 읽을 수 없어 사이트에 내보내지 않는다). 담보 이름·금액은 예외.
        if need_space and space_ratio(item) < NOSPACE_RATIO:
            self._drop(field, item, "nospace")
            return False
        self.ok_items += 1
        return True

    def _drop(self, field: str, item: str, why: str) -> None:
        if len(self.dropped) < 40:
            self.dropped.append(f"{field}:{why}:{item[:80]}")


def verify_output(out: dict, verifier: Verifier) -> dict:
    """LLM 출력 → 검증 통과 항목만 남긴 필드 묶음."""
    res: dict = {"lead": "", "elig": [], "benefits": [], "limits": [], "excl": [],
                 "reduc": [], "feat": [], "spec": {}}
    lead = (out.get("lead") or "").strip() if isinstance(out.get("lead"), str) else ""
    if lead and verifier.check(lead, "lead", 15):
        res["lead"] = lead
    for field, min_len in (("elig", 10), ("limits", 12), ("excl", 15), ("reduc", 12), ("feat", 15)):
        vals = out.get(field) or []
        if isinstance(vals, str):
            vals = [vals]
        for v in vals[:7]:
            if isinstance(v, str) and verifier.check(v, field, min_len):
                res[field].append(v.strip())
    bens = out.get("benefits") or []
    for b in bens[:10]:
        if not isinstance(b, dict):
            continue
        n = (b.get("n") or "").strip()
        if not n or len(n) > 40:
            continue
        if not verifier.check(n, "benefit.n", 2, need_space=False):
            continue
        item = {"n": n}
        d = (b.get("d") or "").strip()
        if d and verifier.check(d, "benefit.d", 12):
            item["d"] = d
        a = (b.get("a") or "").strip()
        if a and len(a) <= 40 and verifier.numbers_ok(a):
            # 금액 표기는 표·본문에 있는 숫자만 (문장 부분 문자열 검사는 너무 엄격)
            if not a or norm_text(a) in verifier.src_norm or nums_in(a) & nums_in(verifier.src_digits):
                item["a"] = a
        res["benefits"].append(item)
    spec = out.get("spec") if isinstance(out.get("spec"), dict) else {}
    for key in ("age", "pay", "term", "renew"):
        v = spec.get(key)
        if isinstance(v, list):
            v = " · ".join(str(x) for x in v if x)
        if isinstance(v, str) and v.strip() and verifier.check(v.strip(), f"spec.{key}", 2):
            res["spec"][key] = v.strip()
    return res


SENT_END = re.compile(r"(습니다|합니다|됩니다|입니다|니다|이다|한다|된다|있다|없다|음|함|임)[).]?$")
HEADER_TAIL = re.compile(r"(상품요약서|요약서|약관|특약|상품)$")


CLAUSE_END = re.compile(r"(경우|때|시|바랍니다|경우에|경우에는)$")


def _clause_ok(x: str, min_len: int = 15) -> bool:
    """지급사유 조각 — '…받은 경우' 처럼 조건절로 끝나는 요약서 표준 문형을 허용한다."""
    x = (x or "").strip()
    if len(x) < min_len or len(x) > 320 or not re.search(r"[가-힣]", x):
        return False
    return bool(CLAUSE_END.search(norm_text(x)))


QA_HEAD = re.compile(r"^[QAqa][\s.:：)]|무엇인가요|[?？]$")


def _is_sentence(x: str, min_len: int = 20) -> bool:
    """요약 카드에 쓸 수 있는 완결 문장인가 — 표 머리글·Q&A 질문·조각·라벨은 버린다."""
    x = (x or "").strip()
    if len(x) < min_len or len(x) > 320:
        return False
    if QA_HEAD.search(x.split("\n")[0][:80]):
        return False
    if x.startswith((":", "：", "·", "-", "▶", "●", "※", "(", "[")):
        return False
    if HEADER_TAIL.search(x.replace(" ", "")):
        return False
    if not re.search(r"[가-힣]", x):
        return False
    if re.search(r"[(\[“‘,·]$", x) or re.match(r"^[)\]”’]", x):
        return False        # 잘린 문장(따옴표·괄호가 열린 채 끝남)
    if x.count("“") != x.count("”") or x.count("(") != x.count(")"):
        return False
    return bool(SENT_END.search(x.replace(" ", "")))


BEN_HARD_BAD = re.compile(r"산정|방식|절차|기준|목록|안내|특이사항|구성|예시|표지|목차")
BEN_SOFT_BAD = re.compile(r"해약|환급|금리|이율|배당|납입|보험료|무심사|간편심사|유의|자격|제한|"
                          r"종류|가입|청약|고지|약관")
BEN_GOOD = re.compile(r"진단|수술|입원|치료|보장|지급|배상|사망|후유|장해|간병|요양|연금|비용|일당|"
                      r"자금|급여|보험금|실손|항암|골절|화상|휴업|소득")


def _benefit_name_ok(n: str) -> bool:
    """담보 이름 — 상품 구조 라벨(해약환급금·금리확정형·무심사)은 담보가 아니다."""
    n = (n or "").strip()
    if len(n) < 2 or len(n) > 32:
        return False
    if BEN_HARD_BAD.search(n):
        return False
    bad = BEN_SOFT_BAD.search(n)
    good = BEN_GOOD.search(n)
    if bad and not (good and good.start() < 8):
        return False
    return True


def _amount_ok(a: str) -> bool:
    """지급금액 칸 — 숫자·%가 있는 짧은 표기만.

    '후유장해시장해정도에따라보험가입금액의일정비율에따른금액을' 같은 문장 조각이 금액 칸에
    들어오면 화면에 길게 늘어지므로, 숫자·%가 있고 24자 이하이며 문장 꼬리로 끝나지 않을 때만 쓴다.
    """
    a = (a or "").strip()
    if not a or len(a) > 24 or not re.search(r"\d|%", a):
        return False
    return not a.endswith(("따라", "금액을", "비율에", "경우", "때"))


def merge_fields(rule: dict, llm: dict) -> tuple[dict, int, int]:
    """규칙 요약 위에 검증 통과 + 모양이 갖춰진 LLM 항목만 얹는다(필드별 퇴행 방지).

    LLM 은 담보·스펙을 잘 채우지만 머리글을 lead 로, 표 참조를 가입대상으로 내놓기도 한다.
    그래서 필드마다 모양 검사를 두고, 규칙 값이 더 나으면 규칙 값을 유지한다.
    """
    merged = dict(rule)
    changed = 0
    llm_used = 0
    # 규칙 결과에 섞인 조각('(1) 보통약관 (2) 특별약관', 'Q …' 질문, 표 참조)도 승급 대상이면 걷어낸다
    for field in ("elig", "limits", "excl", "reduc", "feat"):
        items = [x for x in (rule.get(field) or [])
                 if _is_sentence(x, 12) and space_ratio(x) >= NOSPACE_RATIO]
        if len(items) != len(rule.get(field) or []):
            merged[field] = items
            changed += 1
    bens = [b for b in (rule.get("benefits") or []) if _benefit_name_ok(b.get("n") or "")]
    if len(bens) != len(rule.get("benefits") or []):
        merged["benefits"] = bens      # 구조 라벨이 담보로 들어간 앞선 승급을 걷어낸다
        changed += 1
    lead = (llm.get("lead") or "").strip()
    rule_lead = (rule.get("lead") or "").strip()
    if rule_lead and HEADER_TAIL.search(rule_lead.replace(" ", "")):
        rule_lead = ""              # 이전 승급이 머리글을 lead 로 넣어 둔 경우 — 비운다(개선)
        merged["lead"] = ""
        changed += 1
    if rule_lead and not _is_sentence(rule_lead, 15):
        rule_lead = ""                 # 앞선 승급이 남긴 질문·조각 lead 도 비운다
        merged["lead"] = ""
        changed += 1
    if (not rule_lead) and _is_sentence(lead, 25):
        merged["lead"] = lead          # 규칙 lead 가 비었을 때만 (머리글 오승격 방지)
        changed += 1
        llm_used += 1
    elig = [x for x in (llm.get("elig") or []) if _is_sentence(x, 12) and len(x) <= 200]
    if len(elig) >= 2 and len(elig) >= len(merged.get("elig") or []):
        merged["elig"] = elig[:5]
        changed += 1
        llm_used += 1
    for field in ("limits", "excl", "reduc", "feat"):
        items = [x for x in (llm.get(field) or []) if _is_sentence(x, 20)]
        if items and (len(items) >= len(merged.get(field) or []) or not (merged.get(field) or [])):
            merged[field] = items[:7]
            changed += 1
            llm_used += 1
    bens: list[dict] = []
    for b in llm.get("benefits") or []:
        if not _benefit_name_ok(b.get("n") or ""):
            continue
        item = {"n": b["n"]}
        if b.get("d") and (_is_sentence(b["d"], 20) or _clause_ok(b["d"], 15)):
            item["d"] = b["d"]
        if b.get("a") and _amount_ok(b["a"]):
            item["a"] = b["a"]
        bens.append(item)
    if len(bens) >= 3 and len(bens) >= len(merged.get("benefits") or []):
        merged["benefits"] = bens[:10]
        changed += 1
        llm_used += 1
    spec = dict(rule.get("spec") or {})
    for key, v in (llm.get("spec") or {}).items():
        if v and not spec.get(key):
            spec[key] = [v] if key in ("pay", "term") else v
    merged["spec"] = spec
    if spec != (rule.get("spec") or {}):
        llm_used += 1
    return merged, changed, llm_used


# ---------------------------------------------------------------- 대상 선정
IDX: dict[str, list] = {}
IDX_DIRTY = False


def load_index() -> None:
    global IDX
    if IDX:
        return
    try:
        IDX = {k: v for k, v in (json.loads(DOC_INDEX.read_text(encoding="utf-8")).get("docs") or {}).items()}
    except Exception:  # noqa: BLE001
        IDX = {}


def save_index() -> None:
    """공백 비율 색인 저장 — 문서마다 원문을 다시 열지 않게 한다(아이맥 증분)."""
    if not IDX_DIRTY:
        return
    DOC_INDEX.parent.mkdir(parents=True, exist_ok=True)
    DOC_INDEX.write_text(json.dumps({"updated_at": now_iso(), "docs": IDX},
                                    ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def archive_text(sha: str) -> str:
    """원문 텍스트 — R2(letsinsu-text) 공개 URL → 레거시 insu-archive 브랜치 순으로 읽는다.

    한 번 읽은 텍스트는 ~/.cache/insu_text 에 캐시한다(다음 실행·재측정 비용 절감).
    """
    if not sha:
        return ""
    c = TEXT_CACHE / f"{sha}.txt"
    if c.exists():
        try:
            return c.read_text(encoding="utf-8", errors="ignore")
        except Exception:  # noqa: BLE001
            pass
    # 2026-12-18: 원문 텍스트 본 저장소가 Cloudflare R2 로 옮겨졌다(insu-archive 브랜치는 동결).
    # R2 공개 URL 이 먼저고, 실패하면 레거시 브랜치를 본다.
    text = ""
    try:
        import r2_archive  # noqa: PLC0415
        text = r2_archive.fetch_text(sha, timeout=30)
    except Exception:  # noqa: BLE001
        text = ""
    if not text:
        try:
            p = subprocess.run(["git", "show", f"{ARCHIVE_BRANCH}:insu/document_text/{sha}.txt"],
                               cwd=ROOT, capture_output=True, timeout=60)
            if p.returncode == 0 and p.stdout:
                text = p.stdout.decode("utf-8", "ignore")
        except Exception:  # noqa: BLE001
            text = ""
    if text:
        try:
            TEXT_CACHE.mkdir(parents=True, exist_ok=True)
            c.write_text(text, encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
    return text


def doc_stats(sha: str, summary: dict) -> tuple[float, int]:
    """(공백 비율, 글자수) — 원문 파일 → 색인 → 아카이브 순으로 확인하고 색인에 남긴다."""
    global IDX_DIRTY
    load_index()
    if sha and sha in IDX:
        v = IDX[sha] or [0, 0]
        return float(v[0]), int(v[1])
    text = ""
    if sha:
        p = TEXT_DIR / f"{sha}.txt"
        if p.exists():
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:  # noqa: BLE001
                text = ""
        if not text:
            text = archive_text(sha)
    if not text:
        parts: list[str] = []
        for sec in summary.get("sections") or []:
            parts.append(sec.get("h") or "")
            parts.extend(sec.get("p") or [])
        text = "\n".join(x for x in parts if x)
    ratio, chars = round(space_ratio(text), 4), len(text)
    if sha:
        IDX[sha] = [ratio, chars]
        IDX_DIRTY = True
    return ratio, chars


def candidates(args) -> list[dict]:
    """승급 대상 상품 — 이유별로 모아 순위를 붙인다(경량 신호만 본다)."""
    rows: list[dict] = []
    files = sorted(SITE_SUMMARY.glob("*.json"))
    if args.only:
        files = [f for f in files if f.stem == args.only]
    for f in files:
        summary = load_json(f, {})
        k = summary.get("k") or f.stem
        if not summary.get("k"):
            continue
        src = summary.get("src") or {}
        sha = src.get("sha") or ""
        # 원문이 바뀌면(src.sha 변경) 기존 LLM 요약은 낡은 것 — 다시 후보로 올린다.
        # src_sha 가 없는 옛 요약도 변경 여부를 알 수 없어 한 번 재확인한다.
        source_changed = src.get("method") == "llm" and bool(sha) and (src.get("llm") or {}).get("src_sha") != sha
        if src.get("method") == "llm" and not args.refresh and not source_changed:
            continue
        if args.k and k not in args.k:
            continue
        ratio, chars = doc_stats(sha, summary)
        reason = "source_changed" if source_changed else needs_llm(summary, ratio, chars)
        if not reason:
            continue
        rows.append({"k": k, "path": f, "summary": summary, "sha": sha,
                     "reason": reason, "ratio": ratio,
                     "sale": sale_rank(summary), "score": summary.get("score") or 0})
    rows.sort(key=lambda r: (r["sale"], 0 if r["reason"] == "nospace" else 1, r["score"], r["k"]))
    return rows


def stats(args) -> int:
    rows = candidates(argparse.Namespace(**{**vars(args), "limit": 0}))
    reasons: dict[str, int] = {}
    srcs: dict[str, int] = {}
    load_index()
    for r in rows:
        reasons[r["reason"]] = reasons.get(r["reason"], 0) + 1
        sha = r.get("sha") or ""
        has_txt = bool(sha) and (TEXT_DIR / f"{sha}.txt").exists()
        key = "local_text" if has_txt else ("index" if sha in IDX else "archive")
        srcs[key] = srcs.get(key, 0) + 1
    total = len(list(SITE_SUMMARY.glob("*.json")))
    llm = sum(1 for f in SITE_SUMMARY.glob("*.json")
              if (load_json(f, {}).get("src") or {}).get("method") == "llm")
    log(json.dumps({"summaries": total, "already_llm": llm, "candidates": len(rows),
                    "by_reason": reasons, "by_ratio_source": srcs,
                    "indexed_docs": len(IDX), "has_pdf": sum(1 for _ in RAW_DIR.glob("*.bin"))}, ensure_ascii=False))
    return 0


# ---------------------------------------------------------------- 실행
def run(args) -> int:
    rows = candidates(args)
    log(f"대상 {len(rows):,}건 (모델 {args.model}, limit {args.limit or '전체'})")
    if args.limit:
        rows = rows[: args.limit]
    if not rows:
        return 0
    if args.dry_run:
        r = rows[0]
        sha = (r["summary"].get("src") or {}).get("sha") or ""
        text, text_src = doc_text(sha, r["summary"])
        if len(norm_text(text)) < 200:
            text, text_src = r["text"], "sections"
        log(f"[dry-run] {r['k']} ({r['reason']}, ratio {r['ratio']}, text {text_src}, {len(text)}자)")
        log(build_prompt(r["summary"], text, tables_of(sha, r["summary"])))
        return 0

    state = load_json(STATE, {})
    runs = state.get("runs") or []
    run_rec = {"at": now_iso(), "model": args.model, "limit": args.limit, "host": os.uname().nodename,
               "tried": 0, "written": 0, "no_gain": 0, "llm_failed": 0, "review": 0,
               "verified": 0, "dropped": 0, "seconds": 0}

    t0 = time.time()
    for n, r in enumerate(rows, 1):
        if args.budget_seconds and time.time() - t0 > args.budget_seconds:
            log(f"예산 초과 — {n - 1}건 처리하고 멈춥니다")
            run_rec["budget_exhausted"] = True
            break
        sha = (r["summary"].get("src") or {}).get("sha") or ""
        text, text_src = doc_text(sha, r["summary"])
        if len(norm_text(text)) < 200:      # 조판 복원이 실패한 문서는 규칙 구획으로
            text, text_src = r["text"], "sections"
        tables = tables_of(sha, r["summary"])
        prompt = build_prompt(r["summary"], text, tables)
        run_rec["tried"] += 1
        raw, secs = "", 0.0
        for attempt in (1, 2):
            try:
                raw, secs = ollama_chat(args.base, args.model, prompt, args.timeout, args.keep_alive)
                break
            except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as e:
                if attempt == 1:      # GPU 메모리 부족·일시 오류는 모델이 내려간 뒤 다시 된다
                    log(f"  · {r['k']} ollama 오류({str(e)[:80]}) — 15초 뒤 재시도")
                    time.sleep(15)
                    continue
                run_rec["llm_failed"] += 1
                log(f"  ! {r['k']} ollama 오류: {str(e)[:120]}")
                raw = ""
        if not raw:
            continue
        if args.debug:
            log(f"  [debug] {r['k']} 프롬프트 {len(prompt)}자 · {secs:.1f}s · 원문 {text_src} {len(text)}자 · 표 {len(tables)}")
            log("  [debug] raw: " + raw.replace("\n", " ")[:1400])
        out = parse_json_obj(raw)
        if not out:
            run_rec["llm_failed"] += 1
            log(f"  ! {r['k']} JSON 아님 ({secs:.0f}s): {raw[:80]!r}")
            continue
        verifier = Verifier(text, tables, r["summary"])
        llm = verify_output(out, verifier)
        run_rec["verified"] += verifier.ok_items
        run_rec["dropped"] += max(0, verifier.attempted - verifier.ok_items)
        used = sum(len(v) if isinstance(v, list) else (1 if v else 0) for v in
                   [llm["elig"], llm["benefits"], llm["limits"], llm["excl"], llm["reduc"],
                    llm["feat"], llm["lead"]])
        if args.debug:
            log("  [debug] verified: " + json.dumps(llm, ensure_ascii=False)[:1200])
            log("  [debug] dropped: " + " | ".join(verifier.dropped[:12]))
        if used < MIN_ITEMS:
            run_rec["no_gain"] += 1
            log(f"  - {r['k']} 검증 통과 {verifier.ok_items}/{verifier.attempted}건 — 규칙 요약 유지 ({secs:.0f}s)")
            continue
        empty = {"lead": "", "elig": [], "benefits": [], "limits": [], "excl": [],
                 "reduc": [], "feat": [], "spec": {}}
        base_clean, _, _ = merge_fields(r["summary"], empty)   # 정리만 한 규칙 기준선
        base_score = ps.score(base_clean)
        merged, changed, llm_used = merge_fields(r["summary"], llm)
        new_score = ps.score(merged)
        if llm_used == 0 and (r["summary"].get("src") or {}).get("method") != "llm":
            run_rec["no_gain"] += 1
            log(f"  - {r['k']} LLM 기여 없음 — 손대지 않음 ({secs:.0f}s)")
            continue
        if changed == 0 or new_score < base_score:
            run_rec["no_gain"] += 1
            log(f"  - {r['k']} 점수 하락 {base_score}→{new_score} — 규칙 요약 유지")
            continue
        merged["src"] = dict(r["summary"].get("src") or {})
        merged["src"]["method"] = "llm"
        merged["src"]["llm"] = {
            "model": args.model, "at": now_iso(), "seconds": round(secs, 1),
            "text": text_src, "tables": len(tables), "src_sha": r.get("sha") or "",
            **prompt_coverage(text, tables),
            "verified": verifier.ok_items, "dropped": len(verifier.dropped),
            "rule_score": r["summary"].get("score") or 0, "changed_fields": changed,
        }
        merged["score"] = new_score
        merged["updated_at"] = now_iso()
        if changed >= 6 or len(verifier.dropped) > verifier.ok_items:
            merged["review"] = True
            run_rec["review"] += 1
        run_rec["written"] += 1
        if args.write:
            r["path"].write_text(json.dumps(merged, ensure_ascii=False, separators=(",", ":")),
                                 encoding="utf-8")
        log(f"  + {r['k']} {r['reason']} {secs:.0f}s 검증 {verifier.ok_items}건 "
            f"(버림 {len(verifier.dropped)}) 점수 {r['summary'].get('score')}→{new_score}"
            + (" [review]" if merged.get("review") else ""))

    save_index()
    run_rec["seconds"] = round(time.time() - t0)
    runs = (runs + [run_rec])[-20:]
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"updated_at": now_iso(), "runs": runs}, ensure_ascii=False, indent=1) + "\n",
                     encoding="utf-8")
    log(json.dumps({"ok": True, **{k: run_rec[k] for k in
                                  ("tried", "written", "no_gain", "llm_failed", "verified", "dropped",
                                   "seconds")}}, ensure_ascii=False))
    if args.write and run_rec["written"] == 0:
        log("이번 실행에서 승급된 상품이 없습니다.")
    return 0


def build_index(args) -> int:
    """클라우드에서 공백 비율 색인을 만든다 — 아이맥에는 원문 텍스트 파일이 없다."""
    global IDX_DIRTY
    load_index()
    added = 0
    for f in sorted(SITE_SUMMARY.glob("*.json")):
        summary = load_json(f, {})
        sha = (summary.get("src") or {}).get("sha") or ""
        if not sha or sha in IDX:
            continue
        p = TEXT_DIR / f"{sha}.txt"
        if not p.exists():
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:  # noqa: BLE001
            continue
        IDX[sha] = [round(space_ratio(text), 4), len(text)]
        IDX_DIRTY = True
        added += 1
    save_index()
    log(json.dumps({"ok": True, "docs_indexed": len(IDX), "added": added}, ensure_ascii=False))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=400, help="이번 실행에서 승급할 상품 수")
    ap.add_argument("--model", default=os.environ.get("INSU_LLM_MODEL", "gemma3:4b"))
    ap.add_argument("--base", default=os.environ.get("OLLAMA_HOST_URL", "http://127.0.0.1:11434"))
    ap.add_argument("--keep-alive", default=os.environ.get("OLLAMA_KEEP_ALIVE", "2m"))
    ap.add_argument("--timeout", type=int, default=300, help="문서 한 건당 LLM 응답 대기(초)")
    ap.add_argument("--budget-seconds", type=int, default=0, help="이번 실행 전체 시간 예산(0=무제한)")
    ap.add_argument("--write", action="store_true", help="검증 통과 결과를 data/site/summary 에 저장")
    ap.add_argument("--dry-run", action="store_true", help="첫 대상의 프롬프트만 출력")
    ap.add_argument("--stats", action="store_true", help="대상 규모만 집계")
    ap.add_argument("--index", action="store_true", help="공백 비율 색인만 갱신(클라우드)")
    ap.add_argument("--debug", action="store_true", help="문서마다 프롬프트·원본 응답·버린 항목을 찍는다")
    ap.add_argument("--refresh", action="store_true", help="이미 llm 으로 승급된 상품도 다시")
    ap.add_argument("--only", default="", help="상품 키 하나만")
    ap.add_argument("--k", action="append", default=[], help="상품 키 여러 개(반복)")
    args = ap.parse_args()
    if args.index:
        return build_index(args)
    if args.stats:
        return stats(args)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
