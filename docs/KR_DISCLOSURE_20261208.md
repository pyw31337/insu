# 한국 IP 전용 공시실 수집 (7개 손보사·보험다모아)

2026-12-08 실측 기준. 클라우드(해외 IP)는 이 사이트들에 접속할 수 없어 **한국 회선 맥**
(mac-worker: imac / macmini)에서 `scripts/insu/collect_kr_local.py` 로 실행한다.

## 확정된 원천과 호출 방법

| 원천 | 호출 | 결과 |
|---|---|---|
| 현대해상 `insurer-002` | `POST https://www.hi.co.kr/ajax.xhi` — JSON `{"header":{"tranId":"HHCA0310M38S","menuId":"100932","channelId":"HI-HOME",...},"request":{}}` | `data.slYProdList`(판매중) `data.slNProdList`(판매중지) — 상품×판매기간 6,981행, 첨부파일 ID 4종 |
| 현대해상 파일 | `POST /ajax.xhi` `tranId=HHCA0310M26S` `{"apnflId": "<id>"}` → `data.savPath`,`savFileNm`,`flExts` | 열람 URL `https://www.hi.co.kr/FileActionServlet/preview/0{savPath}/{savFileNm}.{ext}` (실측 `application/pdf`) |
| 흥국화재 `insurer-008` | `POST https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do` `page,mode=go|stop,type=1|2|3,searchvalue` | 서버 렌더링 표(10행/페이지), 첨부는 `fn_filedownX(path,name,save)` |
| 흥국화재 파일 | `GET /common/download.do?URL=/common/download.do&FILE_NAME={path}{save}&TYPE=filedownX&FILE_EXT_NAME={원본명}` | 실측 PDF 응답(세션 없이도 열림) |
| 보험다모아 | `GET /guaranteeIns/guaranteeInsList.knia?menuId=C00x`, `/mins/minsInsList.knia?prdtSmlClsCd=G004`, `/pensionIns/...`, `/cancerIns/...`, `/tripIns/...` | 상품·보험사·보험료 목록. **약관 PDF는 공시하지 않음**(문서 링크 0) |

## 아직 못 뚫은 원천 (사실과 증거)

- **NH손해보험 `insurer-010`** — 실제 브라우저(Chrome 채널)로도 `400 Bad Request — Request Blocked`. WAF가 자동화/비브라우저 요청을 차단.
- **하나손해보험 `insurer-012`** — 한국 IP(회사 맥미니)에서 python·curl·헤드리스 Chrome 모두 연결 타임아웃. IP/네트워크 단위 차단으로 보임.
- **메리츠화재 `insurer-005`** — 앵귤러 앱이 `POST /json.smart` 로 목록을 받고(`f.cg.he.cu.ua.o.bc.PbanBc.retrievePdList` 등 서비스 ID), 첨부는 `util.getCrytoData()` 로 **암호화한 경로**를 `/hp/fileDownload.do` 에 넘긴다. 목록은 가능하나 문서 URL은 그 JS 암호화 로직이 필요.
- **한화손해보험 `insurer-006`** — 목록 POST가 400, 응답에 상품 표가 없음(웹소스 난독화). 목록 API 미확인.
- **MG손해보험 `insurer-009`** — `POST https://www.yebyeol.co.kr/PB031210_001.ajax` (page의 comToken 필요, `searchPrdtSaleYn=1`) 로 상품 381행은 확보. 그러나 첨부 `docNAct`(`/ihp_nas/atch/upload/...`)가 `www.mggeneralins.com`·`www.yebyeol.co.kr` 모두 404 — 파일 서버 경로 미확정.

## 실행

```bash
# 한국 회선 맥에서 (insu 체크아웃 루트)
python3 scripts/insu/collect_kr_local.py --backfill --only hyundai,heungkuk,insmarket --max-resolve 2400
```

- `--max-resolve` 는 현대해상 첨부파일 경로 확인 상한이다. 확인 결과는
  `data/insu/source_cache/kr_hyundai_files.json` 에 쌓여 다음 실행에서 이어간다(멱등).
  남은 파일 경로 수는 실행 로그의 `unresolved_files` 로 확인한다.
- 요청 간격은 모듈이 0.4초로 고정한다(`REQUEST_GAP`). robots.txt 는 hi.co.kr(허용 경로만 사용),
  heungkukfire.co.kr(제한 없음) 모두 확인했다.

## 조사용 스크립트 (한국 회선에서만 동작)

`probe_disclosure.py`(화면·XHR 덤프) · `probe_endpoints.py`(엔드포인트 1차) ·
`probe_docs.py`~`probe_docs5.py`(문서 URL 추적) · `probe_hk_get.py`(흥국 GET 확인) ·
`probe_meritz.py`(메리츠 앱 번들·json.smart) · `probe_hyundai_batch.py`(일괄 조회 가능성).
덤프는 `data/insu/kr_raw/{probe,lab,lab2..lab10}` 에 남아 있다.
