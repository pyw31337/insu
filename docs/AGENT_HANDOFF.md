# Let's Insu (렛츠인슈) 에이전트 공통 인수인계 계약

> 이 문서는 Codex, Claude, Gemini 및 로컬 에이전트가 렛츠인슈 보험 약관·상담 데이터베이스를 이어서 운영하기 위한 단일 계약서입니다.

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
- **남은 확장 후보**: 현대해상·KB손해보험·메리츠화재·롯데손해보험·AIG손해보험·삼성생명·신한라이프 등
  개별 공시실은 JS 앱/XHR 구조라 어댑터를 더 붙여야 한다(현재 문서 링크가 없는 보험사: 롯데손해보험, AIG손해보험).
- **운영 규칙**: PDF 원본은 저장소에 올리지 않는다(`data/insu/raw_documents/` gitignore). 텍스트만 `insu-archive`에 둔다.
  `check_consistency.py`가 상품 카탈로그 건수와 보험사별 파일을 대조하므로, 손으로 `data/insu_products/*.json`을
  고치면 인덱스도 함께 갱신해야 한다.
