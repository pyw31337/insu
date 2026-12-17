"""상품 상세 품질 회귀 테스트 — 요약서 PDF 표본 문구 기준.

실행: python3 scripts/qa/test_product_detail.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "insu"))

from build_coverage_tables import repair_swapped, tidy  # noqa: E402
from extract_specs import age_from_text, excerpt_for, spec_from_rows  # noqa: E402


def main() -> int:
    # 흥국화재 운전자보험 요약서 가입안내 표(공백 없이 붙은 PDF 텍스트)
    rows = [
        "보험기간 보험료 납입기간 가입나이 보험료 납입주기",
        "3년 만기 전기납 18~80세 월납 2개월납 3개월납 6개월납 연납",
        "15년 만기 10년납, 전기납",
        "20년 만기 10년납,15년납,전기납",
    ]
    spec = spec_from_rows(rows)
    assert "전기납" in spec["pay"] and "10년납" in spec["pay"], spec
    assert "3년 만기" in spec["term"] and "20년 만기" in spec["term"], spec
    age, _ = age_from_text("\n".join(rows))
    assert age == [18, 80], age

    # 납입기간/보험기간을 년 단위로만 적은 표
    spec2 = spec_from_rows(["보험기간 10년 20년 종신 납입기간 5년 10년"])
    assert "5년납" in spec2["pay"], spec2
    assert "10년" in spec2["term"] or "10년 만기" in spec2["term"], spec2

    # 요약: 제목을 떼고 문장 경계에서 자른다(단어 중간 잘림 금지)
    text = "◆ 상품의 특이사항 " + "이 상품은 운전 중 사고를 보장합니다. " * 40
    ex = excerpt_for(text, limit=200)
    assert ex.startswith("이 상품은"), ex[:40]
    assert ex.endswith(("…", "다.")) and "보장합…" not in ex, ex[-40:]

    # 담보표: 사유/금액 열 뒤바뀜 복구와 긴 사유 보존
    reason, amount = repair_swapped(
        "특정팔근육염증 진단비(골프엘보)",
        "보험기간 중 상해 또는 질병으로 인하여 특정팔근육염증으로 진단확정시 금액 지급",
    )
    assert "보험기간" in reason and amount == "금액 지급", (reason, amount)
    long_reason = tidy("피보험자가 상해를 입고 치료를 받은 경우 " * 10, 280)
    assert len(long_reason) > 110, len(long_reason)
    print("product detail tests ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
