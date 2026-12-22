"""상품요약서 본문에서 가격 자료를 읽는다 — 월 보험료 예시, 보험가격지수, 해지 때 환급률.

값마다 스스로 검산할 수 있을 때만 쓴다.
- 월 보험료: 해약환급금 예시표의 3개월 누계 ÷ 3. 6개월·1년 누계가 같은 보험료로 맞아떨어져야 한다.
- 보험가격지수: '보험가격지수' 설명 뒤의 남자·여자 짝. 업계 평균이 100 이다.
"""
from __future__ import annotations

import re

ROW = re.compile(r"^\s*(\d{1,2})\s*(개월|년)(?:도|차)?\s+([\d,]{3,}.*)$")
NUM = re.compile(r"(?<![\d.,])(\d[\d,]*(?:\.\d+)?)\s*(%?)|(?<=\s)(-)(?=\s|$)")
IDX_END = re.compile(r"계약자\s*배당|해약환급금에\s*관한|계약체결비용\s*(?:지수|및)|부가보험료\s*지수|예금자보호|보장범위\s*지수란|예상\s*해약환급금")
PAIR = re.compile(r"(?<![\d.,])(\d{2,3}\.\d{1,2})\s*%?\s+(\d{2,3}\.\d{1,2})(?![\d.,])\s*%?")
MF = re.compile(r"남\s*자?\s*(\d{2,3}(?:\.\d{1,2})?)\s*%?(?![\d,.세])[^%\d]{0,12}(?:[\d,]{3,7}\s+)?여\s*자?\s*(\d{2,3}(?:\.\d{1,2})?)\s*%?(?![\d,.세])")
VARIANT = re.compile(r"\d종|(?<!\d)\d형|간편|일반(?=심사|가입|고지)|표준체|건강체|기본형|체증형")


def _nums(s: str) -> list[float | None]:
    """납입보험료·환급금만 자리 그대로(환급률 % 는 음수로 표시해 구분)"""
    out = []
    for m in NUM.finditer(" " + s):
        if m.group(3):
            out.append(0.0)
        else:
            v = float(m.group(1).replace(",", "") or 0)
            out.append(-v - 1e-9 if m.group(2) or "." in m.group(1) else v)
    return out


def _basis(lines: list[str], i: int) -> tuple[str, int]:
    for j in range(i - 1, max(-1, i - 60), -1):
        s = re.sub(r"\s+", "", lines[j])
        if re.search(r"기준[:：]|가입기준|기준\)", s) and not re.search(r"위험률|산출기준", s):
            txt = " ".join(x.strip() for x in lines[j:min(j + 4, i)])
            m = re.search(r"(?:가입\s*)?기\s*준\s*[:：]?\s*(.*)", txt)
            b = re.split(r"[)>\]】]\s*(?=$|[(\[■▪①-⑳]|경과|구\s*분|남|여|-|단위|\d\s*\))|※|경과|구\s*분|\(?\s*단\s*위|■|▪", m.group(1))[0] if m else ""
            b = re.sub(r"[,/·\s]*(?:계약해당일\s*기준|만?원)?[,/\s(]*$", lambda x: "원" if "원" in x.group(0) else "", re.sub(r"\s+", " ", b)).strip(" :<>[(")
            if len(re.findall(r"(?:^| )[가-힣](?= |$|,)", b)) >= 3:     # 글자마다 띄어 쓴 조판
                b = re.sub(r"(?<=[가-힣\d]) (?=[가-힣])", "", b)
            b = re.split(r"[,(]?\s*계\s*약\s*해\s*당\s*일|\]\s*<", b)[0]
            b = re.sub(r"(?<=\d) (?=세|년|억|만|천)", "", b).strip(" ,")
            if re.match(r"특약|선택특약", s.lstrip("<([※■-")) and j and re.search(r"주계약.{0,3}기준", re.sub(r"\s+", "", lines[j - 1])):
                continue          # 주계약·특약 기준이 두 줄이면 주계약 줄을 쓴다
            if re.search(r"\d\s*세", b) and len(b) >= 6:
                return b, j
    return "", -1


def _sex(lines: list[str], i: int, at: int) -> str:
    """표가 남녀 두 칸이면 'mf', 한쪽만이면 'm'/'f', 모르면 ''"""
    head = " ".join(lines[max(at, i - 14, 0):i])
    if re.search(r"남\s*자?\s*(?:\([^)]*\)\s*)?여\s*자?(?=\s|$|\()", head):
        return "mf"
    last = ""
    for j in range(i - 1, max(-1, at - 4, i - 60), -1):
        m = re.findall(r"(남|여)\s*자?(?=\s|$|[\](),:]|\d{2}\s*세)", lines[j])
        if m and len(set(m)) == 1:
            last = "m" if m[-1] == "남" else "f"
            break
    return last


