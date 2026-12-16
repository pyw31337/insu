# 맥(한국 IP) 수집기 인계 — 집 아이맥 / 회사 맥미니

> 클라우드(피클)와 맥의 **역할 분담**, 맥에서 **한 줄로 연동**하는 방법, 초기 대량 수집과
> 이후 증분 수집의 차이를 정리한 문서입니다. (2026-12-07 신설)

## 1. 왜 맥이 필요한가

손해보험협회(`knia.or.kr`·`kpub.knia.or.kr`)와 보험다모아(`e-insmarket.or.kr`)는 **해외 IP에서
TCP 연결이 끊깁니다**(2026-12-06 실측, 우회하지 않음). 클라우드 파이프라인은 이 원천을
`data/insu_associations.json` 의 `blocked` 에 기록만 합니다. 한국 회선(집 아이맥·회사 맥미니)에서
`scripts/insu/collect_kr_local.py` 를 실행하면 같은 원천을 수집해 **정본 형식 그대로 병합**합니다.

**보험사 카탈로그 중 KB손해보험(`www.kbinsure.co.kr`)·롯데손해보험(`www.lotteins.co.kr`)도
같은 이유로 해외 IP에서 막힙니다**(2026-12-16 실측: KB는 연결 타임아웃, 롯데는 빈 응답). 2026-12-16부터
클라우드는 이 두 원천이 막히면 **그 원천만 건너뛰고**(`harvest.py` 의 `KOREAN_IP_ONLY`) 나머지 수집·색인·배포를
계속합니다. 이전에는 첫 접속 타임아웃이 예외로 올라와 수집 전체가 멈췄습니다.

## 2. 역할 분담

| 주체 | 실행 시각 | 담당 | 원천 |
|---|---|---|---|
| 클라우드(피클) | 매일 07:00 | `run_daily_pipeline.py` — 카탈로그·PDF·색인·보종 커버리지·아카이브·정합성 | 삼성화재·DB손보·AIG·생보협회 |
| 맥(아이맥/맥미니) | 매일 09:20 (기본) | `collect_kr_local.py --pipeline` | 손해보험협회·보험다모아·현대해상·메리츠화재·한화손보·MG손보·하나손보·삼성생명·한화생명·교보생명·DB생명·IBK연금보험 |
| 맥(아이맥/맥미니) | 주 1회 권장 | `harvest.py --only kbins,lotte --kr-local` | KB손해보험·롯데손해보험 카탈로그(판매기간·약관 PDF 링크) |

- 맥은 **한 대만** 등록합니다(중복 실행 방지). 두 대를 쓰면 실행 시각을 09:20 / 09:50처럼 나눠 주세요.
- 클라우드는 맥이 수집한 문서 링크를 다음 날 증분 수집에서 그대로 이어받습니다(같은 정본 파일).

## 3. 맥에서 한 줄 연동

```bash
# 1) 저장소 최신화
cd ~/Developer/insu && git pull --ff-only

# 2) LaunchAgent 등록(매일 09:20 + 의존성 점검 + 한국 IP 확인)
bash scripts/insu/install_mac_launchagent.sh

# 3) 지금 한 번 돌려 확인(선택)
launchctl kickstart -k gui/$(id -u)/com.pyw31337.letsinsu.kr-collect
tail -f ~/lets_ingest_logs/insu-kr-collect.log
```

초기 1회는 **대량 모드**로:

```bash
python3 scripts/insu/collect_kr_local.py --backfill --pipeline
```

등록 해제(데이터·로그 보존):

```bash
bash scripts/insu/install_mac_launchagent.sh --uninstall
# 또는
launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/com.pyw31337.letsinsu.kr-collect.plist
```

### 한국 IP 전용 카탈로그(KB손보·롯데손보)

```bash
cd ~/Developer/insu && git pull --ff-only
python3 scripts/insu/harvest.py --only kbins,lotte --kr-local
python3 scripts/insu/build_type_coverage.py && python3 scripts/insu/check_consistency.py
git add data && git commit -m "data(insu): KB손보·롯데손보 카탈로그 — 한국 IP 맥 수집" && git push
```

