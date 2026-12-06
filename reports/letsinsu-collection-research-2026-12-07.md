# 렛츠인슈 문서 수집 확대 연구 — 보험사별 경로 프로빙 결과 (2026-12-07)

작성 시각: 2026-12-07 06:45 KST · 작업 저장소: `pyw31337/insu` · 라이브: https://pyw31337.github.io/insu/

이 보고서는 (1) 보험사별 공시 원문을 **지금 이 수집 환경에서 실제로 받을 수 있는 경로**와 (2) 받을 수 없는 경로의 **정확한 실패 원인**, (3) 그 막힌 곳을 뚫는 **다음 수단**을 실행 결과와 함께 정리한다. 모든 수치는 이번에 실제로 수집·색인된 결과다(가짜 수치 없음, RULE #75).

---

## 1. 결과 요약

### 1-1. 공시 원문 색인 (전 → 후)

| 항목 | 2026-12-06 (전) | 2026-12-07 (후) | 증감 |
|---|---:|---:|---:|
| 색인 문서 수 | 644 | **867** | +223 |
| 텍스트 확보 보험사 | 30 / 32 | **32 / 32** | +2 |
| 상품 카탈로그 | 4,355 | **5,701** | +1,346 |
| 판매기간 | 13,548 | **20,788** | +7,240 |
| 원문(PDF) 링크 | 35,673 | **56,079** | +20,406 |

### 1-2. 보험사별 문서 수 (문제였던 곳 중심)

| 보험사 | 전 | 후 | 늘어난 경로 |
|---|---:|---:|---|
| **KB손해보험** | 1 | **115** | 상품목록 POST → 상품별 상세 POST(판매기간×약관·사업방법서·상품요약서) |
| **롯데손해보험** | 0 | **58** | 4단계 상품검색 POST(상품군→상품→판매기간→기초서류) |
| **AIG손해보험** | 0 | **49** | `bomservice.do` JSON API + `downLoadFiles.do`(curl 필수) |
| 삼성화재 | 53 | 53 | 기존 API 유지 |
| DB손해보험 | 74 | 74 | 기존 3단계 API 유지 |
| 삼성생명 | 22 | 22 | 생보협회 공시실 경유(기존) |
| DB생명 | 6 | 6 | 생보협회 경유(자사 사이트는 접속 불가, §3) |
| IBK연금보험 | 7 | 7 | 생보협회 경유(자사 사이트 접근 제한, §3) |
| MG손해보험 | 8 | 8 | 기존 |
| 하나손해보험 | 6 | 6 | 자사 사이트 해외 IP 차단(§3) |
| 메리츠화재 | 1 | 1 | 자사 사이트 JS 앱 미렌더(§3) |
| 한화손해보험 | 1 | 1 | 자사 사이트 403(§3) |
| 현대해상 | 14 | 14 | 자사 사이트 JS 메뉴(§3) |

> KB·롯데·AIG 3개사에서 **원문 링크 20,406건**이 새로 확보됐다. 문서 다운로드는 일일 파이프라인이 예산 안에서 계속 누적한다(이번에 223건 즉시 색인).

---

## 2. 이 환경에서 실제로 뚫린 경로 (구현 완료)

### 2-1. KB손해보험 — 상품목록 POST + 상품상세 POST

- 목록: `POST https://www.kbinsure.co.kr/CG802030001.ec`
  - 폼 필드: `devonTargetRow`(1, 11, 21 … 10건 단위 페이지), `devonOrderBy`, `gubun`, `goodsNm`, `onsaleYn`, `bojongNo`, `bojongSeq`, `search_onsale_yn`, `search_bojong_no`, `search_gubun`, `search_goods_nm`
  - 응답 HTML의 `javascript:detail('상품코드','구분','순번')` 링크에서 상품을 추출. **247개 상품**.
- 상세: `POST https://www.kbinsure.co.kr/CG802030002.ec` (`bojongNo`, `gubun`, `bojongSeq`)
  - 응답 표의 열: 판매시작일 · 판매종료일 · **보험약관(_1)** · **사업방법서(_2)** · **상품요약서(_3)** · 설명서
  - 파일: `GET https://www.kbinsure.co.kr/CG802030003.ec?fileNm=<YYYYMMDD>_<상품코드>_<n>.pdf`
  - 파일명이 `20100401_화재배상책임보험_1_보험약관.pdf`처럼 한글 상품명을 포함하는 경우가 있어 파일명 정규식을 고정하지 않았다.
- 결과: 상품 246 · 판매기간 3,767 · 원문 링크 10,429. 상세 응답은 `data/insu/source_cache/kbins_detail.json`에 캐시해 재실행 시 재사용(멱등).
- 구현: `scripts/insu/harvest.py` `harvest_kbins()`, 옵션 `--only kbins`.

### 2-2. 롯데손해보험 — 4단계 상품검색 POST

- 진입: `GET https://www.lotteins.co.kr/web/C/D/H/cdh190.jsp`
- 모든 단계 공통: `POST https://www.lotteins.co.kr/CChannelSvl`
  - `ops_tc=dfi.c.d.g.cmd.Cdg079Cmd`, `rtnUri=/web/C/D/H/cdh190_result.jsp`
  - 1→2단계: `task=gostep2issale|gostep2isnotsale`, `lcode`(01 자동차·02 일반·03 장기·04 공통), `mcode`
  - 2→3단계: `task=gostep3issale|…`, `scode`(상품코드)
  - 3→4단계: `task=gostep4issale|…`, `scode`, `startdate`(판매개시일 8자리)
- 응답은 EUC-KR이며 `parent.document…innerHTML="…"` 형태의 JS 문자열로 목록이 온다. HTML 파싱 전에 `r.encoding='euc-kr'` 필수.
- 기초서류 3종: `/upload/C/...pdf` 링크의 `title` 속성(사업방법서·상품요약서·약관)으로 종류를 판별. 파일명 접미사 `_SB`, `_YOYAK`, `_YAK`로도 교차 확인.
- 결과: 상품 432 · 판매기간 1,445 · 원문 링크 4,082. 판매중지 상품은 한 상품군에 1,082건까지 있어 **최신 40건 상한**을 두어 일일 실행 시간을 보장했다(설정 변경 가능).
- 구현: `harvest_lotte()`, 옵션 `--only lotte`.

### 2-3. AIG손해보험 — JSON API + curl 다운로드

- 목록: `POST https://www.aig.co.kr/bomservice.do`
  - 헤더 `Content-Type: application/json;charset=UTF-8`
  - 본문: `{"header":{"txCode":"DPWOS002"},"payload":{"useYn":"Y|N","pancLrgCfcd":"01","pancMdimCfcd":"","prodCd":"","pdnm":""}}`
  - 판매중(`useYn=Y`) 346행 + 판매중지(`useYn=N`) 1,683행 → 상품 코드 기준 묶어 **668개 상품 · 2,028 판매기간**.
- 원문: `GET https://www.aig.co.kr/downLoadFiles.do?fileId=<clauFileId>&fileSeq=<seq>&fileType=&fileGb=&viewType=`
  - 필드 매핑: `clauFileId/Seqn`=약관, `bzMthdFileId/Seqn`=사업방법서, `prodSmryFileId/Seqn`=상품요약서, `prodMadcFileNm/Seqn`=상품설명서.
- **주의(중요)**: `www.aig.co.kr`는 파이썬 `requests`의 TLS 핸드셰이크를 `SSLZeroReturnError`로 끊는다. `curl`은 정상 200. 그래서 AIG는 (a) 목록은 `curl` 서브프로세스, (b) PDF 다운로드는 `fetch_docs.py`의 `curl_download()` 폴백으로 받는다. 구현: `harvest_aig()`, `--only aig`.

### 2-4. 기존 경로 (유지)

| 원천 | 방식 | 수집 결과 |
|---|---|---|
| 삼성화재 `/vh/data/VH.HDIF0103.do` | POST JSON | 상품 2,910 · 판매기간 9,638 · 링크 27,491 |
| DB손해보험 `insuPcPbanFindProductStep2~4_AX.do` | 3단계 POST | 상품 226 · 판매기간 2,559 · 링크 6,831 |
| 생명보험협회 공시실 `pub.insure.or.kr` | 상품비교공시 크롤 | 생보 18개사 상품·요약서(보험사별 20~137) |
| 생보협회 소비자포털 `consumer.insure.or.kr` | 표준약관 목록 | 표준약관 PDF |

---

## 3. 이 환경에서 막힌 곳 — 정확한 증거와 우회 방법

이 절의 상태 코드·예외는 2026-12-07 05:10~06:00 KST에 같은 클라우드 출구에서 반복 측정한 값이다.

| 대상 | 증상(실측) | 해석 | 우회·다음 수단 |
|---|---|---|---|
| **손해보험협회** `www.knia.or.kr`, `kpub.knia.or.kr` | `ConnectTimeout` — 443·80 모두 TCP 연결 자체가 응답 없음(20s×2회) | 한국 ISP 대역만 허용하는 **IP 필터**로 보임(도메인·경로 문제 아님) | ① 집 아이맥(한국 주거 IP)에서 같은 요청 실행 → 상품공시·보도자료 수집기를 그대로 이관 ② 한국 리전 클라우드 러너(GitHub Actions는 미국) 대신 사내/가정망 ③ 우회 API: 각 손보사 자사 공시실(이미 KB·롯데·AIG 뚫음) |
| **보험다모아** `www.e-insmarket.or.kr` | `ConnectTimeout` | 동일 IP 필터 추정 | 손보협회와 같은 날 같은 경로로 재시도 |
| **AIG손해보험** `www.aig.co.kr` | Python `requests` → `SSLError(SSLZeroReturnError)` / `curl` → 200 | TLS 지문(JA3) 기반 차단 | **해결됨**: curl 폴백(§2-3) |
| **DB생명** `www.idblife.com` | `ConnectionError`(80·443 모두 연결 리셋) | 해외 IP 차단 또는 방화벽 | ① 집 아이맥에서 수집 ② 생보협회 공시실 경유(현재 103개 상품·6문서 확보) |
| **IBK연금보험** `www.ibki.co.kr` | HTTP 200이지만 본문이 `noindex` **“서비스 접근 제한”** 안내 페이지 | 지역/접근 제한 페이지 | 집 아이맥 또는 생보협회 경유(현재 6개 상품·7문서) |
| **하나손해보험** `www.hanainsure.co.kr` | 302 → `http://noti.hanainsu.co.kr/hanaoverseanotice.html` **“하나손해보험 해외접속 제한안내”** | 해외 IP 차단 명시 | 집 아이맥(한국 IP)에서 수집 |
| **한화손해보험** `www.hwgeneralins.com` | 페이지 200(250KB)이나 목록은 `evfw` 토큰이 붙은 JS 렌더러, `상품명`·`.pdf` 문자열 0건 | 동적 렌더 + 봇 토큰 | 브라우저 세션으로 목록 렌더 후 XHR URL 추적, 또는 집 아이맥에서 헤드리스 브라우저 수집 |
| **한화생명** `www.hanwhalife.com`, **교보생명** `www.kyobo.com` | HTTP **403** | 봇/지역 차단 | 생보협회 경유로 이미 61·28건 확보(자사 직접 수집은 보류) |
| **메리츠화재** `www.meritzfire.com` | HTML 42KB 응답, 브라우저에서 Angular 본문 미렌더(공백), XHR 0 | 에이전트 스크립트(`edgesquare_web_agent`)가 자동화 세션을 막는 것으로 보임 | 집 아이맥 일반 브라우저로 상품목록 API(`/disclosure/product-announcement/*`) 추적 |
| **현대해상** `www.hi.co.kr` | 200(997KB) 셸, 상품목록은 `menuId=100932` 내부 JS 메뉴(`bin/PA/03/HHPA03021M`), 브라우저 30s 타임아웃 | 레거시 JSP + AJAX | 브라우저로 상품공시 화면 진입 후 `serviceAction.do` 요청 파라미터 캡처 |
| **삼성생명** `www.samsunglife.com` | 3.6KB SPA 셸 | SPA API 미탐색 | 생보협회 경유 99개 상품 유지, 필요 시 브라우저 XHR 추적 |
| **MG손해보험** `www.mggeneralins.com` | 200(195KB, `yebyeol.co.kr` 프레임워크), 제품 목록 AJAX | 미역설계 | 브라우저 렌더 후 `PB031210DM.scp` AJAX 파라미터 추적 |

### 3-1. 집 아이맥(한국 주거 IP) 이관 시 바로 쓸 수 있는 것

1. `scripts/insu/collect_associations.py` — 손해보험협회 두 호스트가 열리면 `KLIA_BOARDS`와 같은 방식으로 `kpub.knia.or.kr` 게시판·공시 목록 어댑터만 추가하면 된다.
2. `scripts/insu/harvest.py --only kbins,lotte,aig` — IP 제약이 없어 그대로 동작(이미 검증).
3. 하나손보·DB생명·IBK연금은 **한국 IP에서 같은 URL을 다시 프로빙**하는 것만으로 열릴 가능성이 높다(현재 응답이 “해외 접속 제한” 계열).

---

## 4. 협회·감독당국 콘텐츠 수집 (구현 완료)

`scripts/insu/collect_associations.py` → `data/insu_associations.json` (최신순 355건, 22개 게시판 정상 응답)

| 기관 | 게시판 | 건수 |
|---|---|---:|
| 금융감독원 | 보도자료(보험 관련만 필터) · 소비자경보 · 소비자유의사항 · 분쟁조정결정례(보험 관련만) · 금융분쟁통계 · 보험상품자료 · 분쟁조정사례 · 분쟁해결기준 · 분쟁 보도자료 | 196 |
| 생명보험협회 | 공지사항 · 보도자료 · 회원사소식 · 보험사기 자료 · 자료실 | 104 |
| 생명보험협회 소비자포털 | 분쟁사례 및 판례(3페이지) | 15 |
| 보험개발원 | 보도자료 · 공지사항 · 보험뉴스 | 20 |
| 보험연구원 | 이슈보고서 · 정책·경영보고서 · 조사보고서 · CEO Report | 20 |
| **손해보험협회** | — | **0 (TCP 차단, `blocked`에 사유 기록)** |

- 필터: 금감원 보도자료·분쟁조정결정례는 제목에 보험 관련 키워드가 있는 항목만 남긴다(비보험 금융 뉴스 25건 제외). 운영 공고(입찰·용역·채용)는 제외.
- 일일 파이프라인 `scripts/insu/run_daily_pipeline.py`에 **“협회·감독당국 콘텐츠 수집”** 단계로 연결(수집 → 색인 재구축 → 정합성 검사).

---

## 5. 재현 명령

```bash
cd repos/insu
python3 scripts/insu/harvest.py --only kbins,lotte,aig      # 신규 3경로 (캐시 재사용·재개 가능)
python3 scripts/insu/harvest.py --reuse-cache               # 전체 소스 병합 → data/insu_products/*
python3 scripts/insu/fetch_docs.py --insurer insurer-004 --budget 80
python3 scripts/insu/fetch_docs.py --insurer insurer-007 --budget 70
python3 scripts/insu/fetch_docs.py --insurer insurer-011 --budget 90   # curl 폴백
python3 scripts/insu/collect_associations.py                # data/insu_associations.json
python3 scripts/insu/build_index.py                         # data/insu_document_index.json
python3 scripts/insu/build_categories.py                    # data/all_insurance_categories_db.json
python3 scripts/insu/build_type_coverage.py                 # data/insu_type_coverage.json
python3 scripts/insu/check_consistency.py                   # 배포 게이트
```

---

## 6. 남은 과제

1. **손해보험협회(knia)·보험다모아**: 집 아이맥에서 어댑터 추가(가장 큰 미확보 원천).
2. **하나손보·DB생명·IBK연금**: 한국 IP 재프로빙 후 어댑터 작성.
3. **메리츠·현대해상·삼성생명·MG손보**: 브라우저 세션 기반 XHR 파라미터 캡처 → 서버 수집기로 이관.
4. **PDF 다운로드 누적**: 원문 링크 56,079건 중 색인 862건. 일일 예산(기본 150건)으로 누적하며, KB·롯데·AIG에 상한을 높게 둔 `QUOTA_THIN`을 적용 중.
