# Let's Insu (렛츠인슈) 에이전트 공통 인수인계 계약

> 이 문서는 Codex, Claude, Gemini 및 로컬 에이전트가 렛츠인슈 보험 약관·상담 데이터베이스를 이어서 운영하기 위한 단일 계약서입니다.

## 0. 다른 에이전트를 위한 데이터 위치 안내 (2026-12-07 신설)

**"약관 원문을 못 찾겠다"의 원인**: `main` 브랜치는 `.gitignore` 로 `data/insu/document_text/` 를
제외하고 있어서, `main` 만 클론한 에이전트는 원문 `.txt` 를 볼 수 없습니다. 원문 텍스트는
**`insu-archive` 브랜치**에만 있습니다. 아래 경로로 찾으세요.

### `main` 에 있는 것(경량 색인·카탈로그 — git clone/pull 만으로 확보)

| 파일 | 내용 |
|---|---|
| `data/insu_document_index.json` | 수집 문서 전체 색인(보험사·상품·판매기간·문서종류·`text_path`·`archive_raw_url`) |
| `data/insu_products_index.json`, `data/insu_products/{insurer_id}.json` | 보험사별 상품·판매기간·약관/요약서/사업방법서 **원문 링크** |
| `data/insu_type_coverage.json` | 16개 보종별 상품·문서·보험사 실측 커버리지(사이트 탐색 화면 데이터) |
| `data/insu_associations.json` | 금감원·생보협회·손보협회·보험연구원 등 보도자료·공지·분쟁례 |
| `data/insu_collection_stats.json` | 수집 통계(보험사별·문서종류별) |
| `data/all_insurance_categories_db.json` | 보종 사전(키워드·표준 구조) |

### 원문 텍스트 위치(`insu-archive` 브랜치)

- 경로 규칙: `insu/document_text/<sha256>.txt` (branch `insu-archive`)
- 색인의 각 항목에 `text_path`(예: `insu/document_text/<sha>.txt`)와
  `archive_raw_url`(예: `https://raw.githubusercontent.com/pyw31337/insu/insu-archive/insu/document_text/<sha>.txt`)
  가 들어 있습니다. **git 없이도 raw URL 로 바로 읽을 수 있습니다.**
- 한 번에 로컬로 받기:

```bash
python3 scripts/insu/pull_archive.py            # data/insu/document_text/ 로 동기화
python3 scripts/insu/pull_archive.py --verify   # 색인 ↔ 로컬 텍스트 대조(누락 건수)
python3 scripts/insu/pull_archive.py --via-raw  # git 없이 raw URL 로 다운로드
```

### 현재 수집 현황 (2026-12-07 실측)

- 색인 문서 **1,532건**(수집 전 867건, +665) · 보험사 **32곳** · 원문 텍스트 **약 8,964만 자** · `insu-archive` 텍스트 파일 **1,539개**
- 상품 카탈로그: **5,701개 상품 · 20,788개 판매기간 · 56,079개 원문 링크**(25개사)
- 문서 종류: 약관 755 · 상품요약서 877 · 사업방법서 95 · 공시안내 247 (저가치 55건은 `low_value` 표시)
- 16보종 문서: 종신·정기 183 · 종합건강 139 · 연금·저축 102 · 암 88 · 어린이·태아 71 · 화재·재물 69 ·
  실손 57 · 치매·간병 55 · 자동차보험 54 · 여행 51 · 치아 40 · 펫 37 · 자동차·운전자 33 ·
  일배책 27 · 3대진단 25 · 뇌·심장 23
- 수집 전/후(빈약 보종): 어린이·태아 0→71 · 치아 3→40 · 펫 3→37 · 뇌·심장 2→23 · 3대진단 7→25 · 치매·간병 18→55

### 검증 기준

- `python3 scripts/insu/pull_archive.py --verify` → `missing: 0` 이면 색인 문서 전부 원문 확보.
- `python3 scripts/insu/check_consistency.py` → `errors: []` 이면 배포 가능 상태.

### 수집 정책(2026-12-07 확정)

- 초기 1회: `run_daily_pipeline.py --backfill` 로 최대한 많이 수집.
- 이후 일일: 체크포인트(`data/insu/document_checkpoint.json`)의 URL·해시와 대조해 **신규·갱신·변경분만**
  증분 수집(이미 받은 문서는 건너뜀).