def premiums(text: str) -> list[dict]:
    """[{m, f, basis, r10}] — 해약환급금 예시표마다 하나, 문서 순서"""
    lines, out, i = text.splitlines(), [], 0
    while i < len(lines):
        m = ROW.match(lines[i])
        if not m or m.group(1) + m.group(2) != "3개월":
            i += 1
            continue
        rows, j = {}, i
        while j < len(lines) and j < i + 30:
            q = ROW.match(lines[j])
            if q:
                key = q.group(1) + q.group(2)
                if key in rows:
                    break
                rows[key] = _nums(q.group(3))
            j += 1
        a, b, y = rows["3개월"], rows.get("6개월"), rows.get("1년")
        i0, i = i, max(j, i + 1)
        if not a or not (b and y) or a[0] <= 0:
            continue

        def ok(n: int) -> bool:
            return (len(a) > n and len(b) > n and len(y) > n and a[n] > 0 and a[n] % 3 == 0
                    and abs(b[n] - 2 * a[n]) < 1 and abs(y[n] - 4 * a[n]) < 1)
        if not ok(0):
            continue
        basis, at = _basis(lines, i0)
        if not basis:
            continue
        sex = _sex(lines, i0, at)
        half = next((n for n in range(1, len(a)) if ok(n)), 0)
        r = {"basis": basis}
        if re.search(r"특약\s*기준", " ".join(lines[at:i0])):
            r["basis"] += " (특약 포함)"
        # 표 바로 위 제목에 적힌 종류 — 기준 문구에 없을 때가 많다
        r["v"] = " ".join(dict.fromkeys(VARIANT.findall(re.sub(r"\s+", "", " ".join([*lines[max(at - 3, 0):at], basis, *lines[at + 1:i0]])))))
        head = " ".join(lines[max(at - 3, 0):i0])
        if re.search(r"달러|USD", head):
            continue
        u = re.findall(r"단\s*위\s*[:：]?\s*(만|천)\s*원", head)
        unit = {"만": 10000, "천": 1000}[u[-1]] if u else 1
        ten = rows.get("10년") or []
        pct = [round(-v, 1) for v in ten if v is not None and v < 0]
        if sex == "mf" and half:
            r["m"], r["f"] = int(a[0] / 3) * unit, int(a[half] / 3) * unit
        elif sex in ("m", "f") and not half:
            r[sex] = int(a[0] / 3) * unit
        elif "여자" in basis.replace(" ", "") and "남" not in basis:
            r["f"] = int(a[0] / 3) * unit
        elif "남자" in basis.replace(" ", "") and "여" not in basis:
            r["m"] = int(a[0] / 3) * unit
        else:
            continue
        if unit > 1:
            r["about"] = 1        # 만원·천원 단위로 끊어 적은 표라 원 단위까지는 알 수 없다
        k = basis_key(basis)
        if k and k[0] >= 5000 and "종신" in text[:3000] and min(r.get("m", 9e9), r.get("f", 9e9)) < 5000:
            continue              # 종신보험 5천만원 이상이 월 5천원 미만이면 단위를 못 읽은 것이다
        if pct and pct[0] <= 200:
            r["r10"] = pct[0]
        out.append(r)
    return out


