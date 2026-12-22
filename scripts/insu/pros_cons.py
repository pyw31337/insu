"""상품별 좋은 점·아쉬운 점 — 확인된 값에서만 만든다.

[제목, 설명] 두 칸이며 ==글==은 화면에서 강조한다. 자료가 없으면 빈 목록이다(지어내지 않는다).
가입금액 예시는 가입할 때 정하는 값이라 장단점의 근거로 쓰지 않는다.
"""
from __future__ import annotations

TAG_GOOD = {
    "비갱신": ["보험료가 오르지 않음", "처음 정한 보험료를 ==납입기간 끝까지== 냅니다."],
    "간편심사": ["병력이 있어도 가입 문턱이 낮음", "건강 질문이 적어 ==지병이 있는 사람==도 가입을 시도할 수 있습니다."],
    "만기환급": ["만기에 돌려받는 돈이 있음", "만기까지 유지하면 낸 보험료의 ==일부 또는 전부==를 돌려받는 유형입니다."],
    "해약환급금 미지급": ["같은 보장이면 보험료가 쌈", "해지 환급금을 없애거나 줄여 ==보험료를 낮춘== 유형입니다."],
    "해약환급금 일부지급": ["같은 보장이면 보험료가 쌈", "해지 환급금을 줄여 ==보험료를 낮춘== 유형입니다."],
    "순수보장": ["보험료가 낮은 유형", "만기 환급금이 없는 대신 ==보험료가 낮습니다.=="],
}
TAG_BAD = {
    "갱신형": ["보험료가 오를 수 있음", "정해진 기간마다 보험료를 ==다시 계산==합니다."],
    "간편심사": ["일반심사형보다 비쌈", "건강하다면 ==일반심사형을 먼저== 알아보는 편이 보험료가 쌉니다."],
    "해약환급금 미지급": ["중간에 해지하면 손해가 큼", "납입기간 중 해지하면 돌려받는 돈이 ==없거나 아주 적습니다.=="],
    "해약환급금 일부지급": ["중간에 해지하면 손해가 큼", "납입기간 중 해지하면 돌려받는 돈이 ==줄어듭니다.=="],
    "순수보장": ["만기에 돌려받는 돈이 없음", "보장만 받고 끝나는 유형입니다."],
    "재가입": ["나중에 보장이 바뀔 수 있음", "다시 가입할 때 ==그때 판매하는 약관==으로 바뀝니다."],
}


def won(n: int) -> str:
    return f"{n:,}원"


def span(a: list) -> str:
    return f"{a[0]}" if a[0] == a[1] else f"{a[0]}~{a[1]}"


def rank(mine, others: list, low: bool) -> bool:
    """비교 상품이 둘 이상이고 그중 가장 낮은가(low)·높은가"""
    return len(others) >= 2 and (mine < min(others) if low else mine > max(others))


