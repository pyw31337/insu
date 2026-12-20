# 가입 시기별 약관 수집 (상품 × 판매기간)

같은 보험사의 같은 상품이라도 **판매기간(개정)마다 약관이 다릅니다.** 그래서 약관을 "상품"이 아니라
"상품 × 판매기간 버전" 단위로 수집합니다. 사용자가 가입일을 넣으면 그날 판매되던 약관을 바로 찾을 수 있습니다.

## 수집 근거와 원칙

- 보험사는 보험업법 제124조(공시)와 보험업감독규정 제7-45조(상품공시)에 따라 판매 중인 상품과
  **판매중지 상품**의 보험약관·사업방법서·상품요약서를 홈페이지 공시실에 게시합니다. 누구나 열람할 수 있는 공개 자료입니다.
- 그래도 수집은 다음 원칙을 지킵니다(`scripts/insu/terms/common.py`).
  - robots.txt를 지킵니다. 금지된 공시실은 수집하지 않고 공식 링크로만 안내합니다.
  - 수집기임을 숨기지 않습니다. UA는 `LetsInsu-PublicDisclosureArchiver/1.0`이며, 브라우저로 위장하지 않습니다.
  - 로그인, 캡차, **요청 파라미터 암호화** 같은 접근 통제는 우회하지 않습니다.
  - 사이트마다 요청 간격을 둡니다(기본 0.6초, 메리츠화재 3초, 흥국화재 1.2초, 현대해상·KB손보·롯데손보·한화생명·교보생명 1초). 빈 응답 같은 제한 신호가 오면 그날 수집을 멈추고, 체크포인트에서 다음 날 이어갑니다.

## 보험사별 현황 (2026-12-06 실측)

| 보험사 | 방식 | 상태 |
|---|---|---|
| 삼성화재 | 공시 목록 JSON 1회(판매·판매중지 전체) | 수집 — 9,629개 버전 · 2,910종 · 1962~2026 |
| 흥국화재 | 서버 렌더링 표(판매/판매중지 × 장기·일반·자동차, 393회 요청) | 수집 — 3,863개 버전 · 2,326종 · 1990~2026 |
| 현대해상 | 공시 JSON 1회(`HHCA0310M38S` 첫 조회 = 판매·판매중지 전체). 원문은 받을 때 첨부 id로 경로 조회(`HHCA0310M26S`) 후 GET | 수집 — 6,977개 버전 · 3,359종 · 1970~2026 |
| KB손해보험 | 목록 1회(`devonRowSize`로 전체 4,092종) + 상품별 판매기간 화면(약 4,100회, 체크포인트) | 수집 — 10,605개 버전 · 4,091종 · 1994~2026(같은 날짜의 종별 행은 약관 파일명으로 구분) |
| 롯데손해보험 | 상품명 검색 결과(판매·판매중지 버전+문서 링크) + 분류 목록 38회로 누락 상품 재검색(약 100회) | 수집 — 4,457개 버전 · 1,801종 · 1963~2026 |
| 한화생명 | 공시 JSON: 구분별 상품 목록 → 상품별 판매기간(약 1,570회, 체크포인트) | 카탈로그만 수집 — 6,805개 버전 · 1,536종 · 1969~2026. 원문 PDF 서버(file.hanwhalife.com)의 robots.txt가 전체를 금지해 원문은 받지 않고 공식 공시실로 안내 |
| 교보생명 | 공시 JSON: 전체 상품 1회(1,132종) + 상품별 판매기간·문서(약 1,130회, 체크포인트) | 수집 — 8,251개 버전 · 1,130종 · 1979~2026 |
| 메리츠화재 | 공시 JSON(상품별 판매기간 조회, 약 1,300회 요청) | 수집 중 — 탐색 중 0.6초 간격 90회 뒤 빈 응답으로 제한됨(같은 날 재시도도 첫 요청부터 제한). 3초 간격·체크포인트로 매일 이어 받음 |
| DB손해보험 | — | 자동수집 불가: robots.txt가 공시실 경로를 금지 |
| 삼성생명 | — | 자동수집 불가: 목록 요청 파라미터를 브라우저에서 암호화(판매기간별 6,699건이 있음을 확인) |
| 푸본현대생명 | — | 자동수집 불가: robots.txt가 전체를 금지 |
| 한화손해보험 | — | 자동수집 불가: 공시 화면 본문을 난독화 스크립트로 내려보내 브라우저에서 복호화(접근 통제 우회 금지)하고, robots.txt가 허용 목록 밖 경로(목록 요청 포함)를 모두 금지 |
| 생명보험협회 공시실 | — | robots.txt가 일반 크롤러를 전면 금지해 사용하지 않음 |
| 라이나생명 | 공개 JSON(`api.lina.co.kr` 판매 목록 1회 + 판매중지 특약 1회 + 상품군별 판매기간 약 3,100회, 1초 간격·체크포인트). 원문은 `www.lina.co.kr/cms/upload/upload/docs/disclosure/` | 수집 — 7,965개 버전 · 3,127종 · 1988~2026 (2026-12-11, robots.txt 없음 확인) |
| AIG손해보험 | 공시 JSON(`/bomservice.do` DPWOS002, 판매·판매중지 × 대분류 8회). 서버가 옛 암호 스위트만 받아 `LEGACY_TLS_HOSTS`로 SECLEVEL=0 연결 | 수집 — 2,427개 버전 · 823종 · 2002~2026 (2026-12-20, robots.txt 없음(404), 원문 표본 5건 성공). 시작일 없는 376행은 날짜 미상 |
| MG손해보험(예별) | — | 자동수집 불가: 웹 방화벽이 수집기 UA 요청(robots.txt 포함)을 403 차단(위장하지 않음) |
| KDB생명 | — | 자동수집 불가: robots.txt 전체 금지 |
| 흥국생명 | — | 자동수집 불가: robots.txt 가 DRM 암호화 파일 |
| IBK연금보험 | — | 자동수집 불가: robots.txt 화이트리스트에 공시 경로 없음 |
| 그 밖의 14개사 | — | 어댑터 준비 중(공식 공시실 링크로 안내). 2026-12-20 robots 점검: NH손보·하나손보·미래에셋 허용, 농협생명 공시 경로 허용, DB생명·동양·처브·AIG 404(규칙 없음), 카디프 `/disclosure/` 허용, 메트라이프·하나생명 점검 화면, 신한라이프·KB라이프·iM라이프 robots.txt 무응답, ABL 은 HTML 응답 |

