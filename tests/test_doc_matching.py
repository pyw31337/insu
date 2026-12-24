"""상품과 문서 잇기: 코드나 정리된 이름이 같아도 다른 상품 문서는 붙이지 않는다."""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/insu"))
import build_product_summaries as b
from build_site_v3 import same_product_name, series_mark


def test_same_code_other_product():
    assert not same_product_name("let:way 개인용자동차보험", ["(무) 롯데 실손의료보험(1501)"])
    assert not same_product_name("스크린골프보험", ["조건부계약 계약전환 제도성 특별약관"])
    assert same_product_name("무배당 KB 운전자보험(26.07)", ["KB운전자보험"]) and same_product_name(None, ["가"])


def test_series():
    assert series_mark("Super보험") != series_mark("Super보험Ⅲ") == series_mark("무배당 Super보험Ⅲ(s0908)")


def test_wrong_summary_removed(tmp_path, monkeypatch):
    s, p = tmp_path / "s", tmp_path / "p"
    s.mkdir(); p.mkdir()
    for k, doc in (("a", "실손의료보험"), ("b", "개인용자동차보험")):
        (p / f"{k}.json").write_text(json.dumps({"k": k, "n": "롯데 실손의료보험", "variants": []}))
        (s / f"{k}.json").write_text(json.dumps({"src": {"doc": doc}}))
    monkeypatch.setattr(b, "SITE_SUMMARY", s); monkeypatch.setattr(b, "SITE_PRODUCT", p)
    assert b.drop_wrong_summaries() == 1 and [f.name for f in s.iterdir()] == ["a.json"]


def test_daily_sync_keeps_registered_insurer():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from collect_korean_insu_live import keep_local_providers
    r = keep_local_providers({"providers": [{"id": "insurer-001"}]}, {"providers": [{"id": "insurer-001"}, {"id": "insurer-033"}]})
    assert [p["id"] for p in r["providers"]] == ["insurer-001", "insurer-033"] and r["count"] == 2


def test_fetal_note_does_not_break_age():
    from age_rules import main_age
    t = "피보험자 가입나이 및 보험료 납입주기 보험기간 가입나이 20년만기 0세(태아포함) ~ 15세 전기납 1세 ~ 15세 6. 가입한도"
    assert main_age(t, "어린이보험")[0] == [0, 15]
    t = "가입나이 최초계약 : 0세(태아포함) ~ 60세 최초가입계약 갱신계약 : 1세 ~ 99세 최초계약 : 5세 ~ 99세 재가입계약 갱신계약 : 6세 ~ 99세 3. 보험기간"
    assert main_age(t, "실손의료비보험(갱신형)")[0] == [0, 60]
    assert main_age("종피보험자 가입나이 1년만기 태아 17세 ~ 47세(다만, 여성에 한함) 8", "손주사랑건강보험")[0] is None
