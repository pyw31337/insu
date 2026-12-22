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