def price_index(text: str) -> list[dict]:
    """[{m, f, v}] v = 그 줄 앞에 적힌 종류 이름"""
    best = []
    for m in re.finditer(r"보\s*험\s*가\s*격\s*지\s*수", text):
        win = text[m.end():m.end() + 2600]
        e = IDX_END.search(win)
        win = win[:e.start()] if e else win
        if "참조" not in win[:900] and "역산" not in win[:900] and not re.match(r"[\s(%)]*남\s*자?\s+여", win):
            continue
        cut = max((x.end() for x in re.finditer(r"역산\)?\s*한\s*값|사업비율을\s*반영하여\s*계산한\s*값|지급을\s*위한\s*보험료", win)), default=0)
        body = win[cut:] if re.search(r"남", win[cut:]) or PAIR.search(win[cut:]) else win
        got = []
        flat = re.sub(r"\s+", " ", body)
        if "남" in win and "여" in win:
            for x in MF.finditer(flat):
                got.append((float(x.group(1)), float(x.group(2)), flat[max(0, x.start() - 90):x.start()]))
            if not got:
                last = 0
                for x in PAIR.finditer(flat):
                    got.append((float(x.group(1)), float(x.group(2)), flat[max(last, x.start() - 110):x.start()]))
                    last = x.end()
        got = [{"m": a, "f": b, "v": " ".join(dict.fromkeys(VARIANT.findall(v)))} for a, b, v in got if 40 <= a <= 500 and 40 <= b <= 500]
        if len(got) > len(best):
            best = got
    if not best:      # 지수 표가 설명보다 앞에 뽑힌 조판(삼성생명)
        m = re.search(r"보험가격지수\s*\n\s*보험가격지수란", text)
        head = text[max(0, m.start() - 1500):m.start()] if m else ""
        k = head.rfind("가입금액(만원)") if "가입금액(만원)" in head else head.rfind("\nQ\nA\n")
        if k >= 0:
            flat = re.sub(r"\s+", " ", head[k:])
            best = [{"m": float(x.group(1)), "f": float(x.group(2)), "v": ""} for x in MF.finditer(flat)
                    if 40 <= float(x.group(1)) <= 500 and 40 <= float(x.group(2)) <= 500 and "." in x.group(1)]
    return best


def packages(text: str) -> list[dict]:
    """손해보험 예시: '남자 40세 … 월납 14,327원' — 1년 누계가 12배로 표에 있어야 한다"""
    out = []
    for m in re.finditer(r"월\s*납\s*(?:보험료\s*)?[:：(]?\s*([\d,]{4,9})\s*원", text):
        won = int(m.group(1).replace(",", ""))
        if won < 100 or not re.search(rf"(?<![\d,]){won * 12:,}(?![\d,])", text[m.end():m.end() + 3500]):
            continue
        head = re.sub(r"\s+", " ", text[max(0, m.start() - 160):m.start()])
        g = list(re.finditer(r"(남|여)\s*자?\s*,?\s*\(?(\d{1,2})\s*세", head))
        if not g:
            continue
        tail = re.sub(r"\s+", " ", text[m.end():m.end() + 420])
        c = re.search(r"((?:기본계약|보통약관|선택계약|기본담보)\s*(?:\([^)]*\))?\s*[:：].*?)(?=경과\s*기간|\(단위|구\s*분|※|주\d?\)|$)", tail)
        pack = c.group(1).strip(" ·-●") if c else ""
        # 두 단 조판이라 다른 문장이 섞였거나 금액이 없는 묶음은 무엇의 보험료인지 알 수 없어 쓰지 않는다
        if re.search(r"합니다|습니다|가입기준|보험료총액|순보험료|지수|이율|책임준비|적립|환급금|\d\.\d+\s*%|\d년\s*[\d,]{5}|\bㅇ.*\bㅇ.*[<■]", pack) or not re.search(r"[\d,]+\s*(?:천|백)?만\s*원|\d\s*억", pack):
            continue
        out.append({"m" if g[-1].group(1) == "남" else "f": won, "basis": head[g[-1].start():].strip(" ,(") + ", 월납", "pack": pack if len(pack) <= 240 else pack[:240].rsplit(",", 1)[0].rsplit("만원", 1)[0] + "만원 …"})
    return out


def pick(items: list[dict], name: str, key: str) -> list[dict]:
    """상품 이름에 적힌 종류(1종·간편·일반)와 같은 것만. 가릴 수 없으면 전부"""
    want = set(VARIANT.findall(name))
    if want and len(items) > 1:
        for w in ({x for x in want if "종" in x}, {x for x in want if re.match(r"\d형", x)}, {x for x in want if x in ("간편", "일반")}):
            hit = [x for x in items if w and w <= set(VARIANT.findall(x.get(key) or ""))]
            if hit:
                items = hit
    for pat in (r"\d종", r"\d형"):       # 이름은 2종인데 자료는 1종 것뿐이면 쓰지 않는다
        w = {x for x in want if re.match(pat, x)}
        if len(w) == 1:
            items = [x for x in items if w & (s := {y for y in VARIANT.findall(x.get(key) or "") if re.match(pat, y)}) or not s]
    kind = {x for x in want if x in ("간편", "일반")}
    if len(kind) == 1:       # 일반심사형 상품에 간편심사형 값이 붙지 않게
        other = "간편" if "일반" in kind else "일반"
        items = [x for x in items if not (other in (x.get(key) or "") and not (kind & set(VARIANT.findall(x.get(key) or ""))))]
    return items