def points(me: dict, peers: list[dict], tags: list[str], labels: dict, only: list, miss: list,
           samebasis: list, home: dict | None = None, life: bool = False) -> tuple[list, list]:
    good, bad = [], []
    price = me.get("price") or {}
    n = len(peers) + 1

    idx = price.get("idx")
    if idx:
        lo, hi = idx["m"]
        others = [p["price"]["idx"]["m"] for p in peers if (p.get("price") or {}).get("idx")]
        text = f"보험가격지수가 남자 =={span([lo, hi])}==입니다. 업계 평균은 100이고 낮을수록 보장에 비해 쌉니다."
        if hi < 95:
            most = rank(hi, [o[0] for o in others], True)
            good.append(["보장에 비해 보험료가 쌈", text + (f" 비교한 {len(others) + 1}개 상품 중 가장 낮습니다." if most else "")])
        elif lo > 105 and "간편" not in me["n"] and "간편심사" not in tags:      # 병력자용은 원래 높다
            most = rank(lo, [o[1] for o in others], False)
            bad.append(["보장에 비해 보험료가 비쌈", text + (f" 비교한 {len(others) + 1}개 상품 중 가장 높습니다." if most else "")])

    mine, same = (price.get("prem") or {}).get("m"), set(samebasis)
    eq = [(p["in"], p["price"]["prem"]["m"]) for p in peers if p["k"] in same]
    if mine and eq:
        vals = [v for _, v in eq]
        text = f"남자 월 =={won(mine)}==. 같은 조건에서 " + ", ".join(f"{i} {won(v)}" for i, v in eq) + "입니다."
        if mine < min(vals):
            good.append(["같은 조건에서 보험료가 가장 쌈", text])
        elif mine > max(vals):
            bad.append(["같은 조건에서 보험료가 가장 비쌈", text])

    if life and "r10" in price:
        others = [p["price"]["r10"] for p in peers if "r10" in (p.get("price") or {})]
        text = f"10년 뒤 해지하면 낸 돈의 =={price['r10']}%==를 돌려받는 예시입니다(비교 상품 {min(others or [0])}~{max(others or [0])}%)."
        if rank(price["r10"], others, False):
            good.append(["10년 뒤 돌려받는 비율이 가장 높음", text])
        elif rank(price["r10"], others, True):
            bad.append(["10년 뒤 돌려받는 비율이 가장 낮음", text])

    tops = [p["age"][1] for p in peers if p.get("age") and p["age"][1]]
    if me.get("age") and me["age"][1]:
        top = me["age"][1]
        if rank(top, tops, False):
            good.append(["나이가 많아도 가입 가능", f"=={top}세==까지 가입할 수 있습니다. 비교한 상품은 {max(tops)}세까지입니다."])
        elif rank(top, tops, True):
            bad.append(["가입 나이 제한이 낮음", f"=={top}세==까지만 가입할 수 있습니다. 비교한 상품은 {min(tops)}세 이상까지 받습니다."])

    if home:
        c = home["cells"]
        if "calc" in c:
            if "80%" in c["calc"][1]:
                bad.append(["적게 가입하면 보험금이 줄어듦", "가입금액이 ==집값의 80%보다 적으면== 그 비율만큼 보험금을 줄여 줍니다."])
            else:
                good.append(["적게 가입해도 보험금을 줄이지 않음", "가입금액 안에서 ==실제 손해를 전부== 보상합니다."])
        if c.get("leak", [""])[0] == "기본":
            good.append(["누수 피해가 기본 보장", "다른 상품은 대부분 ==특약으로 따로== 넣어야 합니다."])
        if "fire_liab" not in c:
            bad.append(["옆집 배상 보장을 확인하지 못함", "불이 옆집에 번졌을 때 물어줄 돈이 보장되는지 ==가입 전에 꼭 물어보세요.=="])
    if "gov" in (me.get("facts") or []):
        good.append(["보험료 지원", "보험료 일부를 ==정부와 지자체가== 냅니다."])

    def names(ks):
        return ", ".join(labels.get(k, k) for k in ks[:4]) + (f" 외 {len(ks) - 4}개" if len(ks) > 4 else "")

    if only:
        good.append(["다른 회사 요약서에는 없는 보장", f"=={names(only)}==. 비교한 {n}개 상품 중 이 상품에서만 확인했습니다."])
    if miss:
        bad.append(["다른 회사에는 있는데 못 찾은 보장", f"=={names(miss)}==. 요약서에 이름이 없을 뿐 특약으로 있을 수 있으니 확인하세요."])
    for t in tags:
        if t in TAG_GOOD:
            good.append(TAG_GOOD[t])
        if t in TAG_BAD:
            bad.append(TAG_BAD[t])
    seen = set()
    uniq = lambda xs: [x for x in xs if not (x[0] in seen or seen.add(x[0]))]  # noqa: E731
    return uniq(good)[:6], uniq(bad)[:6]
