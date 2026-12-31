#!/usr/bin/env python3
"""렛츠인슈 원장 메타 인덱스 및 256-버킷 이름 해석 샤드 생성기.

규격: pyw31337/all/docs/ledger-link-contract.md & ledger-registry.json
- ledger/index.json (schema: lets.ledger_index.v1, owner: insu)
- ledger/name-shards/product/{00..ff}.json  (kind: insu_product)
- ledger/name-shards/insurer/{00..ff}.json  (kind: insu_insurer)
- ledger/name-shards/scene/{00..ff}.json    (kind: insu_scene)

해시 규칙 (lets-entity.js v1과 바이트 단위 동일):
  NFKC 정규화 -> 소문자 -> 앞뒤 공백 제거 및 연속 공백 1칸 정리
  h = (h * 31 + codePoint) % 256 -> 2자리 소문자 16진수 (00~ff)
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parents[2]
KST = datetime.timezone(datetime.timedelta(hours=9))
BUCKETS = 256

PREFIX_RE = re.compile(r"^(?:\(무\)|무배당\s*|\(배\)|유배당\s*)+")

# situations.html의 V3.lifeScenes / V3.guides와 일치하는 시나리오 짧은 이름·별칭 및 3개 보종 가이드
SCENE_SHORT_ALIASES: dict[str, tuple[str, list[str]]] = {
    "indemnity_cataract_multifocal": (
        "백내장 다초점",
        ["백내장", "다초점 인공수정체", "백내장 수술", "백내장 실손", "백내장 입원의료비"],
    ),
    "indemnity_chiro_10th_audit": (
        "도수치료 10회",
        ["도수치료", "체외충격파", "도수치료 부지급", "비급여 도수치료", "도수치료 실손"],
    ),
    "indemnity_mammotome_breast": (
        "맘모톰 유방절제",
        ["맘모톰", "진공보조 유방절제술", "유방 양성종양", "맘모톰 실손", "맘모톰 수술비"],
    ),
    "indemnity_rhinitis_septoplasty": (
        "비밸브재건술",
        ["비염 수술", "비중격만곡증", "비밸브재건술", "코성형 면책", "비염 실손"],
    ),
    "cancer_c77_metastasis_primary": (
        "갑상선암 전이",
        ["갑상선암 림프절 전이", "원발부위 기준", "유사암 일반암", "C77 전이암", "갑상선 전이암"],
    ),
    "cancer_d37_neuroendocrine": (
        "신경내분비종양",
        ["유암종", "직장 유암종", "신경내분비종양", "경계성종양", "D37.5"],
    ),
    "brain_i63_lacunar_infarction": (
        "열공성 뇌경색",
        ["열공성 뇌경색", "진구성 뇌경색", "무증상 뇌경색", "뇌졸중 진단비", "I63 뇌경색"],
    ),
    "heart_i21_unspecified_infarction": (
        "급성심근경색",
        ["급성심근경색증", "심근경색 돌연사", "심근효소", "I21 심근경색", "허혈심장질환 진단비"],
    ),
    "surgery_hifu_uterine_fibroid": (
        "하이푸 자궁근종",
        ["하이푸", "HIFU", "자궁근종 하이푸", "고강도 초음파 집속술", "하이푸 수술비"],
    ),
    "liability_water_leak_preservation": (
        "아파트 누수",
        ["일상생활배상책임", "누수 배상", "손해방지비용", "아파트 누수 배상", "배관 누수"],
    ),
    "dental_implant_bone_graft": (
        "치조골 이식",
        ["치조골 이식술", "임플란트 골이식", "골이식 수술비", "치아보험 임플란트"],
    ),
    "dementia_caregiver_cdr2": (
        "경도 치매 간병",
        ["경도 치매", "중등도 치매", "CDR 1점", "CDR 2점", "치매 간병인", "간병인 사용일당"],
    ),
    "indemnity_knee_cartistem": (
        "무릎 줄기세포 카티스템",
        ["카티스템", "BMAC", "골수흡인농축물", "무릎 줄기세포", "퇴행성 무릎관절염"],
    ),
    "cancer_targeted_drug_offlabel": (
        "표적항암제",
        ["표적항암제", "오프라벨 항암제", "허가초과 항암제", "타그리소", "키트루다"],
    ),
    "surgery_colon_polypectomy_grade": (
        "내시경 용종절제술",
        ["용종절제술", "대장 용종", "위 용종", "Polypectomy", "질병수술비 종수"],
    ),
    "traffic_victim_fault_ratio_680": (
        "교통사고 중과실",
        ["12대 중과실", "운전자보험 변호사선임비용", "형사합의금", "경찰조사단계 변호사"],
    ),
}

GUIDE_SCENES: list[dict] = [
    {
        "id": "guide_child_fetal",
        "label": "어린이·태아 보험",
        "hint": "보종 가이드",
        "aliases": ["어린이보험", "태아보험", "선천이상 담보", "어린이·태아 보험"],
    },
    {
        "id": "guide_pet",
        "label": "반려견 진료",
        "hint": "보종 가이드",
        "aliases": ["펫보험", "반려동물 보험", "반려견 보험", "동물병원 진료비"],
    },
    {
        "id": "guide_travel",
        "label": "해외여행 보험",
        "hint": "보종 가이드",
        "aliases": ["여행자보험", "해외여행자보험", "항공 지연", "휴대품 도난"],
    },
]


def normalize_name(value: object) -> str:
    """lets-entity.js의 searchText()와 바이트 단위로 동일한 정규화."""
    s = "" if value is None else str(value)
    s = unicodedata.normalize("NFKC", s).lower()
    t = s.strip()
    return "" if not t else re.sub(r"\s+", " ", t)


def shard_of(value: object) -> str:
    """lets-entity.js의 shardOf()와 바이트 단위로 동일한 256-버킷 해시."""
    s = normalize_name(value)
    h = 0
    for ch in s:
        h = (h * 31 + ord(ch)) % BUCKETS
    return f"{h:02x}"


def _empty_buckets() -> dict[str, dict[str, list[dict]]]:
    return {f"{i:02x}": {} for i in range(BUCKETS)}


def _add_entry(
    buckets: dict[str, dict[str, list[dict]]],
    key_raw: str,
    entry: dict,
) -> None:
    key = normalize_name(key_raw)
    if not key:
        return
    sh = shard_of(key)
    rows = buckets[sh].setdefault(key, [])
    eid = entry["id"]
    if not any(r["id"] == eid for r in rows):
        rows.append(entry)


def build_product_shards(root: pathlib.Path) -> tuple[int, dict[str, dict[str, list[dict]]]]:
    buckets = _empty_buckets()
    prod_dir = root / "data" / "site" / "product"
    files = sorted(prod_dir.glob("*.json"))
    seen_ids: set[str] = set()

    for path in files:
        doc = json.loads(path.read_text(encoding="utf-8"))
        pid = str(doc.get("k") or path.stem).strip()
        name = str(doc.get("n") or "").strip()
        insurer = str(doc.get("in") or "").strip()
        if not pid or not name:
            continue
        seen_ids.add(pid)
        entry: dict[str, object] = {"id": pid, "label": name}
        if insurer:
            entry["hint"] = insurer

        keys = [name]
        stripped = PREFIX_RE.sub("", name).strip()
        if stripped and stripped != name and len(stripped) >= 4:
            keys.append(stripped)
        for v in doc.get("variants") or []:
            vs = str(v or "").strip()
            if vs:
                keys.append(vs)

        for k in keys:
            _add_entry(buckets, k, entry)

    return len(seen_ids), buckets


def build_insurer_shards(root: pathlib.Path) -> tuple[int, dict[str, dict[str, list[dict]]]]:
    buckets = _empty_buckets()
    map_path = root / "data" / "insurer_entity_map.json"
    data = json.loads(map_path.read_text(encoding="utf-8"))
    rows = data.get("insurers") or []
    seen_ids: set[str] = set()

    for item in rows:
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        seen_ids.add(name)
        aliases = [str(a).strip() for a in (item.get("aliases") or []) if str(a).strip()]
        dart_name = str(item.get("dart_corp_name") or "").strip()
        if dart_name and dart_name != name and dart_name not in aliases:
            aliases.append(dart_name)

        entry: dict[str, object] = {
            "id": name,
            "insurer_id": item.get("insurer_id"),
            "label": name,
            "hint": item.get("sector") or "보험사",
            "aliases": aliases,
            "dart_corp_code": item.get("dart_corp_code"),
            "stock_code": item.get("stock_code"),
            "asset_symbol": item.get("asset_symbol"),
            "people_org_id": item.get("people_org_id"),
            "people_url": (
                "https://pyw31337.github.io/people/org.html?id=" + item["people_org_id"]
                if isinstance(item.get("people_org_id"), str)
                and re.fullmatch(r"org-[0-9a-f]{12}", item["people_org_id"])
                else None
            ),
        }
        if item.get("holding_company"):
            hc = item["holding_company"]
            entry["holding_company"] = {
                "name": hc.get("name"),
                "stock_code": hc.get("stock_code"),
                "asset_symbol": hc.get("asset_symbol"),
                "people_org_id": hc.get("people_org_id"),
            }

        for k in [name, *aliases]:
            _add_entry(buckets, k, entry)

    return len(seen_ids), buckets


def build_scene_shards(root: pathlib.Path) -> tuple[int, dict[str, dict[str, list[dict]]]]:
    buckets = _empty_buckets()
    matrix_path = root / "data" / "claim_examination_matrix.json"
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
    seen_ids: set[str] = set()

    for sc in matrix.get("claim_scenarios") or []:
        sid = str(sc.get("rule_id") or "").strip()
        issue = str(sc.get("issue_name") or "").strip()
        cat = str(sc.get("category") or "").strip()
        if not sid or not issue:
            continue
        seen_ids.add(sid)
        short_label, extra_aliases = SCENE_SHORT_ALIASES.get(sid, (issue, []))
        aliases = list(dict.fromkeys([issue, *extra_aliases]))
        entry: dict[str, object] = {
            "id": sid,
            "label": short_label,
            "hint": cat or "청구 시나리오",
            "aliases": aliases,
        }
        for k in [short_label, issue, sid, *extra_aliases]:
            _add_entry(buckets, k, entry)

    for g in GUIDE_SCENES:
        sid = g["id"]
        seen_ids.add(sid)
        entry = {
            "id": sid,
            "label": g["label"],
            "hint": g["hint"],
            "aliases": g["aliases"],
        }
        for k in [g["label"], sid, *g["aliases"]]:
            _add_entry(buckets, k, entry)

    return len(seen_ids), buckets


def write_shards(
    out_dir: pathlib.Path,
    buckets: dict[str, dict[str, list[dict]]],
) -> dict[str, int]:
    out_dir.mkdir(parents=True, exist_ok=True)
    non_empty = 0
    total_keys = 0
    for sh in sorted(buckets.keys()):
        table = {k: buckets[sh][k] for k in sorted(buckets[sh].keys())}
        if table:
            non_empty += 1
            total_keys += len(table)
        (out_dir / f"{sh}.json").write_text(
            json.dumps(table, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
    return {"non_empty_buckets": non_empty, "total_keys": total_keys}


def build_all(root: pathlib.Path = ROOT) -> dict:
    ledger_dir = root / "ledger"
    shards_root = ledger_dir / "name-shards"

    prod_count, prod_buckets = build_product_shards(root)
    ins_count, ins_buckets = build_insurer_shards(root)
    scene_count, scene_buckets = build_scene_shards(root)

    prod_stats = write_shards(shards_root / "product", prod_buckets)
    ins_stats = write_shards(shards_root / "insurer", ins_buckets)
    scene_stats = write_shards(shards_root / "scene", scene_buckets)

    now = datetime.datetime.now(KST).replace(microsecond=0).isoformat()
    index_obj = {
        "schema": "lets.ledger_index.v1",
        "owner": "insu",
        "updated_at": now,
        "kinds": {
            "insu_product": {
                "count": prod_count,
                "shard_template": "ledger/name-shards/product/{shard}.json",
                "buckets": BUCKETS,
            },
            "insu_insurer": {
                "count": ins_count,
                "shard_template": "ledger/name-shards/insurer/{shard}.json",
                "buckets": BUCKETS,
            },
            "insu_scene": {
                "count": scene_count,
                "shard_template": "ledger/name-shards/scene/{shard}.json",
                "buckets": BUCKETS,
            },
        },
    }
    ledger_dir.mkdir(parents=True, exist_ok=True)
    (ledger_dir / "index.json").write_text(
        json.dumps(index_obj, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "index": index_obj,
        "stats": {
            "insu_product": {"count": prod_count, **prod_stats},
            "insu_insurer": {"count": ins_count, **ins_stats},
            "insu_scene": {"count": scene_count, **scene_stats},
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 렛츠인슈 ledger/index.json and 256-bucket name shards.")
    parser.add_argument("--root", type=pathlib.Path, default=ROOT)
    args = parser.parse_args()
    res = build_all(args.root)
    print(json.dumps(res["stats"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