def basis_key(b: str) -> tuple | None:
    """(가입금액 만원, 나이, 내는 기간, 보험기간) — 같은 조건끼리만 보험료를 견준다"""
    b = re.sub(r"\s", "", b)
    a = re.search(r"([\d,]+)(억|천만|백만|만)", b)
    if "특약" in b:          # 특약 보험료가 섞인 예시는 주계약끼리의 비교가 아니다
        return None
    age, pay = re.search(r"(\d+)세(?!만기)", b), re.search(r"(\d+)년(?:월)?납|전기", b)
    if not (a and age and pay):
        return None
    amt = int(a.group(1).replace(",", "") or 0) * {"억": 10000, "천만": 1000, "백만": 100, "만": 1}[a.group(2)]
    term = re.search(r"\d+[세년]만기|종신", b)
    return amt, age.group(1), pay.group(0)[:4], term.group(0) if term else ""


def read(text: str, name: str, cat: str = "") -> dict:
    out = {}
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", text)
    pr = [] if cat == "pet_insurance" else [x for x in premiums(text) if re.search(r"\d\s*(?:천|백)?\s*만|억", x["basis"])]
    pk = [] if pr else packages(text)
    if pk:
        k = pick(pk, name, "basis")
        if k:
            out["prem"] = {a: b for a, b in k[0].items() if b}
    p = pick(pr, name, "v")
    if p:
        m = next((x for x in p if "m" in x), None)
        f = next((x for x in p if "f" in x and (not m or x["basis"] == m["basis"])), None) or next((x for x in p if "f" in x), None) if not m or "f" not in m else m
        base = m or f
        out["prem"] = {k: v for k, v in {"m": None if cat == "annuity_saving" else (m or {}).get("m"), "f": None if cat == "annuity_saving" else (f or {}).get("f"), "basis": base["basis"][:110], "about": base.get("about"), "r10": base.get("r10")}.items() if v is not None}
    ix = pick(price_index(text), name, "v")
    if ix:
        out["idx"] = {"m": [min(x["m"] for x in ix), max(x["m"] for x in ix)], "f": [min(x["f"] for x in ix), max(x["f"] for x in ix)]}
    return out


# ---------------------------------------------------------------- 나이·성별 보험료표
AGE_ROW = re.compile(r"^\D{0,14}?(\d{2})\s*세\s+([\d,]{4,11})\s*원?\s+([\d,]{4,11})\s*원?"
                     r"(?:\s+(?:\d{2}\s*세\s+)?([\d,]{4,11})\s*원?\s+([\d,]{4,11})\s*원?)?\s*$")
AGE_LABEL = re.compile(r"고지\s*유형\s*[:：]?\s*(\d{3}\s*형)|(?<!\d)(\d\s*종)(?!\s*수술)|(?<!\d)(\d\s*형)|(순수보장형|만기환급형)")