원문 다운로드 기록은 90개 버전이며 SHA-256 기준 고유 PDF 89개가 외장 볼트에 있습니다. 원문이 없는 한화생명 카탈로그는 robots.txt 정책에 따라 PDF를 받지 않고 공식 공시실만 안내합니다.

현황은 `data/terms/summary.json`에서 실측합니다. 현재 50,587개 버전 중 50,512개는 날짜 범위가 유효하고, 날짜 미상 7개·기간 오류 68개는 가입일 매칭에서 제외합니다. 종료일이 비어도 원천이 판매 중으로 표시한 행만 열린 판매기간으로 처리합니다. 현대해상·롯데손보·흥국화재는 원천 응답에 상품코드가 없어 상품명으로 묶습니다. 상세 카탈로그는 보험사를 선택할 때만 불러옵니다.

## 데이터

| 경로 | 커밋 | 내용 |
|---|---|---|
| `data/terms/<insurer>.json` | O | 버전 행: 상품명·코드·분류·판매 시작/종료·판매중 여부·문서 링크·분야 태그·원문 확보 상태 |
| `data/terms/summary.json` | O | 보험사별 버전 수·상품 수·기간·분야 분포·수집 상태·자동수집 불가 사유 |
| `data/terms/toc/<insurer>.json` | O | 받은 약관의 조항 목차 `[쪽, '제N조', '제목']`(SHA-256별). "직전 버전과 비교"에 사용 |
| `<보관소>/services/insu/data/terms_work/raw/<sha256>.pdf` | X | 원본 PDF(RULE #74 해시 파일명, 중복 차단) |
| `<보관소>/…/terms_work/text/<sha256>.txt` | X | 쪽 구분(`\f`) 텍스트 |
| `<보관소>/…/terms_work/terms_fts.sqlite` | X | 쪽 단위 FTS5 전문검색(버전 id·판매기간 포함) |

보관소는 `INGEST_VAULT_ROOT` → `/Volumes/LETS-Developer/LETS_DATA_VAULT` → `/Volumes/My Passport for Mac/LETS_DATA_VAULT` 순서로 연결된 곳을 씁니다.
아무 곳도 연결돼 있지 않으면 `data/insu/terms_work/`(gitignore)를 씁니다.

## 실행

```bash
python3 scripts/insu/terms/collect_catalog.py                    # 어댑터가 있는 모든 보험사 카탈로그
python3 scripts/insu/terms/collect_catalog.py insurer-005        # 메리츠화재만(체크포인트에서 이어감)
python3 scripts/insu/terms/fetch_terms.py --insurer insurer-001 --limit 60   # 원문 PDF 하루 할당
sqlite3 "$VAULT/services/insu/data/terms_work/terms_fts.sqlite" \
  "select product, sale_start, page from pages where pages match '자기부담금 AND 입원' limit 5"
```

원문 우선순위: RULE #77 핵심 분야(실손 → 암·3대진단 → 배상책임 → 자동차·운전자 → 치매·간병)를 먼저 받습니다.
같은 분야 안에서는 판매 연도를 돌아가며 받아, 가입 시기별 차이를 먼저 확보합니다.

## 자동화

- 로컬 LaunchAgent `com.lets.insu.terms`: iMac21,1에서 매일 04:10 KST 실행하도록 등록된 것을 확인했습니다. 2026-12-06 확인 시 실행 횟수는 0회여서 첫 예약 실행은 아직 검증되지 않았습니다.
- `scripts/insu/terms/daily_terms.sh`는 하루 한 보험사 카탈로그와 하루 한 보험사의 PDF를 순환 처리합니다. 카탈로그 8개 공급원을 8일 주기로 확인하고, 지원되는 PDF 공급원을 6일 주기로 최대 15개씩 받습니다. 공급원별 요청 간격과 체크포인트를 사용합니다.
- PDF·텍스트·FTS·체크포인트는 외장 볼트에 두고, 카탈로그 JSON은 SHA-256 매니페스트와 함께 외장 볼트에 미러링한 뒤 Git에 커밋합니다. 외장 볼트 미장착 또는 중복 실행이면 수집을 건너뜁니다.
- `main`에서는 원격이 fast-forward일 때만 GitHub로 게시합니다. 다른 브랜치에서는 로컬 커밋만 남겨 공개 사이트와 로컬 브랜치 상태를 혼동하지 않습니다. D1·R2에는 카탈로그 수집 큐나 원장을 두지 않습니다.
- 첫 예약 실행은 반드시 로그, summary, 볼트 매니페스트, GitHub Pages 게시를 함께 대조합니다. 단일 호스트 소유가 확인되기 전 Mac mini에는 복제하지 않습니다.

## 새 보험사 어댑터 붙이기

1. 공시실 robots.txt를 확인합니다. 금지면 `BLOCKED_SOURCES`에 사유를 적고 끝냅니다.
2. 브라우저 개발자도구에서 판매·판매중지 목록을 그리는 요청(XHR, form POST)을 찾습니다. 요청이 암호화돼 있으면 `BLOCKED_SOURCES`에 적습니다.
3. `adapters.py`에 함수를 만들어 공통 행 형식을 반환하고, `ADAPTERS`와 `BASES`에 등록합니다.
4. 요청이 많으면 메리츠화재처럼 체크포인트를 두고, `HOST_INTERVAL`에 간격을 지정합니다.
   - 공통 체크포인트는 `adapters.Checkpoint`(보관소 `terms_work/<이름>_checkpoint.json`)를 씁니다. 제한·장애(`STOP_ERRORS`)가 오면 저장 후 멈추고, 받은 만큼을 `partial`로 남깁니다.
5. 받을 때마다 보험사에 경로를 물어야 하는 문서는 docs 에 id만 두고 `adapters.resolve_doc`에서 실제 주소로 바꿉니다(현대해상 `hi_apnfl`).
6. 목록은 허용되지만 원문 서버가 robots.txt로 막힌 곳은 문서 링크 없이 카탈로그만 만들고 `common.DOCS_BLOCKED`에 사유를 적습니다(한화생명).


## 약관 사본 R2 업로드 · 에이전트 연동 (2026-12-11)

- `python3 scripts/insu/terms/upload_vault_r2.py --dry-run` — 로컬에 받아 둔 `<sha256>.pdf` 중 R2에 안 올라간 건수만 센다.
  자격증명(`R2_ACCOUNT_ID`·`R2_ACCESS_KEY_ID`·`R2_SECRET_ACCESS_KEY`·`R2_BUCKET`)이 있으면 하루 예산(`INSU_R2_DAILY_LIMIT`, 기본 500건)만큼 `att/v1/blobs/<sha256>.pdf` 로 올린다. 외부 의존 지점: R2.
- 수집 현황 공개: `python3 scripts/insu/build_coverage.py` → `data/site/coverage.json` → `coverage.html`.
  수집 못 하는 보험사(robots.txt 금지·암호화 목록 등)는 접근 통제를 우회하지 않고 공식 공시실 링크로 안내한다.
- 에이전트용 약관 번들: `python3 scripts/insu/mcp_policy_server.py`(stdio MCP). 도구 `list_insurers`·`search_products`·`get_policy_bundle(product_key, join_date)`.

### 어댑터 준비 중 보험사 점검(2026-12-11, 클라우드 환경 기준)
- 해외 IP 차단 안내가 뜨거나 연결이 끊겨 맥 수집기에서만 가능: 흥국생명·ABL생명·KDB생명·IBK연금보험·하나손보·카디프생명·메트라이프생명·미래에셋생명(일부는 접속은 되나 목록 API 미확인).
- 접속 오류(403·400·TLS·연결 초기화): MG손보·NH손보·AIG·농협생명·DB생명·동양생명·iM라이프·하나생명.
- robots.txt를 확인하지 못해 보류: 신한라이프·KB라이프생명.

### 어댑터 준비 중 보험사 재점검 (2026-12-14, 클라우드 환경)
- **해외 IP 차단 안내 화면이 뜨는 곳(접근 통제라 우회하지 않음, 맥 수집기에서만):** 흥국생명·ABL생명·메트라이프생명·처브라이프·미래에셋생명(개인정보 유출 안내 화면)·KDB생명·IBK연금보험·하나손보·카디프생명(점검 화면).
- **게이트웨이 502로 접속 불가:** KB라이프생명·DB생명·농협생명·동양생명·iM라이프생명·하나생명.
- **신한라이프(`insurer-025`)만 화면은 열린다.** 그러나 `robots.txt` 요청이 응답 없이 멈춰 허용 여부를 확인할 수 없어 여기서는 수집하지 않았다.
  맥에서 robots.txt 를 읽을 수 있을 때 붙이는 데 필요한 관찰:
  `hp/cdhi0030.do`(판매중)는 상품 목록을 JS로 그리고(분류·상품명·판매기간·요약서/방법서/약관 버튼),
  파일은 `/repo/DigitalPlattform/cdh/cdhi/gd/pr/__media|__etc/…pdf` 정적 경로이며 버튼 `data-url` 에 들어 있다.
  행의 "상세내용 보기"를 펼치면 판매기간별 이력이 나오는데 그 요청은 아직 확인하지 못했다(목록은 별도 XHR 없이 렌더링).

## 2026-12-14 PDF 텍스트 추출 주의 (한글 글꼴 미내장 문서)
삼성화재 등 일부 PDF 는 한글 글꼴을 내장하지 않아 poppler-data(한글 CMap)가 없으면 `pdftotext` 가 빈 글자를 내고,
OCR 로도 쓰레기 글자가 나온다(이미지 PDF 가 아님). 추출 환경에 `poppler-data` 를 설치한 뒤
`python3 scripts/insu/terms/reextract_pdftotext.py --insurer <id>` 로 재추출한다. 삼성화재 1,100건 중 437건이 이 방법으로 늘었다.
가입연령 표 형식은 상품마다 달라 빌더 정규식이 읽지 못하는 문서가 남아 있다(삼성화재 가입연령 미확보 409/891).

### 2026-12-14 흥국화재 상품요약서 재수집 시도 (이 클라우드 환경)
흥국화재(`www.heungkukfire.co.kr`)는 첫 화면·robots.txt·`/common/download.do` 모두 TLS 연결 단계에서 끊긴다(curl 35, 연결 재설정).
국내 IP 전용 차단으로 보이며 우회하지 않는다. 가입연령 보강(미확보 385건)은 국내 IP 맥 수집기에서
`python3 scripts/insu/terms/extract_terms_docs.py --insurer insurer-008 --kind summary --only-missing-age` 를 돌려야 하는데,
`extract_terms_docs.py` 는 POST 폼 문서(`{url, form}`)도 받도록 확장했다(색인 키는 `url?폼값`, PDF 시그니처 검사). 로컬 모의 서버로 POST 본문·헤더 전달까지만 시험했고, 흥국화재 실서버 다운로드는 맥에서 처음 확인해야 한다.

### 2026-12-14 현대해상 상품요약서 가입연령 보강 (맥에서 실행)
현대해상(`www.hi.co.kr`)도 이 클라우드 환경에서는 TLS 단계에서 끊겨 받지 못했다(curl 35). `extract_terms_docs.py` 가
현대해상 첨부 id(`hi_apnfl`)를 받기 직전에 `adapters.resolve_doc` 로 실제 경로를 물어 받도록 확장했다(색인 키 `hi_apnfl:<id>`).
이 경로의 실서버 다운로드는 맥에서 처음 확인해야 한다. 요약서가 있는 버전 6,215/6,977.

### 2026-12-15 롯데손해보험·신한라이프 어댑터 점검
- **롯데손해보험(insurer-007)**: 어댑터는 이미 있고 카탈로그(4,457버전)도 수집돼 있다. 클라우드에서는 PDF 요청이 연결 재설정되지만,
  국내 IP 기기(iMac)에서는 `robots.txt`(Disallow: /web/C/D/H/cdh_center_intro.jsp, /mobile/)와 응답이 정상(200)이다.
  요약서 보강은 `extract_terms_docs.py --insurer insurer-007 --kind summary --only-missing-age` 를 국내 IP 기기에서 돌리면 된다.
- **신한라이프**: 공시 목록 페이지(`/hp/cdhi0030.do`)는 응답할 때도 있으나, `robots.txt`·첫 화면 요청은 시간 초과가 반복된다.
  수집기 식별 UA 요청만 선택적으로 막히는지는 확인하지 못했고, 막힌 것이라면 우회(UA 위장 등)는 하지 않는다.
  robots.txt 를 확인할 수 없으므로 어댑터는 붙이지 않았다. 사이트 운영사에 수집 허용 여부를 문의하는 것이 먼저다.

### 2026-12-15 생명보험협회 공시실 수집 중단 (robots.txt 전면 금지)
- `pub.insure.or.kr`(공시실)·`consumer.insure.or.kr`(소비자포털)의 `robots.txt` 는 `User-agent:*  Disallow:/` 이다(Yeti·daumoa 만 허용).
  위 "생명보험협회 공시실 — 사용하지 않음" 방침과 달리 `harvest.py` 가 2026-12-06~07 에 이 호스트에서 생보 18개사 상품·요약서를 받아 갔음을 확인했다.
- 조치: `scripts/insu/robots_block.py` 에 금지 호스트를 두고 `harvest.py`(klia_pub·klia_standards 중단), `collect_compare_public.py`(협회 요약공시 목록 제외),
  `fetch_coverage.py`(요약서 후보 제외), `collect_associations.py`(소비자포털 분쟁사례 제외) 가 요청 전에 걸러 낸다. 더 이상 이 호스트로 요청하지 않는다.
- 이미 수집된 자료(상품 1,214개·문서 816건, 생보 21개사 중 협회 출처 100%)는 이 변경으로 지우지 않았다. 유지·삭제는 별도 결정 사항이다.

### 2026-12-15 생보사 자체 공시 사이트 robots.txt 점검 (협회 출처 대체 후보)
- 수집 허용(`Allow: /`): 삼성생명, 메트라이프생명. 해외 IP 차단 안내 응답: KDB생명·ABL생명·흥국생명·IBK연금보험(우회 금지, 한국 IP 맥에서 재확인 필요).
  접속 거부/무응답: 교보생명(403)·한화생명·농협생명·동양생명·DB생명·KB라이프·하나생명·iM라이프·푸본현대·신한라이프. 카디프생명은 `/documents/` 등 일부 경로 금지.
- **삼성생명**: 공시 화면(`/individual/products/disclosure/...`)은 Vue 앱이며 목록 API `POST /gw/api/product/disclosure/product/prdt/salesAllPrdtList` 를 쓴다.
  단순 JSON 요청은 `pageNo` 누락 오류로 거절된다. 이 사이트의 요청 인터셉터는 보안 클라이언트(ASTx)와 가상키패드 암호화 스크립트를 함께 로드하므로
  요청 가공·암호화를 재현하는 방식은 접근 통제 우회에 해당할 수 있어 **어댑터를 붙이지 않았다**. 사이트 운영사 확인 또는 공식 공시 링크 안내만 한다.
- **메트라이프생명**: 사이트맵에서 약관 공시 경로를 찾지 못했다(상품 소개·민원 공시 페이지만 확인).

### 2026-12-15 한국 IP(iMac)에서 재확인한 robots.txt (해외 IP 차단 보험사)
- KDB생명: `User-agent:* Disallow:/` (Yeti만 허용) → 수집하지 않음.
- ABL생명: `/robots.txt` 가 robots 형식이 아닌 일반 HTML 페이지로 응답 → 허용 여부를 확인할 수 없어 보류.
- 흥국생명: `/robots.txt` 가 Fasoo DRM 으로 암호화된 바이너리로 응답 → 내용을 읽을 수 없어 보류(복호화하지 않음).
- IBK연금보험: 허용 경로를 하나씩 나열하는 화이트리스트 방식(`Allow: /$`, `/index_.jsp` …). 공시 경로가 목록에 있는지 확인 전에는 수집하지 않음. (협회 출처 6개 상품뿐이라 우선순위 낮음)
