# 렛츠인슈 약관 수집 인계

## 운영 사실 (2026-12-06 KST 확인)

- 담당: iMac21,1 한 대. 이 호스트에서 `com.lets.insu.terms` LaunchAgent가 등록되어 있고 실행 경로는 `/Users/pyw31337/Developer/insu/scripts/insu/terms/daily_terms.sh`입니다.
- 일정: 매일 04:10 KST. plist 확인 당시 `runs = 0`이어서 첫 예약 실행은 아직 검증되지 않았습니다.
- 실행 흐름: 하루 한 보험사 카탈로그를 순환 수집하고, 하루 한 보험사의 약관 PDF를 정해진 할당량만큼 받습니다. 로봇 정책·요청 간격·체크포인트를 지킵니다.
- 저장: PDF, 추출 텍스트, FTS SQLite, 체크포인트는 외장하드 `LETS_DATA_VAULT/services/insu/data/terms_work/`에 둡니다. 컴팩트한 카탈로그 JSON은 볼트의 `terms_work/catalogs/`에 해시 매니페스트와 함께 먼저 미러링한 뒤 Git의 `data/terms/`에 커밋합니다.
- 외부 연동: 공식 보험사 공시실을 읽고, 로컬 Git 브랜치에 커밋합니다. `main`에서만 fast-forward가 확인된 경우 원격 GitHub에 푸시합니다. D1·R2를 큐나 원장으로 사용하지 않습니다.

## 확인과 되돌리기

- 첫 예약 뒤 `~/lets_ingest_logs/insu-terms.log`와 `.err`, `data/terms/summary.json`, 외장 볼트의 `catalogs/manifest.json`을 대조합니다.
- 날짜 미상과 종료일 오류는 가입일 조회에서 제외됩니다. 이를 임의의 판매기간으로 보정하지 않습니다.
- 중복 실행 방지는 `shlock` 파일로 처리합니다. 외장 볼트가 없거나 다른 실행이 보이면 해당 실행은 건너뜁니다.
- 예약을 중단하려면 `launchctl bootout gui/$(id -u) /Users/pyw31337/Library/LaunchAgents/com.lets.insu.terms.plist`를 사용합니다. 기존 plist, 체크포인트, 볼트 데이터는 보존합니다.

## 미확인 항목

- Mac mini에 같은 라벨이 등록되지 않았는지는 이 인계만으로 확인되지 않았습니다. 계정의 로컬 자동화 담당표에서 단일 호스트 소유를 확인하기 전에는 Mac mini에 복제하지 않습니다.
- 저장소가 `main`이 아닌 브랜치면 수집 결과는 로컬 커밋으로만 남습니다. 공개 사이트 반영은 `main` 동기화 및 배포 완료 뒤 확인합니다.
