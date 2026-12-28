# Let's Insu (렛츠인슈) 에이전트 공통 인수인계 계약

> **종류별 비교표·직접 받은 PDF (2026-12-22)**
> - `fire.html`: 원본 `data/insu/compare_tables/home_fire.json`(요약서를 읽고 옮긴 값 + 원문 문구) → `build_compare_tables.py` 가 문구를 원문과 대조해 `data/site/cmptable/` 로 낸다. 원문에 없는 문구의 칸은 비운다.
> - 자동 수집을 막는 보험사(메리츠화재)는 우회하지 않는다. 사람이 받은 PDF를 `import_manual_docs.py <파일·폴더·ZIP>` 로 넣으면 `data/insu/manual_text/` 에 텍스트가 남고 색인에 연결된다(먼저 `--dry-run`).

> 이 문서는 Codex, Claude, Gemini 및 로컬 에이전트가 렛츠인슈 보험 약관·상담 데이터베이스를 이어서 운영하기 위한 단일 계약서입니다.

## 2026-12-22 품질 개선 5종 (계산·전환 비교·정확도·원문 인용·검색 노출)

- **실손 계산** `js/silson.js` 하나로 모음(정액 공제와 자기부담률은 더하지 않고 큰 금액). 규칙을 바꾸면 `tests/test_silson.mjs` 도 고친다. 도수치료 관리급여(2026-07-01) 반영.
- **실손 전환 비교** `silson.html`. 신청 기간(2026-11-23~2027-05-22)이 끝나면 문구를 고쳐야 한다. 조건은 삼성화재·롯데손해보험 문서 기준.
- **가입연령** `scripts/insu/age_rules.py` 가 우선. 원문이 있으면 예전 방식(근처 나이 모으기)으로 채우지 않는다. 정답 표본 `data/qa/spec_gold.json`(230건), 측정 `scripts/qa/measure_accuracy.py`. 2026-12-22 실측: 기준 표본 74.6% → 전체 표본 96.1%, 규칙을 만든 뒤 처음 본 50건에서는 46건 일치. 90% 아래면 재생성 결과를 커밋하지 않는다.
- **약관 원문 인용** `scripts/insu/build_policy_clauses.py` → `data/site/policy_clauses.json`. 인용은 원문 글자 그대로여야 한다(`tests/test_age_rules.py` 의 PolicyClauses).
- **검색 노출·속도** `scripts/insu/build_publish_assets.py` 가 배포 때 `docs_light.json`·`sitemap.xml`·`robots.txt` 를 만든다(커밋 안 함). 사이트가 `/insu/` 하위라 robots.txt 는 검색엔진이 읽지 않는다. 사이트맵은 Search Console 에 직접 제출해야 한다.
- **가격 비교**: `scripts/insu/price_facts.py` 가 요약서에서 월 보험료 예시(해약환급금 표 3개월 누계÷3, 6개월·1년으로 검산)·보험가격지수(업계 평균 100)·10년 환급률을 읽는다. 협회 비교공시(`pub`)가 있으면 보험료는 그 값을 쓴다. 단위(만원·천원)와 간편/일반심사가 어긋나면 버린다. 화재보험 1년 보험료는 `product_facts.json` 에 직접 읽어 넣은 값이다.
- **상품 설명·특징·타사 비교**: `scripts/insu/build_product_compare.py` → `data/site/compare/<k>.json`(재생성 워크플로우가 만듦, PR에 넣지 않음). 상품군 설명은 `data/insu/product_guides.json`, 직접 읽은 값은 `data/insu/product_facts.json`(원문 문구가 없으면 자동으로 빠짐), 화재보험 보장 찾기는 `fire_topics.py`. 면책 조항의 낱말을 보장으로 읽지 않게 하는 테스트는 `tests/test_product_compare.py`.
- **js/css 버전(`?v=`)을 바꾸면** `product/*.html` 도 다시 만들어야 한다. `product.html` 이 바뀌면 재생성 워크플로우가 돌아 맞춘다(전에는 안 돌아 정적 상세 페이지가 옛 화면을 냈다).
- **메리츠화재 원문 버튼**: 외부 사이트에서 보낸 `POST /hp/fileDownload.do` 를 방화벽이 막는다(한국 IP에서도 확인, 요청 값은 공시실 화면과 같음). 우회하지 않고 `js/v3.js` 의 `SITE_ONLY` 로 공시실 검색 화면에 연결한다. 처브라이프·미래에셋생명·동양생명은 한국에서 열리는지 아직 확인하지 못했다.
- 외부 의존 지점: 원문 텍스트는 R2 공개 URL(읽기 전용, 재생성 워크플로우). 새 외부 쓰기는 없다.

## 2026-12-22 상품 상세 개편 (장단점·비교·계산·원문 보기)