- 한국 IP 전용 원천(손해보험협회·보험다모아)은 맥에서 `scripts/insu/collect_kr_local.py` 로 수집
  → [MAC_COLLECTOR_HANDOFF.md](MAC_COLLECTOR_HANDOFF.md).

## 1. 정본 및 저장소 원칙
- **정본 경로**: `/Users/pyw31337/Developer/insu`
- **단일 진실 공급원(SSOT)**: 전 보험사 시기별 약관 원문, 금감원 분쟁조정례, 소비자 부지급 방어 가이드 데이터는 오직 이 레포지토리에서만 수정·확장한다.
- **연합 소비**: 뉴스보드 등 타 서비스는 이 레포지토리의 `data/policy_terms_db.json`을 온디맨드 fetch하여 표시한다.

## 2. 데이터 스키마 및 URN 규정
- **약관 URN**: `urn:insu:policy:{insurer}:{product_code}:{generation}`
- **분쟁조정 URN**: `urn:insu:dispute:{fss_no}`
- **필수 필드**: `category`, `insurer_coverage`, `effective_period`, `key_coverage`, `insurer_defense`, `court_precedent`, `consumer_defense`.
- **소비자 상담 목표**: 가입 시기와 처한 질병 상황에 따라 보험사의 면책 논리를 방어할 수 있는 법적 근거(상법 제638조의3 설명의무, 상법 제680조 손해방지비용 등)를 필수로 매핑한다.

## 3. 2026-12-06 원본 수집 확장 인수인계

- **추가된 원천(어댑터)**: 삼성화재 상품공시 API(`VH.HDIF0103`), DB손해보험 3단계 상품검색 API,
  생명보험협회 상품비교공시·표준약관. 코드: `scripts/insu/harvest.py`.
- **산출물**: `data/insu_products_index.json`(보험사별 상품·판매기간·문서 수), `data/insu_products/{insurer_id}.json`
  (상품·판매기간·문서 원문 링크), `data/insu_document_index.json`(v3: 상품·판매기간·문서종류 메타 포함),
  `data/insu_collection_stats.json`, `data/insu_collection_runs.json`.
- **외부 의존 지점**: 삼성화재 `www.samsungfire.com`, DB손해보험 `www.idbins.com`, 생보협회 `pub.insure.or.kr`·
  `consumer.insure.or.kr`, `raw.githubusercontent.com`(insu-archive 텍스트), GitHub Pages 배포.
- **막힌 원천**: `kpub.knia.or.kr`(손해보험협회 공시실), `e-insmarket.or.kr`(보험다모아) — 해외 IP 타임아웃.
  VPN·프록시로 우회하지 않는다. 손보사는 각 사 공시실에서 수집.
- **한국 IP 수집기(2026-12-07)**: `scripts/insu/collect_kr_local.py` — 손해보험협회(`knia.or.kr`·`kpub.knia.or.kr`),
  보험다모아(`e-insmarket.or.kr`), 현대해상·메리츠화재·한화손보·MG손보·하나손보·삼성생명·한화생명·교보생명·DB생명·IBK연금보험
  공시실을 한국 IP 맥에서 수집해 `data/insu_products/*.json`·`data/insu_associations.json` 에 **병합**한다.
  맥 연동은 [MAC_COLLECTOR_HANDOFF.md](MAC_COLLECTOR_HANDOFF.md), 설치 1줄 `bash scripts/insu/install_mac_launchagent.sh`.
- **남은 확장 후보**: JS 앱/XHR 구조 공시실은 `collect_kr_local.py --playwright`(로컬 Chromium)로 확장한다.
  원천 URL이 개편되면 `--url insurer-005=https://...` 로 덮어쓴다.
- **운영 규칙**: PDF 원본은 저장소에 올리지 않는다(`data/insu/raw_documents/` gitignore). 텍스트만 `insu-archive`에 둔다.
  `check_consistency.py`가 상품 카탈로그 건수와 보험사별 파일을 대조하므로, 손으로 `data/insu_products/*.json`을
  고치면 인덱스도 함께 갱신해야 한다.
