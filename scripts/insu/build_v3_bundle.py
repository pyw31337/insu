#!/usr/bin/env python3
"""렛츠인슈 v3 풀사이트 번들(data.js) 빌드 — 저장소 안의 실측 데이터만 읽는다.

원자료(읽기 전용):
  data/insu_collection_stats.json · data/insu_live_intel.json · data/claim_examination_matrix.json
  data/vendor/insurance_disputes_db.json · data/vendor/klia_payout_disclosure.json
  data/site/cats.json · data/site/list/all.json · data/site/rankings_products.json · data/site/compare-public.json
  data/site/{product,summary,covdetail,compare}/<k>.json · assets/photos-credits.json · assets/brands/manifest.json

출력: <저장소>/data.js  (window.INSU + window.INSU.v3)
사용: python3 scripts/insu/build_v3_bundle.py
"""
import datetime
import json
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
SITE = os.path.join(DATA, "site")

sys.path.insert(0, os.path.join(ROOT, "scripts", "insu"))
from law_links import LawLinks  # noqa: E402

# 렛츠로(law) 판례·법안 검증 지도 — scripts/insu/build_law_links.py 가 렛츠로 원장과 대조해 만든다.
# 지도에 있는 항목만 내부 딥링크(law_url)를 붙이고, 공식 원문 링크(url·link)는 그대로 둔다.
LAW = LawLinks.load(ROOT)


