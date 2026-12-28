# 🛡️ 렛츠인슈 (Let's Insu) — 내 보험이 이 사고를 보상할까

대한민국 생·손보사 **공시 약관 원문**과 **대법원 판결·금감원 분쟁조정 안내**를 조항 단위로 연결해,
청구 전에 근거와 예상 지급액을 확인하는 보험 인텔리전스입니다.
공시 수집 대상은 32곳, 그중 상품을 확보한 보험사는 29곳입니다(2026-12-22 `data/site/meta.json` 기준 · 가입일별 약관 카탈로그 21곳 수집).

- 라이브: https://pyw31337.github.io/insu/
- 디자인: **LDS v2** (라이트 전용, Pretendard Variable, 1px 헤어라인, 12컬럼 1200px, 좌표 계산 SVG 차트)

## 📍 다른 에이전트를 위한 데이터 위치 (먼저 읽기)

`main` 에는 **경량 색인·카탈로그**만 있고, **약관 원문 텍스트는 Cloudflare R2(`letsinsu-text`)** 에 있습니다
(`.gitignore` 가 `data/insu/document_text/` 를 제외). 2026-12-18 이전에는 `insu-archive` 브랜치에 있었지만
텍스트가 628MB/8,867건으로 커지며 `git fetch --depth 1` 조차 HTTP 413 이 나 R2 로 옮겼습니다(브랜치는 동결).

| 무엇 | 어디 |
|---|---|
| 문서 색인(보험사·상품·판매기간·종류·`text_path`·`archive_raw_url`) | `data/insu_document_index.json` |
| 보험사별 상품·판매기간·약관/요약서/사업방법서 **원문 링크** | `data/insu_products_index.json`, `data/insu_products/{insurer_id}.json` |
| 16보종 커버리지 (화면 상품 모집단) | `data/insu_type_coverage.json` |
| v3 화면용 보종 카드(14장)·상품 목록·상품 상세 | `data/site/` (`build_site_v3.py` 로 재생성) |
| 협회·감독당국 보도·공지·분쟁례 | `data/insu_associations.json` |
| 원문 텍스트 | R2 `letsinsu-text` → `archive/document_text/<sha256>.txt` (색인의 `archive_raw_url` = `https://pub-20fe4e60828440bda576eb7483739b9a.r2.dev/archive/document_text/<sha>.txt`) |

```bash
python3 scripts/insu/pull_archive.py            # 원문 텍스트를 R2 에서 로컬로 동기화
python3 scripts/insu/pull_archive.py --verify   # 색인 ↔ 로컬 대조(missing: 0 확인)
python3 scripts/insu/pull_archive.py --via-legacy-git  # (레거시) insu-archive 브랜치에서
```

- 수집 정책: 초기 1회 `--backfill` 대량, 이후 일일은 **신규·갱신·변경분만 증분**.
- 현재(2026-12-22 `data/site/meta.json` · 2026-12-23 `data/terms/summary.json` 기준): 상품 5,734 · 판매기간 37,344 · 문서 8,962(색인된 문서 9,041) · 공시 수집 대상 32곳 중 상품 확보 29곳 · 가입일별 약관 카탈로그 21곳 수집(판매기간 91,687개, 11곳 자동 수집 불가).
- 한국 IP 전용 원천(손해보험협회·보험다모아)은 맥에서 `scripts/insu/collect_kr_local.py` — [docs/MAC_COLLECTOR_HANDOFF.md](docs/MAC_COLLECTOR_HANDOFF.md).


## 화면 구성 (v3, 2026-12)

메인 한 페이지에 몰려 있던 탐색·판정·원문·협회 소식을 페이지와 메뉴로 분리했습니다.
`data/site/` 는 `scripts/insu/build_site_v3.py` 가 공시 카탈로그에서 매번 다시 만듭니다.