- 장단점: `pros_cons.py`(확인된 값에서만) + `product_guides.json` 의 종류별 일반 내용. 나이별 보험료표: `price_facts.age_tables`(46개 상품).
- 손으로 옮긴 금액: `product_facts.json`, `compare_tables/*.json`. 근거 문구가 요약서나 약관(`약관:` 접두어)에 그대로 있어야 화면에 나온다(`evidence.py`).
- 계산기: `js/sim.js`. 계산식은 `tests/test_sim.mjs` 로 검사한다. 표에 없는 값은 화면에 '추정'으로 적는다.
- 직접 받은 PDF는 `data/insu/manual_pdf/<sha256>.pdf` 에 두고 사이트 안에서 연다. R2 쓰기 권한이 생기면 R2 로 옮긴다.
- 로고 병기·형광펜 규칙: `docs/LETS_DESIGN_SYSTEM_ADOPTION.md`.

## 0. 다른 에이전트를 위한 데이터 위치 안내 (2026-12-07 신설)

**"약관 원문을 못 찾겠다"의 원인**: `main` 브랜치는 `.gitignore` 로 `data/insu/document_text/` 를
제외하고 있어서, `main` 만 클론한 에이전트는 원문 `.txt` 를 볼 수 없습니다. 원문 텍스트는
**Cloudflare R2 `letsinsu-text`**(2026-12-18 이전에는 `insu-archive` 브랜치)에 있습니다. 아래 경로로 찾으세요.

### `main` 에 있는 것(경량 색인·카탈로그 — git clone/pull 만으로 확보)

| 파일 | 내용 |
|---|---|
| `data/insu_document_index.json` | 수집 문서 전체 색인(보험사·상품·판매기간·문서종류·`text_path`·`archive_raw_url`) |
| `data/insu_products_index.json`, `data/insu_products/{insurer_id}.json` | 보험사별 상품·판매기간·약관/요약서/사업방법서 **원문 링크** |
| `data/insu_type_coverage.json` | 16개 보종별 상품·문서·보험사 실측 커버리지(사이트 탐색 화면 데이터) |
| `data/insu_associations.json` | 금감원·생보협회·손보협회·보험연구원 등 보도자료·공지·분쟁례 |
| `data/insu_collection_stats.json` | 수집 통계(보험사별·문서종류별) |
| `data/all_insurance_categories_db.json` | 보종 사전(키워드·표준 구조) |

### 원문 텍스트 위치(Cloudflare R2 `letsinsu-text`)

- 경로 규칙: `archive/document_text/<sha256>.txt` (버킷 `letsinsu-text`)
- 색인의 각 항목에 `text_path`(예: `insu/document_text/<sha>.txt`)와
  `archive_raw_url`(예: `https://pub-20fe4e60828440bda576eb7483739b9a.r2.dev/archive/document_text/<sha>.txt`),
  `archive_legacy_url`(동결된 `insu-archive` 브랜치 주소)이 들어 있습니다. **git 없이도 URL 로 바로 읽을 수 있습니다.**
- 한 번에 로컬로 받기:

```bash
python3 scripts/insu/pull_archive.py            # data/insu/document_text/ 로 동기화(R2)
python3 scripts/insu/pull_archive.py --verify   # 색인 ↔ 로컬 텍스트 대조(누락 건수)
python3 scripts/insu/pull_archive.py --via-legacy-git  # (레거시) insu-archive 브랜치에서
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
  `consumer.insure.or.kr`, R2 `pub-20fe4e60828440bda576eb7483739b9a.r2.dev`(원문 텍스트, 예전 `raw.githubusercontent.com`), GitHub Pages 배포.
- **막힌 원천**: `kpub.knia.or.kr`(손해보험협회 공시실), `e-insmarket.or.kr`(보험다모아) — 해외 IP 타임아웃.
  VPN·프록시로 우회하지 않는다. 손보사는 각 사 공시실에서 수집.
- **한국 IP 수집기(2026-12-07)**: `scripts/insu/collect_kr_local.py` — 손해보험협회(`knia.or.kr`·`kpub.knia.or.kr`),
  보험다모아(`e-insmarket.or.kr`), 현대해상·메리츠화재·한화손보·MG손보·하나손보·삼성생명·한화생명·교보생명·DB생명·IBK연금보험
  공시실을 한국 IP 맥에서 수집해 `data/insu_products/*.json`·`data/insu_associations.json` 에 **병합**한다.
  맥 연동은 [MAC_COLLECTOR_HANDOFF.md](MAC_COLLECTOR_HANDOFF.md), 설치 1줄 `bash scripts/insu/install_mac_launchagent.sh`.
- **남은 확장 후보**: JS 앱/XHR 구조 공시실은 `collect_kr_local.py --playwright`(로컬 Chromium)로 확장한다.
  원천 URL이 개편되면 `--url insurer-005=https://...` 로 덮어쓴다.
- **운영 규칙**: PDF 원본은 저장소에 올리지 않는다(`data/insu/raw_documents/` gitignore). 텍스트는 R2 `letsinsu-text` 에 둔다(`sync_archive.py`).
  `check_consistency.py`가 상품 카탈로그 건수와 보험사별 파일을 대조하므로, 손으로 `data/insu_products/*.json`을
  고치면 인덱스도 함께 갱신해야 한다.

## 4. 상품 상세 담보 보장표 (2026-12-12 신설)

- **무엇**: 상품 상세(`product/*.html`)에 요약서 담보 표(담보명·지급사유·지급금액)를 보여 주는
  "담보 보장표" 구획이 생겼다. 요약서 표는 상품마다 수십~수백 행이라 `data/site/product/<k>.json`
  에는 담기지 않는다(`cov` 는 표준 축 24~36개로 접은 비교용 값).
- **산출물**: `data/site/covdetail/<k>.json` — 상품마다 **최신 요약서 한 문서**의 표를 계열 9개
  (암·뇌심장·수술·입원통원·장해사망·생활배상·치아·간병치매·실손·기타)로 묶은 목록.
  `{k, n(담보 수), a(금액 기재 행 수), u(요약서 URL), s(판매개시), g[{h:계열, rows:[[담보명, 지급사유, 지급금액, 페이지, 금액여부]]}]}`
- **생성기**: `python3 scripts/insu/build_coverage_tables.py` — `data/insu/document_coverages.json`
  → `data/site/covdetail/`. 표가 없는 상품은 파일을 만들지 않는다(화면도 구획을 그리지 않음).
  `--check` 로 현재 파일이 원본과 같은지 볼 수 있고, `--only <k>` 로 한 상품만 만든다.
- **빌드 순서**: `build_site_v3.py` → `build_coverage_tables.py` → `build_product_pages.py`.
  마지막 단계는 `product.html` 원본을 복제해 상품별 title·description·OG·`window.INSU_PRODUCT_KEY` 만 바꿔
  `product/<k>.html` 셸을 만든다(`<base href="../">`, `js/product.js?v=` 태그는 `product.html` 그대로).
  상품 상세 스크립트는 `js/product.js`(product.html 이 `<script src="js/product.js?v=...">` 로 불러온다)이므로
  고치면 `product.html` 의 버전 문자열을 올린 뒤 `build_product_pages.py` 로 셸을 다시 만든다(`--check` 로 확인).
- **화면 규칙**: 구획은 첫 계열만 펼치고 나머지는 접는다(계열당 12행까지, "N개 모두 보기").
  검색(담보명·지급사유)과 "금액 기재만" 필터는 DOM을 다시 그리지 않고 행만 숨긴다.
  행 끝 `p.N` 은 `cov_doc#page=N` 으로 요약서 원문 페이지를 연다.
- **주의**: `data/insu/document_coverages.json` 의 표 추출은 PDF 열 밀림이 있어 담보명에 자간
  잔재(`갱 신형`, `제 외` 일부)가 남는다. 생성기가 괄호·자리표시자·낱글자 토큰만 정리한다.

## 2026-12-22 원문 수집·분석·활용 5가지 수정

1. **robots.txt**: `robots_block.py` 에 `www.idbins.com`(DB손보)·`file.hanwhalife.com` 추가. `harvest.py`·`fetch_docs.py`·`fetch_coverage.py` 는
   수집기 이름을 밝힌 UA 를 쓰고, `fetch_docs.py` 는 받기 직전에 robots.txt 를 확인한다. DB손보 카탈로그·문서는 지우지 않고 마지막 상태로 둔다.
   맥 전용 수집기(`collect_kr_local.py`)와 협회·통계 수집기 일부는 아직 브라우저 UA 다(이번 범위 밖).
2. **약관 잘림**: 15만 자 상한을 500만 자로 올리고 `truncated` 를 저장한다. 잘린·깨진 원문은 일일 파이프라인의
   `reextract_truncated.py` 가 하루 60건(`INSU_REEXTRACT_BUDGET`)씩 고친다. R2 쓰기 자격 증명과 각 공시실 접속이 필요해 맥에서만 완전히 돈다.
   DB손보의 잘린 문서는 로컬 원본(`raw_documents/<sha>.bin`)이 있을 때만 고칠 수 있다.
3. **약관 카탈로그 → 상품 화면**: `build_site_v3.py` 의 `LINK_FROM_TERMS`(생보, 기존 상품에 약관 연결)·`ADD_FROM_TERMS`(판매중 주계약 추가).
   이름이 비슷하다는 이유로 붙이지 않는다 — `edition()`(26.09·[2409]·[D]), 로마숫자, `compatible()`(갱신·심사·환급금 유형)이 모두 맞고 후보가 하나일 때만.
   POST 로만 열리는 문서는 `versions[].docs` 에 문자열 대신 `{u, f}` 로 들어가며 화면은 `LI.docLink()` 로 그린다.
4. **색인 점검**: `index_repair.py`(회사명 오귀속·잘림·깨짐)를 `build_index.py` 와 상품 재생성 워크플로가 부른다. 기준은 `text_quality.py`.
5. **정리형 분쟁 사례**: `daily_policy_collector.py` 는 수집기가 아니다. 내용이 바뀔 때만 쓰고 `status: CURATED`·`reviewed_at` 을 싣는다.
   4세대 실손은 2026-05-05 까지, 5세대는 2026-05-06 부터다(보험사 공시 판매기간 기준).

- **외부 의존 지점**: 위 재추출은 각 보험사 공시실(읽기, 호스트별 간격)과 R2 `letsinsu-text`(쓰기). R2 업로드가 실패하면 색인을 바꾸지 않고 다음 날 다시 한다.