def rj(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return json.load(f)


stats = rj("data/insu_collection_stats.json")
live = rj("data/insu_live_intel.json")
matrix = rj("data/claim_examination_matrix.json")
disputes = rj("data/vendor/insurance_disputes_db.json")
klia = rj("data/vendor/klia_payout_disclosure.json")
cmp_ = rj("data/site/compare-public.json")
cats = rj("data/site/cats.json")
brands_manifest = rj("assets/brands/manifest.json")
credits = rj("assets/photos-credits.json")
lst = rj("data/site/list/all.json")
meta = rj("data/site/meta.json")
rankings_raw = rj("data/site/rankings_products.json")
BY_K = {x["k"]: x for x in lst}


def _ts(value):
    try:
        return datetime.datetime.fromisoformat(str(value or "").replace("Z", "+00:00"))
    except Exception:  # noqa: BLE001
        return None


# 수집 통계(data/insu_collection_stats.json)와 사이트 메타(data/site/meta.json) 중
# 더 최근에 갱신된 실측치를 쓴다 — 일일 수집이 둘을 함께 갱신하지만 시각이 어긋날 수 있다.
_stats_up, _meta_up = _ts(stats.get("updated_at")), _ts(meta.get("updated_at"))
_latest_up = max([x for x in (_stats_up, _meta_up) if x], default=None)
documents = stats["documents"]["documents"]
_meta_docs = (meta.get("counts") or {}).get("documents")
if isinstance(_meta_docs, int) and _meta_up and (not _stats_up or _meta_up > _stats_up):
    documents = _meta_docs
built_at = (_latest_up.astimezone(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
            if _latest_up else datetime.date.today().isoformat())


# ---------- scenarios (16) ----------
scen = []
for s in matrix["claim_scenarios"]:
    ev = s.get("evidence", {})
    scen_precs = []
    for p in ev.get("precedents", []):
        item = {"court": p["court"], "case_no": p["case_no"], "decided": p["decided"],
                "holding": p["holding"], "direction": p.get("direction"), "url": p.get("url")}
        u = LAW.precedent_url(url=p.get("url"), case_no=p.get("case_no"))
        if u:
            item["law_url"] = u
        scen_precs.append(item)
    scen.append({
        "rule_id": s["rule_id"], "category": s["category"], "issue_name": s["issue_name"],
        "target_years": s["target_years"], "deny": s["insurer_denial_logic"],
        "clause": s["policy_clause"], "docs": s["required_documents"],
        "strategy": s["winning_defense_strategy"], "status": ev.get("status"),
        "outcome_note": ev.get("outcome_note"),
        "precedents": scen_precs,
    })

# ---------- disputes ----------
cases = disputes["cases"]
cat_ct = Counter(c.get("category") for c in cases)
tag_ct = Counter(t for c in cases for t in c.get("tags", []))
out_ct = Counter(c.get("outcome") for c in cases)


def short(x, n=140):
    t = (x.get("summary") or x.get("issue") or "").replace("\n", " ").strip()
    return t[:n]


fss_dec = [c for c in cases if c["source"] == "fss_decision"]
fss_case = [c for c in cases if c["source"] == "fss_case"]
fss_dec.sort(key=lambda c: c.get("date") or "", reverse=True)
fss_case.sort(key=lambda c: c.get("date") or "", reverse=True)
court_cases = [c for c in cases if c["source"] == "court"]
court_cases.sort(key=lambda c: c.get("date") or "", reverse=True)


def find_case(no):
    for c in court_cases:
        if c.get("case_no") == no:
            return c
    return None


holds = {}
for s in matrix["claim_scenarios"]:
    for p in s["evidence"].get("precedents", []):
        holds[p["case_no"]] = {"holding": p["holding"], "url": p.get("url"), "court": p["court"], "decided": p["decided"]}

stories = []
for no in ["2023다250746", "2021다201085, 201092", "2017다285109", "2022다216688"]:
    c = find_case(no)
    if c:
        st = {"kind": "판례", "court": c.get("court") or "대법원", "date": c.get("date"),
              "case_no": c.get("case_no"), "title": c.get("title"), "category": c.get("category"),
              "summary": short(c, 220), "holding": None}
        h = holds.get(c.get("case_no"))
        if h:
            st["holding"] = h["holding"]; st["url"] = h["url"]; st["court"] = h["court"]; st["decided"] = h["decided"]
        stories.append(st)
if "2021다201085, 201092" not in [s.get("case_no") for s in stories]:
    h = holds.get("2021다201085, 201092")
    if h:
        stories.insert(1, {"kind": "판례", "court": h["court"], "date": h["decided"], "decided": h["decided"],
                           "case_no": "2021다201085, 201092", "title": "보험금", "category": "화재·배상책임",
                           "summary": "아파트 누수로 인한 손해방지비용 범위가 문제된 사건",
                           "holding": h["holding"], "url": h["url"]})
for st in stories:
    u = LAW.precedent_url(url=st.get("url"), case_no=st.get("case_no"))
    if u:
        st["law_url"] = u

court_highlights = []
for no in ["2023다228244", "2023다282927", "2026다201325"]:
    c = find_case(no)
    if c:
        hl = {"case_no": c.get("case_no"), "date": c.get("date"), "category": c.get("category"),
              "title": c.get("title"), "summary": short(c, 300)}
        u = LAW.precedent_url(case_no=c.get("case_no"))
        if u:
            hl["law_url"] = u
        court_highlights.append(hl)
fss_pick = []
for c in fss_dec[:6]:
    fss_pick.append({"kind": "조정결정", "date": c.get("date"), "category": c.get("category"), "title": c.get("title"),
                     "outcome": c.get("outcome"), "case_no": c.get("case_no"), "summary": short(c, 200)})
for c in fss_case[:4]:
    fss_pick.append({"kind": "분쟁조정사례", "date": c.get("date"), "category": c.get("category"), "title": c.get("title"),
                     "outcome": c.get("outcome"), "summary": short(c, 200)})

# ---------- KLIA ----------
rows = klia["rows"]
big = [r for r in rows if not r.get("small_sample") and r["insurer"] != "합계"]
avg = next((r for r in rows if r["insurer"] == "합계"), None)
top_no_pay = sorted(big, key=lambda r: -r["no_pay_rate"])[:10]
top_fast = sorted([r for r in rows if not r.get("small_sample")], key=lambda r: -(r.get("fast_pay_ratio") or 0))[:3]
top_cancel = sorted([r for r in rows if not r.get("small_sample")], key=lambda r: -(r.get("cancel_after_claim") or 0))[:3]
top_extra = sorted([r for r in rows if not r.get("small_sample")], key=lambda r: -(r.get("extra_pay_ratio") or 0))[:3]

# ---------- compare (6 공시 비교표) ----------
want = ["mins_G004", "cancer_list", "guarantee_C004", "guarantee_C013", "guarantee_C015", "guarantee_C005"]
comp = {}
for c in cmp_["categories"]:
    if c["k"] in want:
        items = [p for p in c["p"] if p.get("p") is not None]
        items.sort(key=lambda p: p["p"])
        comp[c["k"]] = {"name": c["n"], "note": c.get("note"), "cond": c.get("cond"), "total": c["t"],
                        "items": [{"i": p["i"], "n": p["n"], "p": p["p"], "a": p.get("a")} for p in items]}

# ---------- categories / insurers / brands / live ----------
categories = [{"id": c["id"], "name": c["name"], "short": c["short"].strip(), "desc": c["description"],
               "products": c["products"], "versions": c["versions"], "docs": c["docs"], "insurers": c["insurer_count"]} for c in cats]
providers = live["providers"]
insurers = [{"id": p["id"].split("-")[1], "name": p["insurer"], "symbol": "assets/symbols/%s.png" % p["id"]} for p in providers]
brands = [{"name": b["name"], "symbol": b["symbol"]} for b in brands_manifest["brands"] if b.get("symbol")]
fss = [{"id": n["id"], "source_id": n["source_id"], "title": n["title"], "url": n["url"]} for n in live["fss_notices"][:12]]
precs = []
for p in live["law_crosslinks"]["precedents"]:
    seq = str(p.get("source_id") or "")
    item = {"case_name": p["case_name"], "case_number": p["case_number"], "judgment_date": p["judgment_date"],
            "court": p["court"], "url": p["official_url"], "seq": seq}
    u = LAW.precedent_url(seq=seq, case_no=p["case_number"], url=p["official_url"])
    if u:
        item["law_url"] = u
    precs.append(item)
bills = []
for b in live["law_crosslinks"]["bills"]:
    item = {"bill_no": b["bill_no"], "bill_name": b["bill_name"], "propose_dt": b["propose_dt"],
            "proc_result": b["proc_result"], "link": b["detail_link"]}
    u = LAW.bill_url(b["bill_no"], b["bill_name"])
    if u:
        item["law_url"] = u
    bills.append(item)

base = {
    "generated_at": built_at,
    "stats": {
        "documents": documents, "textExtracted": stats["documents"]["text_extracted"],
        "totalChars": stats["documents"]["total_text_chars"], "providers": stats["providers_total"],
        "products": stats["products"]["products"], "versions": stats["products"]["versions"],
        "links": stats["products"]["documents"], "insurersWithProducts": stats["products"]["insurers"],
        "kinds": stats["documents"]["kinds"],
        "byInsurer": sorted(stats["documents"]["by_insurer"].items(), key=lambda kv: -kv[1]),
        "updated_at": stats["updated_at"],
    },
    "live": {"fssCount": live["counts"]["fss_live_notices"], "precedents": live["counts"]["law_crosslinked_precedents"],
             "bills": live["counts"]["law_crosslinked_bills"], "updated_at": live.get("updated_at"),
             "fss": fss, "precs": precs, "billsList": bills},
    "scenarios": scen,
    "disputes": {"total": disputes["counts"]["total"],
                 "bySource": {"court": disputes["counts"]["court"], "fss_decision": disputes["counts"]["fss_decision"], "fss_case": disputes["counts"]["fss_case"]},
                 "categories": cat_ct.most_common(), "tags": tag_ct.most_common(), "outcomes": out_ct.most_common(),
                 "stories": stories, "fss": fss_pick, "courtHighlights": court_highlights,
                 "as_of": disputes.get("as_of"), "updated_at": disputes.get("updated_at")},
    "klia": {"as_of": klia["as_of"], "caveat": klia["caveat"], "metric": klia.get("metric_note"), "avg": avg,
             "topNoPay": top_no_pay, "topFast": top_fast, "topCancel": top_cancel, "topExtra": top_extra,
             "count": len(big) + 1},
    "compare": {"generated": cmp_["generated"], "cats": comp},
    "categories": categories,
    "insurers": insurers,
    "brands": brands,
}

compare_cats = base["compare"]["cats"]
# 개인정보 가드레일: 공시 표준조건 메타의 연령대 40대은 사용자 생일과 겹칠 수 있어 번들에서 제외
base["compare"].pop("standard", None)

def clean(s):
    if s is None:
        return ""
    s = str(s).replace("\uf000", " ").replace("\u3000", " ").replace("\xa0", " ")
    s = re.sub(r"[\t\r\n]+", " ", s)
    s = re.sub(r"\s{2,}", " ", s)
    return s.strip()


def strip_eq(s):
    return clean(str(s).replace("==", ""))


def norm_name(s):
    return re.sub(r"[\s()\[\]·,.\-–_/+ㆍ·]+", "", s)


def bigrams(s):
    return set(s[i:i + 2] for i in range(len(s) - 1))


def sim(a, b):
    A, B = bigrams(a), bigrams(b)
    if not A or not B:
        return 0.0
    return 2 * len(A & B) / (len(A) + len(B))


def load(sub, k):
    p = os.path.join(SITE, sub, k + ".json")
    if not os.path.exists(p):
        return None
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return None


# ---------- insurer symbols ----------
SYM = {}
for x in base["insurers"]:
    SYM[x["name"]] = x["symbol"]
for b in base["brands"]:
    SYM[b["name"]] = b["symbol"]
SYM["교보라이프플래닛생명"] = "assets/brands/kyobo-lifeplanet/symbol.png"

SHORT_ALIAS = {
    "DB손보": "DB손해보험", "KB손보": "KB손해보험", "하나손보": "하나손해보험", "농협손보": "NH손해보험",
    "롯데손보": "롯데손해보험", "한화손보": "한화손해보험", "신한라이프생명": "신한라이프",
    "교보라이프플래닛": "교보라이프플래닛생명", "신한EZ손해보험": "신한EZ손해보험",
    "카카오페이손해보험": "카카오페이손해보험", "AIA생명": "AIA생명",
}


def sym_short(short):
    nm = SHORT_ALIAS.get(short, short)
    return SYM.get(nm, "assets/symbols/insurer-001.png")


def sym_full(full):
    return SYM.get(full, "assets/symbols/insurer-001.png")


# ---------- fuzzy match disclosure items -> list products ----------
def match_item(item, cat_ok):
    ins = SHORT_ALIAS.get(item["i"], item["i"])
    cands = [x for x in lst if x["in"] == ins and x["st"] == "판매중" and x["c"] in cat_ok]
    if not cands:
        return None, 0.0
    n = norm_name(item["n"])
    # reject obvious conflicting qualifiers
    def conflict(xn):
        for q in ["노후실손", "간편", "유병력자", "계약전환용", "재가입용", "어린이", "오토바이", "임산부", "베이비", "청소년"]:
            if (q in item["n"]) != (q in xn):
                if q not in ("어린이", "오토바이", "계약전환용") or q in item["n"]:
                    return True
        return False
    best, bs = None, 0.0
    for x in cands:
        if conflict(x["n"]):
            continue
        s = sim(n, norm_name(x["n"]))
        if s > bs:
            best, bs = x, s
    return best, bs


# ---------- compareTabs (from real disclosure data) ----------
TAB_META = [
    ("mins_G004", "silson5", "실손 5세대", "min"),
    ("cancer_list", "cancer", "암보험", "min"),
    ("guarantee_C004", "driver", "운전자보험", "min"),
    ("guarantee_C013", "dental", "치아보험", "min"),
    ("guarantee_C015", "pet", "펫보험", "min"),
    ("guarantee_C005", "child", "어린이보험", "min"),
]
CAT_OK = {
    "mins_G004": {"indemnity_health"},
    "cancer_list": {"critical_illness"},
    "guarantee_C004": {"auto_driver"},
    "guarantee_C013": {"dental"},
    "guarantee_C015": {"pet_insurance"},
    "guarantee_C005": {"child_fetal"},
}
compare_tabs = []
disclosure_matches = {}  # k -> {tab, item}
for src_key, tid, title, _ in TAB_META:
    c = compare_cats[src_key]
    items = []
    for it in c["items"]:
        best, s = (None, 0.0)
        try:
            best, s = match_item(it, CAT_OK[src_key])
        except Exception:
            pass
        matched_k = best["k"] if (best is not None and s >= 0.72) else None
        items.append({
            "i": it["i"], "n": clean(it["n"]), "p": it["p"], "a": clean(it.get("a", "")),
            "k": matched_k, "sym": sym_short(it["i"]),
        })
        if matched_k and matched_k not in disclosure_matches:
            disclosure_matches[matched_k] = {"tab": tid, "p": it["p"], "i": it["i"], "n": clean(it["n"])}
    prices = [it["p"] for it in c["items"] if isinstance(it.get("p"), (int, float))]
    ratio = round(max(prices) / min(prices), 2) if prices else None
    _guide = None
    for it in items:
        if it["k"]:
            _cp = load("compare", it["k"])
            if _cp and _cp.get("guide"):
                g = _cp["guide"]
                _guide = {"name": clean(g.get("name", "")), "what": strip_eq(g.get("what", "")),
                          "check": [strip_eq(x) for x in (g.get("check") or [])],
                          "good": [strip_eq(x) for x in (g.get("good") or [])],
                          "bad": [strip_eq(x) for x in (g.get("bad") or [])]}
                break
    compare_tabs.append({
        "id": tid, "title": title, "name": clean(c.get("name", "")), "note": clean(c.get("note", "")),
        "cond": clean(c.get("cond", "") or ""), "total": c.get("total", len(items)),
        "min": min(prices) if prices else None, "max": max(prices) if prices else None, "ratio": ratio,
        "items": items, "guide": _guide,
    })

# ---------- categories (14 = 3대 진단비 folds cancer + brain_heart) ----------
CAT_META = {
    "indemnity_health": {"photo": "eye-machine", "issue": "5세대 개편(2026.5.6), 급여·비급여 분리 특약"},
    "critical_illness": {"photo": "mri", "issue": "유사암·경계성종양 감액, 원발부위 기준 분류", "group": "3대 진단비"},
    "comprehensive_health": {"photo": "hospital-ward", "issue": "간편심사 3N5, 갱신형 특약 구조"},
    "life_term": {"photo": "family-park", "issue": "해지환급금·납입구조, 상속·정기 설계"},
    "auto_driver": {"photo": "hero-rainroad", "issue": "변호사 선임비용, 무보험차 상해, 12대 중과실"},
    "auto": {"photo": "crash-car", "issue": "할인·할증, 운전자 범위, 자기차량 손해"},
    "child_fetal": {"photo": "child-doctor", "issue": "선천이상 담보, 납입면제 특약"},
    "dental": {"photo": "dental", "issue": "면책·감액 기간, 임플란트·보철 한도"},
    "dementia_care": {"photo": "family-park", "issue": "CDR 1~2점 기준, 간병인 사용일당"},
    "annuity_saving": {"photo": "city-gate", "issue": "공시이율·최저보증이율, 해지 손실"},
    "travel_leisure": {"photo": "travel-airport", "issue": "휴대품·항공 지연, 활동 범위"},
    "pet_insurance": {"photo": "pet-dog", "issue": "나이·품종 제한, 자기부담금"},
    "fire_property": {"photo": "fire-smoke", "issue": "재조달가액 기준, 일배책 누수 범위"},
    "civil_liability": {"photo": "leak-pipe", "issue": "일상생활배상책임, 누수·배상 한도"},
}
CAT_ORDER = list(CAT_META.keys())
cat_by_id = {c["id"]: c for c in base["categories"]}
cat_cards = []
for cid in CAT_ORDER:
    c = cat_by_id[cid]
    m = CAT_META[cid]
    cc = {"id": cid, "name": c["name"], "short": c["short"], "desc": c["desc"], "products": c["products"],
          "versions": c["versions"], "docs": c["docs"], "insurers": c["insurers"], "photo": m["photo"], "issue": m["issue"]}
    if cid == "critical_illness":
        cc["group"] = "3대 진단비"
        cc["subs"] = ["전체", "암", "뇌·심장", "단독"]
    cat_cards.append(cc)


# ---------- product normalization ----------
def norm_goodbad(arr):
    out = []
    if not arr:
        return out
    for x in arr:
        if isinstance(x, (list, tuple)) and len(x) >= 2:
            t = strip_eq(x[0]); d = strip_eq(x[1])
        elif isinstance(x, dict):
            t = strip_eq(x.get("t") or x.get("title") or ""); d = strip_eq(x.get("d") or x.get("desc") or "")
        else:
            t = strip_eq(x); d = ""
        if t:
            out.append({"t": t[:40], "d": d[:140]})
    return out


COV_LABEL = {
    "outpatient_disease": "질병 통원", "surgery_disease": "질병 수술", "care_hospital_day": "간병인 사용일당",
    "cancer_general": "일반암 진단", "cancer_minor": "유사암 진단", "brain_dx": "뇌혈관질환 진단",
    "heart_dx": "허혈심장질환 진단", "death_injury": "상해 사망", "death_any": "상해·질병 사망",
    "disability80": "80% 이상 후유장해", "hospital_day_injury": "상해 입원일당", "fracture_dx": "골절 진단",
    "fracture_surgery": "골절 수술", "burn_dx": "화상 진단", "icu_day": "중환자실 입원일당",
    "liability_daily": "일상생활 배상책임", "dental_crown": "치아 크라운", "dental_implant": "치아 임플란트",
    "surgery_injury": "상해 수술", "death_disease": "질병 사망", "driving_death": "교통사고 사망",
}


def coverage_chips(k, compare):
    chips = []
    cd = load("covdetail", k)
    if cd:
        for g in cd.get("g", []):
            if g.get("f") == "summary":
                continue
            for r in g.get("rows", []):
                if not isinstance(r, (list, tuple)) or len(r) < 3:
                    continue
                nm = clean(r[0]); val = clean(r[2])
                if nm and 2 <= len(nm) <= 22 and val and val != "—":
                    t = (nm + " " + val)
                    t = t[:24]
                    if t not in chips:
                        chips.append(t)
                if len(chips) >= 3:
                    break
            if len(chips) >= 3:
                break
    if len(chips) < 3 and compare:
        q = compare.get("quotes") or {}
        for ck, qv in q.items():
            v = clean(qv)
            if v and len(v) <= 26 and v not in chips:
                chips.append(v)
            if len(chips) >= 3:
                break
    if len(chips) < 3 and compare:
        rows = compare.get("rows") or []
        for r in rows:
            if isinstance(r, (list, tuple)) and len(r) >= 2:
                lbl = clean(r[1])
                if lbl and lbl not in chips and len(lbl) <= 18:
                    chips.append(lbl)
            if len(chips) >= 3:
                break
    return chips[:3]


def prem_of(k, compare):
    if compare:
        s = compare.get("self", {}) or {}
        pr = (s.get("price") or {}).get("prem") or {}
        m = pr.get("m")
        if isinstance(m, (int, float)) and m > 0:
            return int(m), clean(pr.get("basis", ""))
    return None, ""


def build_product(k, extra=None):
    x = BY_K.get(k)
    if not x:
        return None
    compare = load("compare", k)
    summary = load("summary", k)
    prod = load("product", k)
    good, bad, guide = [], [], None
    if compare:
        s = compare.get("self", {}) or {}
        good = norm_goodbad(s.get("good") or compare.get("good"))
        bad = norm_goodbad(s.get("bad") or compare.get("bad"))
        g = compare.get("guide") or {}
        if g:
            guide = {"name": clean(g.get("name", "")), "what": strip_eq(g.get("what", "")),
                     "check": [strip_eq(c) for c in (g.get("check") or [])],
                     "good": [strip_eq(c) for c in (g.get("good") or [])],
                     "bad": [strip_eq(c) for c in (g.get("bad") or [])]}
        if not good and guide:
            good = [{"t": t[:40], "d": ""} for t in guide.get("good", [])[:2]]
        if not bad and guide:
            bad = [{"t": t[:40], "d": ""} for t in guide.get("bad", [])[:2]]
    prem, basis = prem_of(k, compare)
    dm = disclosure_matches.get(k)
    if dm and prem is None:
        prem = dm["p"]; basis = "협회 공시 비교"
    age = x.get("age")
    age_txt = ""
    if isinstance(age, list) and len(age) == 2:
        age_txt = f"{age[0]}~{age[1]}세"
    elif isinstance(age, (int, float)) and age:
        age_txt = f"{int(age)}세"
    lead = clean((summary or {}).get("lead") or "")
    chips = coverage_chips(k, compare)
    if x["c"] == "indemnity_health":
        # 5세대 실손 약관 원문 규칙(js/silson.js) 기준 공통 구조를 대표 담보 칩으로
        chips = ["급여 자기부담 20%", "비중증 비급여 50%", "입원 1회 300만원 한도"]
    return {
        "k": k, "in": x["in"], "i": x["i"], "sym": sym_full(x["in"]), "n": clean(x["n"]), "c": x["c"],
        "sec": x.get("sec", ""), "st": x.get("st", ""), "tags": (x.get("tags") or [])[:4],
        "ageTxt": age_txt, "sell": x.get("d", ""), "prem": prem, "premBasis": basis,
        "good": good[:2], "bad": bad[:2], "chips": chips,
        "lead": lead[:150], "v": x.get("v", 0), "sc": x.get("sc", 0),
        "hasSummary": bool(summary), "hasCov": bool(load("covdetail", k)),
    }


# ---------- curated products per category ----------
SEL = {}
# disclosure-based categories
TAB_TO_CAT = {"silson5": "indemnity_health", "cancer": "critical_illness", "driver": "auto_driver", "dental": "dental",
              "pet": "pet_insurance", "child": "child_fetal"}
for tab in compare_tabs:
    cid = TAB_TO_CAT[tab["id"]]
    picks = [it for it in tab["items"] if it["k"]]
    # order by price, pick up to 6 spread (min/max included)
    picks.sort(key=lambda it: it["p"])
    if len(picks) > 6:
        idx = [0, 1, len(picks) // 3, (2 * len(picks)) // 3, len(picks) - 2, len(picks) - 1]
        picks = [picks[i] for i in sorted(set(idx))]
    SEL[cid] = [it["k"] for it in picks]

# 3대 진단비 하위 탭: 뇌·심장 2개, 단독(3대질병보장형) 2개 보강
for sec_key, n_sub in (("brain_heart", 2), ("critical_illness", 2)):
    extra = []
    for x in lst:
        if x["c"] != "critical_illness" or x.get("sec") != sec_key or x["st"] != "판매중":
            continue
        compare = load("compare", x["k"])
        if not compare or not load("summary", x["k"]):
            continue
        s_ = compare.get("self", {}) or {}
        g_ = s_.get("good") or compare.get("good") or []
        b_ = s_.get("bad") or compare.get("bad") or []
        if not (g_ or b_):
            continue
        extra.append((len(g_) + len(b_), x.get("sc", 0), x["k"]))
    extra.sort(reverse=True)
    SEL.setdefault("critical_illness", [])
# 3대 진단비 서브 탭 대표 상품(뇌·심장 3개, 단독 3개) — 비교 데이터가 풍부한 상품으로 고정
SEL["critical_illness"] = SEL["critical_illness"][:6] + ["4efc5214df339b", "9748132b12f4e9", "5c4ca5b5db1de6", "a496b3e645e96d", "af19c8fecb883f", "341f9ae5e74611"]

# non-disclosure categories: top compare-rich active products
SCAN_META = {
    "comprehensive_health": 4, "life_term": 4, "auto": 4, "dementia_care": 4, "annuity_saving": 4,
    "travel_leisure": 4, "fire_property": 4, "civil_liability": 3,
}
for cid, n in SCAN_META.items():
    cands = []
    for x in lst:
        if x["c"] != cid or x["st"] != "판매중":
            continue
        compare = load("compare", x["k"])
        if not compare:
            continue
        s = compare.get("self", {}) or {}
        good = s.get("good") or compare.get("good") or []
        bad = s.get("bad") or compare.get("bad") or []
        if len(good) + len(bad) == 0 and not (compare.get("guide") or {}).get("good"):
            continue
        summary = load("summary", x["k"])
        if not summary:
            continue
        prem, _ = prem_of(x["k"], compare)
        score = (len(good) * 2 + len(bad) * 2) + (2 if prem else 0) + (x.get("sc") or 0) * 0.5 + (1 if compare.get("quotes") else 0)
        cands.append((score, x["k"]))
    cands.sort(reverse=True)
    SEL[cid] = [k for _, k in cands[:n]]

products = []
seen = set()
for cid in CAT_ORDER:
    for k in SEL.get(cid, []):
        if k in seen:
            continue
        p = build_product(k)
        if p:
            seen.add(k)
            products.append(p)

# sub filter names for 3대 진단비
SEC_KO = {"cancer": "암", "brain_heart": "뇌·심장", "critical_illness": "단독"}

print("products:", len(products), {c: sum(1 for p in products if p["c"] == c) for c in CAT_ORDER})

# ---------- detail products ----------
DETAIL_KEYS = ["1013a312465bef", "391c67acc5a238", "a1c0673cc2a4f0", "b7795afeadd503", "20ed9e04b95783"]
# ensure detail products are in products grid
for k in DETAIL_KEYS:
    if k not in seen:
        p = build_product(k)
        if p:
            products.append(p); seen.add(k)

GROUP_ORDER = ["cancer", "brain_heart", "surgery", "hospital", "dental", "disability_death", "living", "care",
               "indemnity", "etc"]
GROUP_KO = {"cancer": "암", "brain_heart": "뇌·심장", "surgery": "수술", "hospital": "입원·통원", "dental": "치아",
            "disability_death": "장해·사망", "living": "생활·배상", "care": "간병·치매", "indemnity": "실손", "etc": "기타"}


def build_coverage(k):
    cd = load("covdetail", k)
    if not cd:
        return []
    groups = []
    gs = [g for g in cd.get("g", []) if g.get("f") != "summary"]
    if not gs:
        gs = cd.get("g", [])
    gs.sort(key=lambda g: GROUP_ORDER.index(g.get("f")) if g.get("f") in GROUP_ORDER else 99)
    for g in gs:
        rows = []
        for r in g.get("rows", []):
            if not isinstance(r, (list, tuple)) or len(r) < 3:
                continue
            nm = clean(r[0]); ds = clean(r[1]); val = clean(r[2])
            if not nm or len(nm) < 2 or len(nm) > 44:
                continue
            if not val or val == "—":
                continue
            if len(val) > 60:
                val = val[:58] + "…"
            rows.append({"n": nm, "d": ds[:110], "v": val})
            if len(rows) >= 8:
                break
        if rows:
            groups.append({"h": GROUP_KO.get(g.get("f"), clean(g.get("h"))), "f": g.get("f"), "rows": rows})
        if len(groups) >= 5:
            break
    return groups


CASE_FOR = {
    "1013a312465bef": ["story:2023다250746", "fss:2026-09-17:추가검사"],
    "391c67acc5a238": ["story:2018-07-24", "fss:2026-09-17:질병으로"],
    "a1c0673cc2a4f0": ["fss:2026-06-19", "court:2023다228244"],
    "b7795afeadd503": ["fss:2026-01-16:말하는", "story:2018-07-24"],
    "20ed9e04b95783": ["story:2022다216688", "fss:2026-01-16:의학적"],
}


def build_case_refs(keys):
    out = []
    for key in keys:
        parts = key.split(":")
        if parts[0] == "story":
            for s in base["disputes"]["stories"]:
                if s.get("case_no", "").startswith(parts[1]):
                    ref = {"kind": "판례" if s["kind"] == "판례" else "조정결정", "src": s.get("court", "금융감독원"),
                           "date": s.get("date", ""), "no": s.get("case_no", ""),
                           "title": clean(s.get("title", ""))[:90], "body": clean(s.get("holding") or s.get("summary") or "")[:260],
                           "url": s.get("url", "")}
                    if s.get("law_url"):
                        ref["law_url"] = s["law_url"]
                    out.append(ref)
        elif parts[0] == "fss":
            for s in base["disputes"]["fss"]:
                if len(parts) > 2 and parts[2] in s.get("title", ""):
                    out.append({"kind": "분쟁조정", "src": "금융감독원", "date": s.get("date", ""), "no": f"조정 {s.get('case_no','')}호",
                                "title": clean(s.get("title", ""))[:90], "body": clean(s.get("summary", ""))[:260], "url": ""})
                    break
        elif parts[0] == "court":
            for s in base["disputes"]["courtHighlights"]:
                if s.get("case_no") == parts[1]:
                    ref = {"kind": "판례", "src": "대법원", "date": s.get("date", ""), "no": s.get("case_no", ""),
                           "title": clean(s.get("title", ""))[:90], "body": clean(s.get("summary", ""))[:260], "url": ""}
                    if s.get("law_url"):
                        ref["law_url"] = s["law_url"]
                    out.append(ref)
    return out


details = {}
for k in DETAIL_KEYS:
    x = BY_K.get(k)
    if not x:
        continue
    sm = load("summary", k) or {}
    pr = load("product", k) or {}
    cp = load("compare", k) or {}
    prod_list = build_product(k)
    versions = []
    for v in (pr.get("versions") or [])[:8]:
        docs = v.get("docs") or {}
        versions.append({"s": v.get("s", ""), "e": v.get("e", ""), "st": v.get("st", ""),
                         "docs": {"t": (docs.get("t") or [])[:2], "m": (docs.get("m") or [])[:2], "s": (docs.get("s") or [])[:2]}})
    # source lead
    lead = clean(sm.get("lead") or prod_list["lead"] or "")
    if not lead and pr.get("excerpt"):
        lead = clean(pr.get("excerpt"))
    feat = [clean(v) for v in (sm.get("feat") or []) if clean(v)][:3]
    excl = [clean(v) for v in (sm.get("excl") or []) if clean(v)][:3]
    caut = [clean(v) for v in (sm.get("caution") or []) if clean(v)][:3]
    reduc = [clean(v) for v in (sm.get("reduc") or []) if clean(v)][:2]
    sels = cp.get("self", {}) or {}
    detail = dict(prod_list)
    detail.update({
        "lead": lead[:220], "feat": feat, "excl": excl, "caution": caut, "reduc": reduc,
        "coverage": build_coverage(k),
        "versions": versions,
        "term": sels.get("term") or [], "pay": sels.get("pay") or [], "renew": sels.get("renew", ""),
        "cases": build_case_refs(CASE_FOR.get(k, [])),
        "summaryUrl": (sm.get("src") or {}).get("url", ""),
        "guide": (cp.get("guide") or {}),
    })
    details[k] = detail

print("details:", {k: (len(v["coverage"]), sum(len(g["rows"]) for g in v["coverage"]), len(v["versions"])) for k, v in details.items()})

# ---------- terms archive ----------
from collections import defaultdict
by_ins = defaultdict(list)
for x in lst:
    by_ins[x["in"]].append(x)

ARCHIVE_PRODUCTS = []
RECENT = []
for ins in base["insurers"]:
    cands = by_ins.get(ins["name"], [])
    # prefer active, high version count, recent
    cands = sorted(cands, key=lambda x: (x["st"] == "판매중", x.get("v", 0), x.get("d", "")), reverse=True)
    picked = 0
    for x in cands:
        if picked >= 6:
            break
        pr = load("product", x["k"])
        if not pr or not pr.get("versions"):
            continue
        vers = []
        for v in (pr.get("versions") or [])[:10]:
            docs = v.get("docs") or {}
            vers.append({"s": v.get("s", ""), "e": v.get("e", ""), "st": v.get("st", ""),
                         "docs": {"t": (docs.get("t") or [])[:2], "m": (docs.get("m") or [])[:2], "s": (docs.get("s") or [])[:2]}})
        AP = {"k": x["k"], "in": x["in"], "n": clean(x["n"]), "c": x["c"], "sec": x.get("sec", ""),
              "st": x.get("st", ""), "versions": vers}
        ARCHIVE_PRODUCTS.append(AP)
        picked += 1
        if vers:
            _d = vers[0]["docs"]
            RECENT.append({"s": vers[0]["s"], "in": x["in"], "n": clean(x["n"]), "k": x["k"], "c": x["c"],
                           "docs": len(_d["t"]) + len(_d["m"]) + len(_d["s"]), "st": vers[0]["st"]})

RECENT.sort(key=lambda r: r["s"], reverse=True)
recent_terms = RECENT[:12]
print("archive products:", len(ARCHIVE_PRODUCTS), "insurers with archive:", len(set(p["in"] for p in ARCHIVE_PRODUCTS)))

# ---------- silson timeline (from repos/insu/js/silson.js, 약관 원문 기준) ----------
silson = [
    {"gen": "1", "label": "1세대", "period": "2009.9.30 이전 가입", "from": "~2009-09-30",
     "in": "0%", "deduct": "5,000원 정액", "cap": "30만원", "out": "통원 1회 공제 5,000원 · 한도 30만원", "dosu": "별도 특약 없음",
     "highlights": ["급여·비급여 구분 없이 사실상 전액 보상(가입금액 한도)", "상품마다 조건이 달라 10% 공제형·한도 10~20만원형도 있음", "자기부담이 가장 낮은 대신 보험료 인상 폭이 큰 세대"],
     "change": "2010년 개편 전 자유설계 상품"},
    {"gen": "2", "label": "2세대", "period": "2009.10 ~ 2017.3 가입", "from": "2009-10-01",
     "in": "20% (연간 상한 200만원)", "deduct": "10,000원과 20% 중 큰 금액", "cap": "25만원", "out": "통원 10,000원과 20% 중 큰 금액 · 한도 25만원", "dosu": "기본 보장(한도 내)",
     "highlights": ["표준화 실손 도입: 급여·비급여 모두 보장", "2015.8 이전 선택형Ⅱ는 자기부담 10%", "도수·주사·MRI 모두 비급여 본보장에 포함"],
     "change": "2009.10 표준형·선택형 도입 — 자기부담 0% 종료"},
    {"gen": "3", "label": "3세대", "period": "2017.4 ~ 2021.6 가입", "from": "2017-04-01",
     "in": "20% (연간 상한 200만원)", "deduct": "10,000원과 20% 중 큰 금액", "cap": "25만원", "out": "통원 10,000원·20% 중 큰 금액 · 한도 25만원", "dosu": "도수 30%·연 350만원·연 50회",
     "highlights": ["3대 비급여(도수·주사·MRI)를 별도 특약으로 분리", "도수치료: 1회 2만원·30% 중 큰 금액, 연 350만원·50회 한도", "비급여 자기부담 20% (4세대 이전 가장 저렴한 세대)"],
     "change": "2017.4 착한 실손 — 3대 비급여 특약 분리"},
    {"gen": "4", "label": "4세대", "period": "2021.7 ~ 2026.5.5 가입", "from": "2021-07-01",
     "in": "비급여 30% (급여 20%)", "deduct": "30,000원과 30% 중 큰 금액", "cap": "20만원", "out": "비급여 30,000원과 30% 중 큰 금액 · 한도 20만원", "dosu": "도수 30%·연 350만원·연 50회",
     "highlights": ["급여(20%·한도 20만원)와 비급여(30%·한도 20만원) 특약 분리", "보험료를 낮추는 선택형 할인특약(도수·주사 면책) 선택 가능", "5년 재가입 주기 도입(2023.1 개편 이후)"],
     "change": "2021.7 4세대 — 급여·비급여 특약 분리"},
    {"gen": "5", "label": "5세대", "period": "2026.5.6 이후 가입", "from": "2026-05-06",
     "in": "비중증 비급여 50% · 1회 입원 지급 한도 300만원", "deduct": "50,000원과 50% 중 큰 금액", "cap": "20만원", "out": "비중증 비급여 50,000원과 50% 중 큰 금액 · 한도 20만원", "dosu": "비중증 비급여 특약에서 도수·체외충격파·주사 제외",
     "highlights": ["비중증 비급여 자기부담 50%, 중증(산정특례)은 30%", "급여는 20%·한도 20만원 유지(건강보험 본인부담률 적용)", "비중증 비급여 특약은 근골격계 이학요법·체외충격파·주사료 면책", "2026.7 도수치료 관리급여(1회 43,850원·본인부담 95%·연 15회) 시행"],
     "change": "2026.5.6 5세대 시행 — 비중증 비급여 50% 자기부담"},
]

# ---------- rankings ----------
def trim_rows(rows, n=12):
    out = []
    for r in rows[:n]:
        o = {"rank": r.get("rank"), "insurer": r.get("insurer"), "value": r.get("value"), "share": r.get("share")}
        iid = r.get("insurer_id")
        if iid and iid.startswith("insurer-"):
            o["sym"] = f"assets/symbols/{iid}.png"
        out.append(o)
    return out


life = rankings_raw["life"]
nonlife = rankings_raw["nonlife"]
rankings = {
    "updated_at": rankings_raw.get("updated_at", ""),
    "status": rankings_raw.get("status", []),
    "life": {
        "period": life.get("period", {}),
        "source": life.get("source", {}),
        "contracts": {
            "label": life["rankings"]["contracts_personal"]["label"],
            "unit": life["rankings"]["contracts_personal"]["unit"],
            "definition": life["rankings"]["contracts_personal"]["definition"],
            "rows": trim_rows(life["rankings"]["contracts_personal"]["rows"], 12),
        },
        "premium": {
            "label": life["rankings"]["premium_total"]["label"],
            "unit": life["rankings"]["premium_total"]["unit"],
            "definition": life["rankings"]["premium_total"]["definition"],
            "rows": trim_rows(life["rankings"]["premium_total"]["rows"], 12),
        },
        "class_totals": life.get("class_totals", []),
        "protection": {
            "label": life["class_rankings"]["protection"]["label"],
            "unit": life["class_rankings"]["protection"]["unit"],
            "rows": trim_rows(life["class_rankings"]["protection"]["rows"], 10),
        },
    },
    "nonlife": {
        "period": nonlife.get("period", {}),
        "source": nonlife.get("source", {}),
        "unit": nonlife.get("unit", "억원"),
        "total": {
            "label": nonlife["rankings"]["total"]["label"],
            "unit": nonlife["rankings"]["total"]["unit"],
            "definition": nonlife["rankings"]["total"]["definition"],
            "rows": trim_rows(nonlife["rankings"]["total"]["rows"], 12),
        },
        "general": {
            "label": nonlife["rankings"]["general"]["label"],
            "unit": nonlife["rankings"]["general"]["unit"],
            "rows": trim_rows(nonlife["rankings"]["general"]["rows"], 10),
        },
        "long_term": {
            "label": nonlife["rankings"]["long_term"]["label"],
            "unit": nonlife["rankings"]["long_term"]["unit"],
            "rows": trim_rows(nonlife["rankings"]["long_term"]["rows"], 10),
        },
        "classes": nonlife.get("industry_classes", []),
    },
}

# ---------- life scenes (12 photo cards) ----------
SC = {s["rule_id"]: s for s in base["scenarios"]}
life_scenes = [
    {"id": "indemnity_cataract_multifocal", "kind": "scenario", "cat": "병원·수술", "photo": "eye-exam", "name": "백내장 다초점", "q": "입원이 아니면 통원 한도 25만 원뿐?", "badge": "판례 확인"},
    {"id": "indemnity_chiro_10th_audit", "kind": "scenario", "cat": "병원·수술", "photo": "physio", "name": "도수치료 10회", "q": "주기 심사로 치료비가 거절됐다면", "badge": "분쟁 주의"},
    {"id": "surgery_hifu_uterine_fibroid", "kind": "scenario", "cat": "병원·수술", "photo": "hero-surgery", "name": "하이푸 자궁근종", "q": "절개·봉합이 없으면 수술비가 안 되나", "badge": "분쟁 주의"},
    {"id": "cancer_targeted_drug_offlabel", "kind": "scenario", "cat": "병원·수술", "photo": "hospital-ward", "name": "표적항암제", "q": "허가초과 처방은 치료비를 못 받나", "badge": "분쟁 주의"},
    {"id": "liability_water_leak_preservation", "kind": "scenario", "cat": "집·일상", "photo": "leak-pipe", "name": "아파트 누수", "q": "우리 집 바닥 철거·방수 공사비도 배상책임?", "badge": "판례 확인"},
    {"id": "dental_implant_bone_graft", "kind": "scenario", "cat": "집·일상", "photo": "dental-implant", "name": "치조골 이식", "q": "임플란트와 함께 받은 골이식 수술비", "badge": "분쟁 주의"},
    {"id": "traffic_victim_fault_ratio_680", "kind": "scenario", "cat": "운전·사고", "photo": "hero-crash", "name": "교통사고 중과실", "q": "경찰 조사 단계에도 변호사 선임비용이?", "badge": "분쟁 주의"},
    {"id": "cancer_c77_metastasis_primary", "kind": "scenario", "cat": "가족·아이", "photo": "mri", "name": "갑상선암 전이", "q": "림프절 전이(C77), 유사암이 아니라 일반암", "badge": "판례 확인"},
    {"id": "dementia_caregiver_cdr2", "kind": "scenario", "cat": "가족·아이", "photo": "family-park", "name": "경도 치매 간병", "q": "CDR 2점인데 간병인 사용일당이 거절", "badge": "분쟁 주의"},
    {"id": "guide_child_fetal", "kind": "guide", "cat": "가족·아이", "photo": "child-doctor", "name": "어린이·태아 보험", "q": "선천이상 담보와 납입면제, 무엇을 먼저 보나", "badge": "보종 가이드"},
    {"id": "guide_pet", "kind": "guide", "cat": "반려·여행", "photo": "pet-vet", "name": "반려견 진료", "q": "동물병원 진료비, 펫 보험은 어디까지", "badge": "보종 가이드"},
    {"id": "guide_travel", "kind": "guide", "cat": "반려·여행", "photo": "travel-plane", "name": "해외여행 보험", "q": "휴대품·항공 지연·질병, 지역과 기간이 가른다", "badge": "보종 가이드"},
]

# guide details for the 3 guide scenes
guides = {
    "guide_pet": {
        "catId": "pet_insurance", "title": "반려견 진료 — 펫 보험은 어디까지 보장할까",
        "summary": "반려동물의 질병·상해 치료비와 배상책임을 보장합니다. 나이·품종 제한과 자기부담금, 면책기간이 핵심입니다.",
        "bullets": ["가입 가능 나이(예: 0~97세까지 상품별 차이)와 품종 제한을 먼저 확인", "통원·입원·수술 자기부담률과 1회 한도, 연간 한도", "보장 개시일 전 증상(면책기간)과 갱신 시 보험료 재산정"],
        "docs": ["반려동물 등록번호·품종·나이(동물등록증)", "동물병원 진료기록부·검사 결과지(질병명·치료내역)", "진료비 세부 영수증(비급여·급여 구분)"],
        "compareTab": "pet", "compareKey": "guarantee_C015",
    },
    "guide_child_fetal": {
        "catId": "child_fetal", "title": "어린이·태아 보험 — 선천이상 담보와 납입면제",
        "summary": "태아 시기부터 자녀의 질병·상해를 준비하는 보종입니다. 선천이상 담보와 보험료 납입면제 특약이 핵심입니다.",
        "bullets": ["선천이상 담보의 보장 개시(출생 전후)와 한도", "납입면제 사유(암·뇌·장해 등)과 면제 범위", "세만기형과 갱신형의 보험료 차이"],
        "docs": ["출생증명서·가족관계증명서", "진단서·병원 진료기록(질병명·치료내역)", "청약 시 고지한 태아 검사 결과"],
        "compareTab": "child", "compareKey": "guarantee_C005",
    },
    "guide_travel": {
        "catId": "travel_leisure", "title": "해외여행 보험 — 휴대품·항공 지연·질병",
        "summary": "여행 중 질병·상해와 휴대품·항공 지연을 보장합니다. 지역·기간·활동 범위가 보장을 가릅니다.",
        "bullets": ["여행 지역(국내/해외, 국가별 제외 여부)과 보장 기간", "휴대품 도난·손해 한도와 항공 지연 환급 기준", "레저 활동(스쿠버·스키)·기저질환 관련 면책"],
        "docs": ["여행 일정표·항공권 사본", "현지 진료비 영수증·진단서(영문)", "경찰서 분실 신고서·항공사 지연 증명서"],
        "compareTab": "travel", "compareKey": None,
    },
}

# ---------- slides ----------
slides = [
    {"img": "hero-hospital.jpg", "tag": "실손 5세대", "title": "실손보험은 5세대, 2026년 5월 6일부터 달라졌습니다",
     "sum": "같은 5세대 실손인데도 월 보험료는 11,525원에서 31,697원까지 2.75배 차이. 공시된 15개 상품을 나란히 놓고 비교했습니다.",
     "cta": "5세대 실손 비교 보기", "page": "products.html#compare"},
    {"img": "eye-exam.jpg", "tag": "백내장 다초점", "title": "백내장 다초점 렌즈, 입원이면 받고 통원이면 못 받는다?",
     "sum": "법원은 단순 체류 시간이 아니라 ‘입원 필요성’의 실질을 봅니다. 서울서부지법 2024나44829 · 대법원 2022다216688.",
     "cta": "백내장 판정 보기", "scene": "indemnity_cataract_multifocal"},
    {"img": "leak-pipe.jpg", "tag": "아파트 누수", "title": "윗집 누수, 일상생활배상책임으로 우리 집 공사비까지 될까",
     "sum": "누수 탐지비와 손해 확대를 막는 공사비는 손해방지비용에 해당할 수 있습니다. 대법원 2021다201085.",
     "cta": "누수 판정 보기", "scene": "liability_water_leak_preservation"},
    {"img": "hero-court.jpg", "tag": "대법원 판례", "title": "갑상선암이 림프절로 번졌다면, 유사암 20%가 아니라 일반암 100%",
     "sum": "‘원발부위 기준 분류조항’은 설명의무 대상인 중요한 내용입니다. 대법원 2023다250746 파기환송.",
     "cta": "갑상선암 전이 보기", "scene": "cancer_c77_metastasis_primary"},
    # 숫자는 번들에 넣은 실측값에서 만든다 — 문구에 고정 숫자를 쓰면 수집이 늘 때마다 어긋난다
    {"img": "hero-contract.jpg", "tag": "약관 아카이브",
     "title": "가입하던 그날의 약관 원문, {:,}개 버전에서 바로 찾기".format(stats["products"]["versions"]),
     "sum": "{}개 보험사 {:,}건의 상품요약서·약관·사업방법서를 날짜별로 모았습니다. 가입일을 고르면 그날의 약관이 나옵니다.".format(stats["providers_total"], documents),
     "cta": "약관 원문 찾기", "page": "terms.html"},
]

# ---------- demo policies for me.html (clearly sample data) ----------
demo_policies = [
    {"id": "p1", "k": "20ed9e04b95783", "name": "let:care 실손의료비보험Ⅴ(2605)", "insurer": "롯데손해보험", "sym": sym_full("롯데손해보험"),
     "cat": "실손의료비", "catId": "indemnity_health", "premium": 31697, "cycle": "월", "start": "2026-06-12", "renew": "2027-06-12",
     "cover": "급여 5,000만원 · 비급여 1,000만원", "status": "활용"},
    {"id": "p2", "k": "1013a312465bef", "name": "무배당 현대해상 두배받는 암보험(Hi2607) 3종", "insurer": "현대해상", "sym": sym_full("현대해상"),
     "cat": "암보험", "catId": "critical_illness", "premium": 6680, "cycle": "월", "start": "2025-03-04", "renew": "2026-03-04",
     "cover": "일반암 진단비 · 항암치료비", "status": "활용"},
    {"id": "p3", "k": "3fc12c2c085cd6", "name": "무배당 하나더베스트 운전자보험(다이렉트)(2604)", "insurer": "하나손해보험", "sym": sym_full("하나손해보험"),
     "cat": "운전자보험", "catId": "auto_driver", "premium": 15976, "cycle": "월", "start": "2025-11-20", "renew": "2026-11-20",
     "cover": "교통사고처리지원금 · 변호사선임비", "status": "활용"},
    {"id": "p4", "k": "b7795afeadd503", "name": "치아보험(2501) 빠짐없이 튼튼하게 1형", "insurer": "삼성생명", "sym": sym_full("삼성생명"),
     "cat": "치아보험", "catId": "dental", "premium": 28600, "cycle": "월", "start": "2024-09-02", "renew": "2027-09-02",
     "cover": "임플란트 · 크라운 · 충전", "status": "감액기간"},
    {"id": "p5", "k": "391c67acc5a238", "name": "무배당 흥Good 뉴키즈 자녀보험(26.11)", "insurer": "흥국화재", "sym": sym_full("흥국화재"),
     "cat": "어린이보험", "catId": "child_fetal", "premium": 33700, "cycle": "월", "start": "2023-05-08", "renew": "2026-05-08",
     "cover": "선천이상 · 질병수술 · 납입면제", "status": "활용"},
]

# ---------- asset availability index (v3 상세가 없는 상품의 선택 JSON 존재 여부) ----------
def _keys(sub):
    d = os.path.join(SITE, sub)
    if not os.path.isdir(d):
        return ""
    return ",".join(sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json")))


asset_index = {"summary": _keys("summary"), "covdetail": _keys("covdetail"), "compare": _keys("compare")}

# ---------- build v3 namespace ----------
v3 = {
    "built_at": built_at,
    "slides": slides,
    "lifeScenes": life_scenes,
    "sceneCats": ["전체", "병원·수술", "집·일상", "운전·사고", "가족·아이", "반려·여행"],
    "catCards": cat_cards,
    "products": products,
    "details": details,
    "compareTabs": compare_tabs,
    "termsArchive": {"products": ARCHIVE_PRODUCTS, "recent": recent_terms},
    "silsonTimeline": silson,
    "rankings": rankings,
    "guides": guides,
    "demoPolicies": demo_policies,
    "secKo": SEC_KO,
    "photoCredits": credits,
    "assetIndex": asset_index,
    "kpis": {
        "documents": base["stats"]["documents"], "totalChars": base["stats"]["totalChars"],
        "providers": base["stats"]["providers"], "products": base["stats"]["products"],
        "versions": base["stats"]["versions"], "links": base["stats"]["links"],
        "disputes": base["disputes"]["total"], "fss": base["live"]["fssCount"],
        "precedents": base["live"]["precedents"], "bills": base["live"]["bills"],
        "noPayAvg": base["klia"]["avg"]["no_pay_rate"], "fastPayRatio": base["klia"]["avg"]["fast_pay_ratio"],
        "fastPayDays": base["klia"]["avg"]["fast_pay_days"],
        "updatedAt": built_at,
    },
}

out = {"window.INSU = ": base, "v3": v3}
js = "/* 렛츠인슈 v3 풀사이트 데이터 — 실측 수집 원문/공시 기반 (%s). 원자료: repos/insu/data (읽기 전용). 재생성: python3 scripts/insu/build_v3_bundle.py */\n" % built_at
js += "window.INSU = " + json.dumps(base, ensure_ascii=False, separators=(",", ":")) + ";\n"
js += "window.INSU.v3 = " + json.dumps(v3, ensure_ascii=False, separators=(",", ":")) + ";\n"
out_path = os.path.join(ROOT, "data.js")
with open(out_path, "w", encoding="utf-8") as f:
    f.write(js)
print("data.js bytes:", os.path.getsize(out_path))

# summary for later docs
summary = {
    "products": len(products),
    "byCat": {c: [p["k"] for p in products if p["c"] == c] for c in CAT_ORDER},
    "details": {k: {"name": v["n"], "ins": v["in"], "coverageGroups": len(v["coverage"]), "rows": sum(len(g["rows"]) for g in v["coverage"]), "versions": len(v["versions"]), "cases": len(v["cases"])} for k, v in details.items()},
    "compareTabs": [{"id": t["id"], "title": t["title"], "total": t["total"], "min": t["min"], "max": t["max"], "ratio": t["ratio"], "matched": sum(1 for i in t["items"] if i["k"])} for t in compare_tabs],
    "archive": len(ARCHIVE_PRODUCTS), "recent": len(recent_terms),
}
print(json.dumps(summary["compareTabs"], ensure_ascii=False))