| 메뉴 | 경로 | 내용 | 데이터 |
|---|---|---|---|
| 내 보험 약관 | `mypolicy.html` | 보험사 → 상품 → 가입일로 그날 적용 약관·사업방법서·상품요약서 찾기, 청구 판단 연결, 약관 번들(JSON) 복사 | `data/site/list/all.json`, `data/site/product/<key>.json` |
| 수집 현황 | `coverage.html` | 32개 보험사별 상품·원문 확보 현황, 수집 불가 사유, 공식 공시실 링크 | `data/site/coverage.json` ← `scripts/insu/build_coverage.py` |
| 청구 절차 | `guide.html` | 청구 순서·서류·시효·거절 시 이의제기 일반 안내 | — |
| 홈 | `index.html` | 핵심 검색, 보종 타일 14장, 최근 공시 상품, 협회·감독당국 최신 소식 | `data/site/meta.json`, `data/site/cats.json` |
| 상품 탐색 | `products.html` | 보종 목록 14장 → 보종별 상품 리스트(3대 진단비는 암·뇌·심장 구획 필터, 보험사·판매상태·검색·정렬, 비교 담기) | `data/site/list/<category>.json` |
| 상품 상세 | `product.html?k=` | 상품 요약·**담보 보장표(요약서 표)**, 공시 스펙, **가입시기(판매기간)별 약관·사업방법서·상품요약서 원문**, 유사 상품 | `data/site/product/<key>.json`, `data/site/covdetail/<key>.json` |
| 스펙 비교 | `compare.html?c=&ids=` | 같은 보종 2~4개 상품을 판매상태·가입연령·판매기간·문서·감액/면책으로 나란히 비교(미확보 표시) | 위 두 파일 |
| 지급분쟁 사례 | `cases.html` | 금감원 조정결정례·분쟁조정사례·법원 판결에서 뽑은 지급 거절/인정 지점(원문 발췌), 유형·출처 필터 | `data/vendor/insurance_disputes_db.json` ← 렛츠로(`pyw31337/law`) |
| 순위·통계 | `rankings.html` | 생명보험협회 보험금 지급공시(부지급률·청구이후 해지율·지급기간), **판매실적 순위**(생보 신계약 건수·초회보험료·보험종류 / 손보 종목별 보험료), 공시 카탈로그 기준 보험사·보종 순위 | `data/vendor/klia_payout_disclosure.json`, `data/site/rankings_products.json`, `data/site/list/all.json` |
| 협회·소식 | `news.html` | 금감원·생명보험협회·보험연구원·보험개발원 보도·공지·분쟁 안내 | `data/insu_associations.json` |
| 가입일별 약관 | `terms.html` | 보험사별 판매기간 카탈로그에서 가입일에 적용되던 약관 찾기 | `data/terms/` |
| 청구 판정 | `claim.html` | 기존 청구 판정 워크벤치·판례·과실 계산기·공시 원문 검색 | 기존 색인·판정 데이터 |

- 보종 분류는 상품명 키워드 기반입니다. **암·뇌심장 보종은 3대 진단비 안으로 접혀 있습니다(2026-12-08 결정)** — 카드는 14장이고,
  `data/site/list/critical_illness.json` 한 목록에 `sec`(`cancer`·`brain_heart`·`critical_illness`)으로 구획이 남습니다.
  접기 전 링크(`products.html?c=cancer`, `?c=brain_heart`, `?c=암`)는 3대 진단비의 해당 구획으로 열립니다.
- 보종에 묶이지 않는 상해·단체·특약 상품은 `products.html?c=all` 에서 검색합니다.
- 상품 상세의 가입연령은 **상품요약서에 적힌 가입나이 표에서 확인된 범위만** 표시하고, 없으면 `미확보`로 둡니다(추정하지 않음).
- 같은 이름의 판매기간·상품코드 변형은 한 상품으로 묶고, 상세에서 판매기간별 문서와 동일 상품 유형을 함께 보여줍니다.

```bash
python3 scripts/insu/build_site_v3.py          # data/site/ 재생성 (공시 카탈로그·요약서 표 변경 후)
python3 scripts/insu/build_coverage_tables.py  # data/site/covdetail/ — 상품 상세 담보 보장표(요약서 표)
python3 scripts/insu/build_product_pages.py    # product/*.html 정적 셸 — product.html 원본에서 상품별 메타·키만 바꿔 생성 (--check 로 정합성 확인)
```

- `data/site/covdetail/<k>.json` 은 상품 상세의 **담보 보장표**다. `data/insu/document_coverages.json`
  (수십 MB)에서 상품마다 최신 요약서 **한 문서**의 표만 뽑아 담보명·지급사유·지급금액·페이지를
  계열 9개로 묶는다. 요약서 표가 없는 상품은 파일이 없고, 화면도 그 구획을 그리지 않는다.

## 정직 표기 원칙 (RULE #75)

- 화면의 문서 수·판례 수·금감원 건수는 **수집·색인된 실측값**입니다.
- 점유율·지급률·거절률처럼 **공시 원문에서 확보되지 않은 시장 통계는 표시하지 않습니다.**
- 예상 지급액·합의금은 입력값과 세대 표준 구조로 계산한 **참고값**이며, 실제 지급은 보험사 심사에 따릅니다.
- 확인되지 않은 성공률·승소율(%)은 넣지 않습니다.

## 데이터 파이프라인

### 일일 원본 수집 (2026-12 신설)

```bash
python3 scripts/insu/run_daily_pipeline.py --budget 150 --publish   # 일일 증분
python3 scripts/insu/run_daily_pipeline.py --backfill --budget 1200  # 초기 1회 대량
```

