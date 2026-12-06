# 🛡️ 렛츠인슈 (Let's Insu) — 내 보험이 이 사고를 보상할까

대한민국 32개 생·손보사 **공시 약관 원문**과 **대법원 판결·금감원 분쟁조정 안내**를 조항 단위로 연결해,
청구 전에 근거와 예상 지급액을 확인하는 보험 인텔리전스입니다.

- 라이브: https://pyw31337.github.io/insu/
- 디자인: **LDS v2** (라이트 전용, Pretendard Variable, 1px 헤어라인, 12컬럼 1200px, 좌표 계산 SVG 차트)

## 화면 구성

| 구역 | 내용 | 데이터 |
|---|---|---|
| Hero | 통합 검색(사고·보험사·문서), 실시간 판정 미리보기 | 색인 실측 건수 |
| Step 1 | 보험사 32개 로고 선택 + 실손 1~5세대 선택 | `provider_catalog.json`, `insurer_logos.json` |
| Step 2 | 청구 판정 워크벤치 — 약관 조항·면책 논리·판례·금감원·의안·필요서류·워터폴·초안 모달 | `claim_examination_matrix.json`, `insu_live_intel.json` |
| Market | 보험사별 확보 문서, 문서 종류 구성, 최근 12개월 판례·의안, 공시 커버리지 | `insu_document_index.json` |
| Timeline | 실손 1~5세대 변천(2009.09~2026.01) | 세대 표준 구조 |
| Rulings | 핵심 법리 카드(2024나44829, 2022다216688, 2023다250746, 2017다285109 등) | 법제처 확인 사건번호 |
| Archive | 공시 원문 검색(보험사·종류 필터) + 32개 공시실 딥링크 | `insu_document_index.json` |
| Calculator | 교통사고 과실비율·합의금 간이 추정 | `traffic_accident_cases_db.json` |
| FSS | 금감원 보도·분쟁 안내(중복 정리·게시일·주제 필터) | `insu_live_intel.json` |

## 정직 표기 원칙 (RULE #75)

- 화면의 문서 수·판례 수·금감원 건수는 **수집·색인된 실측값**입니다.
- 점유율·지급률·거절률처럼 **공시 원문에서 확보되지 않은 시장 통계는 표시하지 않습니다.**
- 예상 지급액·합의금은 입력값과 세대 표준 구조로 계산한 **참고값**이며, 실제 지급은 보험사 심사에 따릅니다.
- 확인되지 않은 성공률·승소율(%)은 넣지 않습니다.

## 데이터 파이프라인

```bash
python3 scripts/insu/rebuild_document_index.py --from-archive   # 공시 텍스트 → 색인(273건)
python3 scripts/insu/enrich_fss_dates.py                        # 금감원 게시일·담당부서 보강·중복 정리
python3 scripts/collect_korean_insu_live.py                     # 금감원·카탈로그·렛츠로 교차연결
python3 scripts/build_integrated_insu_analytics.py
python3 scripts/record_observability.py
python3 scripts/insu/collect_insurer_logos.py                   # 32개사 로고 수집(공식 우선)
python3 scripts/insu/check_consistency.py                       # 배포 전 정합성 게이트
```

- 공시 원문 텍스트는 `insu-archive` 브랜치 `insu/document_text/*.txt`에 있습니다(저장소 용량 때문에 API 브랜치 분리).
- `sync_provider_docs()`는 **색인을 0건으로 덮어쓰지 않습니다**(2026-12 색인 소실 사고 재발 방지).
- 로고는 공식 홈페이지(og:image·apple-touch-icon·rel=icon·페이지 내 CI) → 위키미디어/웨이백 → 모노그램 순으로 확보하며,
  파일과 출처·미확보 사유를 `data/insurer_logos.json`에 기록합니다. 핫링크는 쓰지 않습니다.

## 온톨로지 URN

- 약관 원장: `urn:insu:policy:{insurer}:{product_code}:{effective_year}`
- 분쟁조정례: `urn:insu:dispute:{fss_case_id}`