def age_tables(text: str, name: str) -> list[dict]:
    """[{basis, v, rows: [[나이, 남, 여], …]}] — 요약서에 실린 나이별 보험료표.

    남·여 칸, 가입 기준 문구가 함께 있고 나이에 따라 값이 줄지 않는 표만 쓴다.
    칸이 네 개면 간편/일반, 건강체/표준체 비교표다. 어느 쪽인지 이름으로 가릴 수 없으면 버린다.
    """
    lines = [re.sub(r"\s+", " ", x).strip() for x in re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", text.replace("\r", "")).split("\n")]
    lines = [x for x in lines if x]
    blocks, cur = [], None
    for i, s in enumerate(lines):
        m = AGE_ROW.match(s)
        if not m:
            continue
        v = [int(x.replace(",", "")) for x in m.groups()[1:] if x]
        gap = lines[cur["end"] + 1:i] if cur else []
        if cur and (not gap or len(gap) == 1 and re.match(r"㈜|※|주\)", gap[0])) and int(m[1]) > cur["rows"][-1][0] and len(v) == len(cur["rows"][-1]) - 1:
            cur["rows"].append([int(m[1]), *v])
            cur["end"] = i
        else:
            cur = {"at": i, "end": i, "rows": [[int(m[1]), *v]]}
            blocks.append(cur)
    out, prev = [], None
    normal = bool(re.search(r"일반\s*(?:심사|가입|고지)", name))
    easy = bool(re.search(r"간편|유병|\d\.\d+\.\d", name))
    for b in blocks:
        near = lines[max(0, b["at"] - 4):b["at"]]
        chained = prev is not None and b["at"] - prev["end"] <= 3 and prev.get("ok")
        b["ok"] = bool(chained or re.search(r"남\s*자?\s+여\s*자?", " ".join(near)))
        prev_end, prev = (prev["end"] if prev else -1), b
        if not b["ok"] or len(b["rows"]) < 2:
            continue
        wide = " ".join(lines[max(0, b["at"] - 45):b["at"]])
        rows = b["rows"]
        if len(rows[0]) == 5:
            around = " ".join(lines[max(0, b["at"] - 7):b["at"]] + lines[b["end"] + 1:b["end"] + 5])
            if re.search(r"표준체(?:\s*가입자)?(?:\s*보험료)?\s+(?:슈퍼)?(?:건강|우량)체", around):
                rows = [r[:3] for r in rows]
            elif re.search(r"건강체\s+표준체", around):
                rows = [[r[0], r[3], r[4]] for r in rows]
            elif re.search(r"간편|간소화", wide) and re.search(r"일반\s*심사|일반\s*상품", wide):
                if normal == easy:         # 이름만으로 어느 칸이 이 상품인지 모른다
                    continue
                rows = [[r[0], *(r[3:5] if normal else r[1:3])] for r in rows]
            else:
                continue
        elif normal and "간편" in wide and len(blocks) > 1:
            continue                      # 간편심사형과 나란히 실린 표에서 일반형 칸을 가릴 수 없다
        lab = [x for s in lines[max(prev_end + 1, b["at"] - 3):b["at"]] if len(s) < 40 for m in AGE_LABEL.finditer(s) for x in m.groups() if x]
        basis = ""
        above = range(b["at"] - 1, max(-1, b["at"] - 16), -1)
        for j in [*above[:6], *range(b["end"] + 1, min(b["end"] + 9, len(lines))), *above[6:]]:
            s = lines[j]
            if "기준" in s and re.search(r"년\s*납|만기|종신|전기납|가입금액", s + " ".join(lines[j + 1:j + 3])) and not re.search(r"합니다|습니다|해약환급금은", s):
                basis = " ".join(lines[j:j + (1 if re.search(r"원.{0,40}(?:년\s*납|납)|(?:년\s*납|납).{0,60}(?:원|구좌)", s) else 3)])
                break
        if not basis:
            basis = next((s for s in reversed(near) if re.search(r"(?:종신|만기).*년\s*납.*가입금액.*원", s)), "")
        basis = re.sub(r"^.*?기준\s*[:：\-*>]?\s*|좌\s*동.*$|\(?단위\s*[:：]?\s*(?:천|만)?원\)?.*$|구\s*분.*$|나이\s*남.*$|보험료\s*예시.*$|-\s*\d+\s*-.*$|※.*$|[>\]]\s*\(?\s*(?:단위.*)?$", "", basis).strip(" <>[]*-·,(")
        half = len(basis) // 2                       # 간편·일반 두 칸에 같은 기준이 적힌 표
        if len(basis) > 40 and basis[:half].strip(" *") == basis[half:].strip(" *"):
            basis = basis[:half].strip(" *")
        if easy and re.search(r"일반\s*심사", basis) or normal and "간편" in basis:
            continue
        g = re.search(r"지급형\s*(Ⅰ|Ⅱ)", name)
        if g and re.search(r"지급형\s*" + ("Ⅱ" if g[1] == "Ⅰ" else "Ⅰ"), basis):
            continue
        if not re.search(r"\d", basis) or not re.search(r"납|만기|종신", basis):
            continue
        u = re.search(r"단위\s*[:：]?\s*(천|만)\s*원", " ".join(lines[max(0, b["at"] - 8):b["at"]]))
        k = {"천": 1000, "만": 10000}[u[1]] if u else 1
        rows = [[a, m * k, f * k] for a, m, f in rows]
        if any(not 0.3 < m / f < 4 for _, m, f in rows) or any(y[c] < x[c] * 0.97 for x, y in zip(rows, rows[1:]) for c in (1, 2)):
            continue
        out.append({"basis": basis[:150], "v": re.sub(r"\s", "", lab[-1]) if lab else "", "rows": rows})
    want = re.findall(r"\d종", name)
    if want and any(o["v"].endswith("종") for o in out):
        out = [o for o in out if o["v"] in want]
    kind = next((x for x in ("순수보장형", "만기환급형") if x in name), "")
    if kind and any(o["v"] == kind for o in out):
        out = [o for o in out if o["v"] == kind]
    if len(out) > 1:
        named = [o for o in out if o["v"]]
        # 이름 없는 표가 여럿이면 무엇의 보험료인지 모른다. 간편형 상품은 첫 표가 제 것이다.
        out = named if named and len({o["v"] for o in named}) == len(named) else (out[:1] if "간편" in name else [])
    return out[:4]
