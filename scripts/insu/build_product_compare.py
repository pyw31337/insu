"""상품별 '어떤 보험인가 · 특징 · 다른 회사와 비교' 데이터를 만든다 → data/site/compare/<k>.json

- 보장 항목은 상품요약서 본문에 이름이 있는 것만 센다. 못 찾은 것은 '없음'이 아니라 '요약서에서 찾지 못함'이다.
- 요약서가 없는 상품은 다른 회사의 비슷한 상품에서 확인한 내용을 따로 표시한다(그 회사 내용으로 단정하지 않는다).
- 비교 상대는 같은 보종·같은 구분(주계약/특약)의 판매 중 상품 가운데 이름이 비슷하고 문서가 있는 것, 회사마다 하나.

실행: python3 scripts/insu/build_product_compare.py   (원문 필요 — pull_archive.py 이후)
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "insu"))
from coverage_normalize import Taxonomy  # noqa: E402
import price_facts  # noqa: E402
from build_compare_tables import check  # noqa: E402
from evidence import quoted, squeeze  # noqa: E402
from pros_cons import points  # noqa: E402
from fire_topics import FACTS, TOPICS, scan  # noqa: E402

SITE = ROOT / "data" / "site"
TEXT = ROOT / "data" / "insu" / "document_text"
OUT = SITE / "compare"
MAX_PEERS = 4

# 비교표(home_fire.json) 줄 이름 → 보장 항목
HOME_KEY = {"fire": "fire", "storm": "storm", "quake": "quake", "leak": "leak", "theft": "theft", "elec": "elec", "glass": "glass", "newval": "replace",
            "fire_liab": "fire_liab", "daily": "daily_liab", "stay": "temp", "fine": "fine", "appl": "appliance", "body": "injury"}
TAXO = Taxonomy()
SUFFIX = re.compile(r"진단(?:비|급여금|보험금|자금|금)|수술(?:비|급여금|보험금|자금)|입원(?:일당|급여금|비|보험금|수당)|통원(?:비|일당|급여금)"
                    r"|치료(?:비|급여금|보험금|자금)|사망(?:보험금|특약|보장|$|\()|후유장[해애]|간병(?:인|비|자금|급여금)|배상책임|임플란트|크라운|브릿지")
# 담보 이름이 아니라 설명·안내 문장인 줄
SENTENCE = re.compile(r"제외|않|면책|Q\)|아니|경우|때|다만|단,|납입면제|의하여|따라|합니다|습니다|동의|한도는|관련\s*사항|나요|더라도|라\s*함은|이라|해당하|곱한"
                      r"|하여|되어|상품입니다|변경|지급률|지급하|보장받|이내로|다치게|대한|보험증권|개이상|짐으로|초과하는|법률상|조항|진단\s*확정|누가|\?|횟수|환급률")
TAG_TEXT = {
    "해약환급금 미지급": "납입기간 중에 해지하면 돌려받는 돈이 없거나 적은 대신 보험료를 낮춘 유형입니다.",
    "해약환급금 일부지급": "납입기간 중에 해지하면 돌려받는 돈이 줄어드는 대신 보험료를 낮춘 유형입니다.",
    "갱신형": "정해진 기간마다 보험료를 다시 계산해 오를 수 있습니다.",
    "비갱신": "처음 정한 보험료를 납입기간 끝까지 냅니다.",
    "간편심사": "건강 질문이 적어 병력이 있어도 가입 문턱이 낮은 대신, 일반심사형보다 보험료가 비쌉니다.",
    "단체": "개인이 아니라 회사나 단체가 가입하는 상품입니다.",
    "계약전환": "이미 가진 계약을 바꿀 때 쓰는 상품입니다.",
    "만기환급": "만기까지 유지하면 낸 보험료의 일부 또는 전부를 돌려받는 유형입니다.",
    "순수보장": "만기에 돌려받는 돈이 없는 대신 보험료가 낮은 유형입니다.",
    "재가입": "일정 기간마다 다시 가입하며, 그때 판매하는 약관으로 바뀝니다.",
}


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def base_name(n: str) -> str:
    """회사 이름·괄호 설명·판매 회차를 뺀 비교용 이름"""
    n = re.sub(r"[∙·․ㆍ‧･]", "·", n).replace("（", "(").replace("）", ")")
    n = n.replace("III", "Ⅲ").replace("II", "Ⅱ").replace("(I)", "(Ⅰ)")
    n = re.sub(r"\((?:구|舊)[^)]*(?:\([^)]*\))*[^)]*\)?.*$", "", n)
    n = re.sub(r"\(?(?:무배당|무)\)?|다이렉트|삼성화재|삼성생명|현대해상|메리츠|프로미라이프|프로미|흥Good|하나더퍼스트|let:\w+|KB|AIG|교보|한화생명|한화|동양|신한|DB|NH|라이나", "", n)
    n = re.sub(r"\(?(?:Hi)?\d{4}(?:\.\d+)?\)?", "", n)
    return re.sub(r"\s+", "", n)


def grams(s: str) -> set:
    s = re.sub(r"보험|\W", "", s)
    return {s[i:i + 2] for i in range(len(s) - 1)} or {s}


def fire_kind(n: str) -> str:
    if "풍수해" in n:
        return "storm"
    if "도난" in n:
        return "theft"
    if "전기차" in n:
        return "ev"
    if "변호사" in n:
        return "legal"
    if re.search(r"사업장|재물|비즈|소상공인|배상책임", n):
        return "biz"
    return "home" if re.search(r"주택|아파트|화재|빌종합", n) else "fire_property"


def other_kind(p: dict) -> str:
    """보종이 정해지지 않은 상품의 설명 고르기 — 이름이나 공시 분류에 분명히 적힌 것만"""
    n, k = p["n"], f"{p.get('group') or ''} {p.get('kind') or ''}"
    for pat, g in ((r"제도|할인|안내|지정|면제|분할|선지급|추가적용", "rule"), (r"휴대폰|모바일|기기", "device"), (r"신용|대출", "loan"),
                   (r"실손", "indemnity_health"), (r"단체", "group"), (r"암(?!호)|뇌|심근|심장", "critical_illness"), (r"간병|치매|요양", "dementia_care"),
                   (r"배상", "civil_liability"), (r"연금|저축", "annuity_saving"), (r"종신|정기", "life_term"),
                   (r"상해|재해|교통|부상|골절", "injury"), (r"건강|질병|수술|입원|통합|종합", "comprehensive_health")):
        if re.search(pat, n):
            return g
    return "injury" if "상해" in k and "질병" not in k else ""


def coverage_names(text: str) -> dict[str, str]:
    """{표준 담보 key: 원문 줄}"""
    hit = {}
    for line in text.splitlines():
        line = re.sub(r"\s+", " ", line).strip(" -·ㆍ◦○•∙□¡.")
        if not 4 <= len(line) <= 48 or not SUFFIX.search(line):
            continue
        bare = re.sub(r"\([^)]*제외[^)]*\)", "", line)
        if SENTENCE.search(bare):
            continue
        it = TAXO.canonical(bare)
        if not it or it["key"] == "indemnity_limit":
            continue
        key = it["key"]
        if key == "liability_daily" and not re.search(r"일상|가족", bare):     # 대인·대물 같은 다른 배상책임
            continue
        if key == "outpatient_disease" and "수술" in bare:
            continue
        hit.setdefault(key, line)
    return hit


ONE_AMOUNT = re.compile(r"^\s*(?:최대\s*)?\d[\d,. ]*(?:억|천만|백만|만|천)?\s*(?:\d[\d,]*\s*만)?\s*원\s*(?:한도)?\s*(?:\([^)]{0,16}\))?\s*$")


def won_text(v: int) -> str:
    eok, man = divmod(v, 100_000_000)
    man, rest = divmod(man, 10_000)
    return " ".join(x for x in (f"{eok}억" if eok else "", f"{man:,}만" if man else "", f"{rest:,}" if rest else "") if x) + "원"


def ratio_text(raw: str) -> str:
    """금액이 아니라 '가입금액의 몇 %'로 적힌 지급액"""
    raw = re.sub(r"[\x00-\x1f]", " ", raw)
    m = re.match(r"^\s*(?:특약)?\s*(?:보험)?\s*가입금액\s*(?:의\s*(\d{1,4})\s*%)?(?:\s*(?:지급|\(|,|$))", raw)
    if m:
        return f"가입금액의 {m[1]}%" if m[1] and m[1] != "100" else "가입금액 전액"
    if len(raw) < 90 and re.search(r"입원\s*1일당\s*(?:보\s*험)?\s*가입금액", raw):
        return "하루에 가입금액만큼"
    return ""


def amounts(p: dict) -> dict[str, list[str]]:
    """{담보 key: [금액, 요약서에 적힌 이름]} — 요약서 지급표에 금액이 하나로 분명히 적힌 것만"""
    out = {}
    if p["c"] in ("fire_property", "auto"):
        return out
    for k, v in (p.get("cov") or {}).items():
        it = TAXO.canonical(v.get("name") or "")
        if not it or it["key"] != k:
            continue
        name = re.sub(r"[\s\x00-\x1f]+", " ", v["name"]).strip(" ,-·_0123456789")
        if not v.get("won") or not ONE_AMOUNT.match(v.get("raw") or ""):
            ratio = "" if v.get("won") else ratio_text(v.get("raw") or "")
            if ratio and len(name) >= 3:
                half = re.search(r"1\s*년\s*미만.{0,60}50\s*%", v["raw"])
                out[k] = [ratio + (" (첫해는 절반)" if half else ""), name[:40]]
            continue
        # '…특약 500만원 10억원'은 보장금액이 아니라 가입할 수 있는 금액 범위다
        if re.search(r"한도[는가]|개인당|직접치료|특약|때|경우|사망시|가입금액|지급금액", re.sub(r"\s", "", name)) or len(name) < 3:
            continue
        out[k] = [{"daily": "하루 ", "case": "1회 "}.get(v.get("unit"), "") + won_text(v["won"]), name[:40]]
    return out


def price(p: dict, text: str) -> dict:
    """월 보험료 예시·보험가격지수·환급률. 협회 비교공시(표준조건)가 있으면 보험료는 그 값을 쓴다"""
    r = price_facts.read(text, p["n"], p["c"]) if text else {}
    pub = p.get("pub") or {}
    if pub.get("p") and p["c"] != "annuity_saving":
        r10 = (r.get("prem") or {}).get("r10")
        r["prem"] = {"m": pub["p"], "basis": "남자 40세 표준조건, 협회 비교공시", "src": "pub"}
        if p["c"] in ("pet_insurance", "child_fetal"):
            r["prem"]["basis"] = "표준조건, 협회 비교공시"
        if pub.get("c"):
            r["prem"]["pack"] = ", ".join(f"{a} {b}" for a, b in [x for x in pub["c"] if len(x[1]) <= 24][:4]) + (" …" if len(pub["c"]) > 4 else "")
            if not r["prem"]["pack"]:
                r["prem"].pop("pack")
        if r10 is not None:
            r["r10"] = r10
    elif "r10" in r.get("prem", {}):
        r["r10"] = r["prem"].pop("r10")
        if not {"m", "f"} & set(r["prem"]):
            r["r10b"] = r.pop("prem")["basis"]
    elif r.get("prem") and not {"m", "f"} & set(r["prem"]):
        r.pop("prem")
    if "idx" not in r and pub.get("x") and 40 <= pub["x"] <= 500 and p["c"] != "annuity_saving":
        r["idx"] = {"m": [pub["x"], pub["x"]]}
    return r


def read(p: dict) -> dict:
    """상품 하나에서 확인된 보장·사실"""
    r = {"cov": {}, "facts": {}, "doc": None, "price": {}}
    if p["group"] == "특약":           # 특약 여러 개가 문서 하나를 함께 써서 이름으로만 판단한다
        it = TAXO.canonical(p["n"])
        if it and it["key"] != "indemnity_limit":
            r["cov"][it["key"]] = p["n"]
        return r
    f = SITE / "summary" / f"{p['k']}.json"
    src = load(f)["src"] if f.exists() else {}
    t = TEXT / f"{src.get('sha')}.txt"
    if not t.exists():
        r["price"] = price(p, "")
        return r
    text = t.read_text(encoding="utf-8", errors="ignore")
    r["doc"] = {"d": src.get("kind"), "s": src.get("sale"), "u": src.get("url"), "t": src.get("text")}
    if p["c"] == "fire_property":
        r["cov"] = scan(text)
        r["facts"] = scan(text, FACTS)
        if p["kind2"] == "storm":        # 풍수해·지진재해는 상품 이름이 곧 주된 보장이다
            r["cov"].pop("fire", None)
            r["cov"].setdefault("storm", p["n"])
            if "지진" in p["n"]:
                r["cov"].setdefault("quake", p["n"])
        if p["kind2"] != "storm" or "온실" not in p["n"]:
            r["cov"].pop("greenhouse", None)
        else:
            r["cov"].setdefault("greenhouse", p["n"])
    elif p["c"] != "auto":               # 자동차보험은 담보 구성이 표준이라 이 축으로 비교할 것이 없다
        r["cov"] = coverage_names(text)
        if p["c"] in ("annuity_saving", "life_term"):
            r["cov"] = {k: v for k, v in r["cov"].items() if not k.startswith("dental")}
        r["facts"] = {k: v for k, v in scan(text, FACTS).items() if k == "tax"}
    r["amt"] = amounts(p)
    for k in r["amt"]:
        r["cov"].setdefault(k, p["cov"][k]["name"])
    r["price"] = price(p, text)
    ages = price_facts.age_tables(text, p["n"])
    if ages:
        r["price"]["ages"] = ages
    sq = squeeze(text)
    r["hand"] = {i: x for i, x in p.get("hand", {}).items() if quoted(x["q"], sq, p.get("terms", ""))}
    for i, k, q in (("storm_goods", "goods", "동산 특별약관(약관에서 확인)"), ("storm_glass", "glass", "유리창파손담보 특별약관(약관에서 확인)")):
        if i in r["hand"]:
            r["cov"].setdefault(k, q)
    if p.get("home"):                    # 직접 읽고 옮긴 표(home_fire.json)가 자동으로 찾은 것보다 정확하다
        r["home"], _ = check(p["home"], text)
        for i, (how, limit) in r["home"]["cells"].items():
            k = HOME_KEY.get(i)
            if k:
                r["cov"].setdefault(k, f"{how} 보장")
                r["amt"][k] = [how, limit or "금액은 가입할 때 정함"]
    return r


def slim(p: dict, r: dict) -> dict:
    out = {"k": p["k"], "i": p["i"], "in": p["in"], "n": p["n"], "age": p.get("age"), "term": (p.get("term") or [])[:4],
           "pay": (p.get("pay") or [])[:4], "renew": p.get("renew") or "", "cov": list(r["cov"]),
           "facts": list(r["facts"]), "hand": {i: x["v"] for i, x in (r.get("hand") or {}).items()}}
    out["amt"], out["price"] = r.get("amt"), r["price"]
    if r["doc"]:
        out["doc"] = {k: v for k, v in r["doc"].items() if v}
    return {k: v for k, v in out.items() if v not in (None, "", [], {})}


def main() -> int:
    guides = load(ROOT / "data" / "insu" / "product_guides.json")["guides"]
    hand = load(ROOT / "data" / "insu" / "product_facts.json")
    home = load(ROOT / "data" / "insu" / "compare_tables" / "home_fire.json")
    tables = {k: "fire" for k in [*home["products"], *home["no_text"]]}
    ps = [p for p in (load(f) for f in sorted((SITE / "product").glob("*.json"))) if p.get("status") == "판매중"]
    for p in ps:
        p["hand"], p["terms"] = hand["products"].get(p["k"], {}), hand.get("terms", {}).get(p["k"], "")
        p["home"] = home["products"].get(p["k"])
        p["kind2"] = fire_kind(p["n"]) if p["c"] == "fire_property" else ""
        p["base"] = base_name(p["n"])
        p["g"] = grams(p["base"])
    with ProcessPoolExecutor() as ex:
        got = dict(zip([p["k"] for p in ps], ex.map(read, ps, chunksize=16)))
    label = {t[0]: t[1] for t in TOPICS + FACTS} | {i["key"]: i["label"] for i in TAXO.items}
    order = {k: n for n, k in enumerate([t[0] for t in TOPICS] + [i["key"] for i in TAXO.items])}

    for r in got.values():
        pr = r["price"].get("prem") or {}
        r["bk"] = None
    for p in ps:
        r = got[p["k"]]
        pr = r["price"].get("prem") or {}
        if pr.get("m") and not pr.get("src") and not pr.get("pack"):
            b = price_facts.basis_key(pr["basis"])
            r["bk"] = b and (*b, "간편" in p["n"] + pr["basis"])       # 간편심사는 간편심사끼리
    pool = defaultdict(list)
    for p in ps:
        if got[p["k"]]["cov"]:
            pool[(p["c"], p["group"] == "특약", p["kind2"])].append(p)
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    stat = Counter()
    for p in ps:
        mine, best = got[p["k"]], {}
        for q in pool[(p["c"], p["group"] == "특약", p["kind2"])]:
            if q["i"] == p["i"]:
                continue
            sim = 1.0 if q["base"] == p["base"] else len(p["g"] & q["g"]) / len(p["g"] | q["g"])
            if p["c"] == "other" and sim < 0.3:      # 미분류 보종은 이름이 비슷할 때만 비교한다
                continue
            if ("단체" in p["n"]) != ("단체" in q["n"]):
                continue
            tags = len((set(p["tags"]) & set(q["tags"])) - {"무배당"}) - len((set(p["tags"]) ^ set(q["tags"])) & {"간편심사", "갱신형", "어린이·자녀", "펫", "계약전환"})
            score = 3 * sim + 0.4 * tags + (0.3 if q.get("age") else 0) + min(len(got[q["k"]]["cov"]), 10) * 0.03 + 0.15 * len({"prem", "idx"} & set(got[q["k"]]["price"])) + (0.3 if mine["bk"] and mine["bk"] == got[q["k"]]["bk"] else 0)
            if q["i"] not in best or score > best[q["i"]][0]:
                best[q["i"]] = (score, sim, q)
        peers = [(s, q) for _, s, q in sorted(best.values(), key=lambda x: (-x[0], x[2]["k"]))[:MAX_PEERS]]
        n = len(peers)
        cnt = Counter(c for _, q in peers for c in got[q["k"]]["cov"])
        srt = lambda ks: sorted(ks, key=lambda k: order.get(k, 999))  # noqa: E731
        has = bool(mine["doc"] and mine["cov"])
        doc = {"k": p["k"], "guide": guides.get(p["kind2"]) or guides.get(other_kind(p) if p["c"] == "other" else p["c"]),
               "self": slim(p, mine),
               "quotes": {k: mine["cov"][k] for k in srt(mine["cov"])} if mine["doc"] else {},
               "fact_quotes": mine["facts"],
               "tags": [[t, TAG_TEXT[t]] for t in p["tags"] if t in TAG_TEXT],
               "peers": [slim(q, got[q["k"]]) for _, q in peers],
               "same": sum(1 for s, _ in peers if s == 1.0)}
        if n >= 2:
            if has:
                doc["only"] = srt(k for k in mine["cov"] if cnt[k] == 0)
                doc["miss"] = srt(k for k, c in cnt.items() if c * 3 >= n * 2 and k not in mine["cov"])
            else:
                doc["common"] = srt(k for k, c in cnt.items() if c >= 2 and c * 2 >= n)
        used = set(mine["cov"]) | set(cnt)
        doc["rows"] = [[k, label.get(k, k)] for k in srt(used)]
        doc["fact_rows"] = [[t[0], t[1]] for t in FACTS if t[0] in mine["facts"] or any(t[0] in got[q["k"]]["facts"] for _, q in peers)]
        doc["samebasis"] = [q["k"] for _, q in peers if mine["bk"] and got[q["k"]]["bk"] == mine["bk"]]
        doc["hand_rows"] = [[r["id"], r["label"]] for r in hand["rows"] if r["id"] in (mine.get("hand") or {}) or any(r["id"] in (got[q["k"]].get("hand") or {}) for _, q in peers)]
        if doc["hand_rows"] and p["kind2"] == "storm":
            doc["hand_note"] = hand["storm_note"]
        doc["good"], doc["bad"] = points(doc["self"], doc["peers"], p["tags"], label, doc.get("only", []), doc.get("miss", []),
                                         doc["samebasis"], mine.get("home"), p["c"] == "life_term")
        doc["table"] = tables.get(p["k"])     # 보험사·상품별 비교표(fire.html)로 가는 링크
        doc = {k: v for k, v in doc.items() if v not in (None, [], {}, 0)}
        (OUT / f"{p['k']}.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        stat["상품"] += 1
        stat["설명 있음"] += "guide" in doc
        stat["요약서에서 보장 확인"] += has
        ps_ = [got[q["k"]]["price"] for _, q in peers]
        year = [("year_prem" in (r.get("hand") or {})) for r in [mine] + [got[q["k"]] for _, q in peers]]
        stat["월 보험료 예시"] += "prem" in mine["price"]
        stat["보험가격지수"] += "idx" in mine["price"]
        stat["좋은 점"] += "good" in doc
        stat["아쉬운 점"] += "bad" in doc
        stat["나이별 보험료표"] += "ages" in mine["price"]
        stat["보장금액"] += bool(mine.get("amt"))
        stat["1년 보험료(직접 읽음)"] += year[0]
        stat["타사 2곳 이상 가격 비교"] += sum(bool({"prem", "idx"} & set(x)) for x in ps_) >= 2 or sum(year[1:]) >= 2
        stat["조건이 같은 보험료 비교"] += bool(doc.get("samebasis"))
        stat["비교 상대 2곳 이상"] += n >= 2
        stat["설명·보장·비교 모두 없음"] += "guide" not in doc and not has and not n
    print(dict(stat))
    return 0


if __name__ == "__main__":
    sys.exit(main())