| 단계 | 스크립트 | 하는 일 |
|---|---|---|
| 1 | `scripts/insu/harvest.py` | 상품·판매기간·문서 링크 카탈로그 수집 → `data/insu_products_index.json`, `data/insu_products/{insurer_id}.json` |
| 2 | `scripts/insu/fetch_docs.py` | 미수집 PDF 내려받기(체크포인트·예산) → `data/insu/document_text/<sha>.txt` · `--backfill` 은 할당량 4배. 빈약 보종(어린이·뇌심장·치아·펫) 우선 점수 |
| 3 | `scripts/insu/build_index.py` | 기존 색인 + 새 문서 병합 → `data/insu_document_index.json`(`text_path`·`archive_raw_url` 포함), `data/insu_collection_stats.json` |
| 4 | `scripts/insu/build_type_coverage.py` | 화면 상품(data/site/list/all.json) 모집단으로 16보종 커버리지 재집계 → `data/insu_type_coverage.json` (build_site_v3 뒤 실행, 홈 타일 원천 cats.json과 대조) |
| 5 | `scripts/insu/sync_archive.py` | 새 텍스트를 R2 `letsinsu-text` 로 올린 뒤 재검증(색인 누락 0). `--legacy-github` 면 `insu-archive` 브랜치에도 미러 |
| 6 | `scripts/insu/check_consistency.py` | 배포 전 정합성 게이트(Pages 배포 실패 방지) |

- 이후 일일 실행은 **증분**: `document_checkpoint.json` 의 URL·해시와 대조해 이미 받은 문서는 건너뛰고 신규·갱신분만 수집한다.
- 다른 에이전트가 원문을 받을 때: `python3 scripts/insu/pull_archive.py` (`--verify`). 원문 텍스트 저장소는 R2 다 — `docs/ARCHIVE_R2.md`.

수집 원천(공개, 로그인·캡차 없음)

- **삼성화재 상품공시실** `POST /vh/data/VH.HDIF0103.do` — 판매중+판매중지 전 상품 2,910개·판매기간 9,638건,
  판매기간별 보험약관(file1)·사업방법서(file2)·상품요약서(file3).
- **DB손해보험 상품목록 및 기초서류** (2026-12-22 수집 중단: robots.txt 가 공시실 경로를 금지. 직전 카탈로그만 유지) `/insuPcPbanFindProductStep2~4_AX.do` — 상품 226개·판매기간 2,559건·기초서류 3종.
- **생명보험협회 공시실 상품비교공시** `pub.insure.or.kr` — 생보 18개사 상품 1,181개, 판매일자별 상품요약서(`FileDown.do`).
- **생명보험협회 소비자포털 표준약관** `consumer.insure.or.kr/info/standardTerms/list.do` — 개정일별 표준약관 PDF.
- **막힌 원천(기록)**: 손해보험협회 공시실 `kpub.knia.or.kr`, 보험다모아 `e-insmarket.or.kr`은 해외 IP에서 접속이
  타임아웃된다(2026-12-06 실측). 우회하지 않고, **한국 IP 맥에서** `scripts/insu/collect_kr_local.py` 로 수집한다
  ([docs/MAC_COLLECTOR_HANDOFF.md](docs/MAC_COLLECTOR_HANDOFF.md), 설치 `bash scripts/insu/install_mac_launchagent.sh`).

### 기존 파이프라인

```bash
python3 scripts/insu/rebuild_document_index.py --from-archive   # 공시 텍스트 → 색인
python3 scripts/insu/enrich_fss_dates.py                        # 금감원 게시일·담당부서 보강·중복 정리
python3 scripts/collect_korean_insu_live.py                     # 금감원·카탈로그·렛츠로 교차연결
python3 scripts/build_integrated_insu_analytics.py
python3 scripts/record_observability.py
python3 scripts/insu/collect_insurer_logos.py                   # 32개사 로고 수집(공식 우선)
python3 scripts/insu/check_consistency.py                       # 배포 전 정합성 게이트
```

- 공시 원문 텍스트는 R2 `letsinsu-text` 의 `archive/document_text/*.txt` 에 있습니다(2026-12-18 이전에는 `insu-archive` 브랜치).
- `sync_provider_docs()`는 **색인을 0건으로 덮어쓰지 않습니다**(2026-12 색인 소실 사고 재발 방지).
- 지급분쟁 데이터는 렛츠로 저장소의 `scripts/insurance/collect_insurance_disputes.py` 가 금감원 목록·HWP 결정문·법원 판례 아카이브에서 증분 수집해 `data/insurance_disputes_db.json` 으로 게시하고, 렛츠인슈가 미러로 받아 씁니다. 조정결정서의 보험사명은 원문이 ●●·◎◎로 비공개라 보험사별로 나누지 않습니다.
- 로고는 공식 홈페이지(og:image·apple-touch-icon·rel=icon·페이지 내 CI) → 위키미디어/웨이백 → 모노그램 순으로 확보하며,
  파일과 출처·미확보 사유를 `data/insurer_logos.json`에 기록합니다. 핫링크는 쓰지 않습니다.

## 온톨로지 URN

- 약관 원장: `urn:insu:policy:{insurer}:{product_code}:{effective_year}`
- 분쟁조정례: `urn:insu:dispute:{fss_case_id}`


## 에이전트 연동

`python3 scripts/insu/mcp_policy_server.py` — stdio MCP 서버. `get_policy_bundle(product_key, join_date)` 로 가입일에 적용되던 약관·사업방법서·상품요약서 링크(색인된 원문 텍스트 주소 포함)를 반환합니다. 지급 여부는 판정하지 않습니다. 자세한 내용은 `docs/terms-collection.md`.