- `--kr-local` 은 산출물의 `source` 를 `KR-local: …` 로 표시합니다. 그래야 다음 날 클라우드 재수집이
  `merge_kr_local_extras()` 로 **이 결과를 지우지 않고 이어받습니다**.
- 실행 후 문서 링크는 클라우드 `fetch_docs.py` 가 다음 날 증분으로 내려받습니다(PDF는 맥에서 안 받아도 됩니다).

### 설치 스크립트 옵션

| 옵션 | 설명 |
|---|---|
| `--at 09:20` | 실행 시각 변경(24시간) |
| `--run-now` | 등록 직후 1회 실행 |
| `--backfill` | 첫 예약 실행을 초기 대량 모드로 |
| `--dry-run` | plist 내용만 출력(등록 안 함) |
| `--uninstall` | 등록 해제 |

- plist: `~/Library/LaunchAgents/com.pyw31337.letsinsu.kr-collect.plist`
- 로그: `~/lets_ingest_logs/insu-kr-collect.log`, `~/lets_ingest_logs/insu-kr-collect.err`
- 결과 요약: `data/insu/kr_local_last_run.json` (수집·병합·백업 경로)

## 4. 초기 대량 vs 이후 증분 (모든 서비스 공통 원칙)

| 구분 | 실행 | 동작 |
|---|---|---|
| 초기 1회 | `--backfill` | 종류별 할당량 4배·보험사 상한 4배, 페이지 상한 40. 미수집 문서를 최대한 수집 |
| 이후 일일 | 기본(옵션 없음) | 체크포인트(`data/insu/document_checkpoint.json`)의 URL·해시와 대조해 **이미 받은 문서는 건너뜀**. 새 상품·새 판매기간·새 문서 링크만 받는다 |

- `fetch_docs.py` 는 URL 단위 체크포인트로 멱등 실행됩니다. 같은 URL 은 다시 받지 않습니다.
- 판매기간이 새로 열리거나 개정 약관이 새 URL 로 공시되면 **신규**로 잡혀 자동 수집됩니다.
- `collect_kr_local.py` 도 기본 실행에서 기존 `data/insu_products/*.json` 의 문서 URL 과 대조해
  새 링크만 병합합니다(덮어쓰지 않음).

## 5. 안전장치

- **한국 IP 가드**: `ipinfo.io` → `ip-api.com` 으로 국가를 확인하고 KR 이 아니면 아무것도 쓰지 않고 종료.
- **병합 가드**: 쓰기 전 `data/insu/backup/<UTC>/` 에 백업, 병합 결과 문서 수가 기존보다 적으면 쓰지 않음.
- **dry-run**: 네트워크·파싱만 하고 파일을 쓰지 않음.
- **자동 파이프라인**: `--pipeline` 은 `fetch_docs.py → build_index.py → build_type_coverage.py →
  sync_archive.py → check_consistency.py` 를 순서대로 실행합니다(정합성 실패 시 종료코드 1).

## 6. 확인 체크리스트(첫 예약 뒤)

```bash
tail -50 ~/lets_ingest_logs/insu-kr-collect.log
cat data/insu/kr_local_last_run.json | head -40
python3 scripts/insu/check_consistency.py
git -C ~/Developer/insu status --short data
```

- `sources.knia.items` 가 0 이면 사이트 구조 변경 가능 → `--dry-run --only knia --force-kr` 로 원인 확인.
- `blocked` 에 여전히 `ConnectTimeout` 이면 회선(회사 VPN 등)이 해외로 나가는지 확인.

## 7. 미확인 항목

- 클라우드(해외 IP)에서는 한국 IP 차단 사이트의 실제 응답을 검증할 수 없습니다. 이번 작업은
  **문법·단위(selftest)·plist 생성·드리프트 체크**까지만 검증했고, 실제 수집은 맥에서 첫 실행으로 확인해야 합니다.
- 각 보험사 공시실 URL은 사이트 개편 시 바뀔 수 있습니다. `--url insurer-005=https://...` 로 덮어쓸 수 있습니다.
