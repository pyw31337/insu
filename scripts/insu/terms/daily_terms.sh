#!/bin/bash
# 로컬 약관 카탈로그 갱신. 원문 PDF와 체크포인트는 외장하드 볼트, 웹에는 압축 가능한 색인만 게시.
set -euo pipefail
cd "$(dirname "$0")/../../.."

VAULT_ROOT="${INGEST_VAULT_ROOT:-/Volumes/LETS-Developer/LETS_DATA_VAULT}"
if [ ! -d "$VAULT_ROOT/services/insu" ]; then
  echo "[terms] Insu 외장 볼트가 연결되지 않아 수집·게시를 건너뜀"
  exit 0
fi

# 같은 iMac에서 수동 실행과 launchd가 겹쳐 체크포인트를 덮지 않게 한다.
LOCK_FILE="${TMPDIR:-/tmp}/com.lets.insu.terms.lock"
if ! /usr/bin/shlock -f "$LOCK_FILE" -p "$$"; then
  echo "[terms] 다른 약관 작업이 실행 중이라 이번 실행은 건너뜀"
  exit 0
fi
trap 'rm -f "$LOCK_FILE"' EXIT

# 수집 전에 원격 main을 따라간다(로컬이 뒤처진 경우만 fast-forward). 다른 봇이 매일 main에 커밋하므로
# 이 단계가 없으면 로컬 main이 갈라져 게시가 영구 보류된다(2026-12-08~20 사고).
if [ "$(git rev-parse --abbrev-ref HEAD)" = "main" ] && git fetch -q origin main; then
  git merge -q --ff-only origin/main 2>/dev/null || echo "[terms] 로컬 main에 게시 전 커밋이 있어 fast-forward 생략(게시 단계에서 정리)"
fi

# 긴 카탈로그는 한 번에 하나씩 순환한다. 개별 어댑터는 체크포인트와 요청 간격을 사용한다.
CATALOGS=(insurer-001 insurer-002 insurer-004 insurer-007 insurer-008 insurer-014 insurer-015 insurer-011 insurer-012 insurer-016 insurer-017 insurer-019 insurer-021 insurer-022 insurer-027 insurer-030 insurer-032 insurer-026 insurer-031 insurer-023 insurer-033)
PDF_SOURCES=(insurer-001 insurer-002 insurer-004 insurer-007 insurer-008 insurer-015 insurer-011 insurer-012 insurer-016 insurer-017 insurer-019 insurer-021 insurer-022 insurer-030 insurer-032 insurer-026 insurer-031 insurer-023 insurer-033)
DAY_OF_YEAR="$(date +%j | sed 's/^0*//')"
[ -n "$DAY_OF_YEAR" ] || DAY_OF_YEAR=0
CATALOG_INDEX=$((DAY_OF_YEAR % ${#CATALOGS[@]}))
PDF_INDEX=$((DAY_OF_YEAR % ${#PDF_SOURCES[@]}))
CATALOG_ID="${CATALOGS[$CATALOG_INDEX]}"
PDF_ID="${PDF_SOURCES[$PDF_INDEX]}"
PDF_LIMIT="${INSU_TERMS_DAILY_LIMIT:-15}"
CORE_LIMIT="${INSU_TERMS_CORE_LIMIT:-5}"   # 우선 분야 원문: 모든 원문 수집처에서 곳당 하루 N건

echo "[terms] 오늘 카탈로그: $CATALOG_ID · 원문 PDF: $PDF_ID (최대 $PDF_LIMIT건)"
python3 scripts/insu/terms/collect_catalog.py "$CATALOG_ID" || echo "[terms] 카탈로그 수집 실패; 직전 결과를 보존"
python3 -c 'from scripts.insu.terms.collect_catalog import refresh_summary; refresh_summary()'
python3 scripts/insu/terms/validate_catalog.py
python3 scripts/insu/terms/mirror_catalog_to_vault.py

python3 scripts/insu/terms/fetch_terms.py --insurer "$PDF_ID" --limit "$PDF_LIMIT" || \
  echo "[terms] 원문 일부 실패; 성공한 PDF와 체크포인트는 유지"
# 우선 분야(실손·3대진단 등)는 보험사마다 조금씩 매일 받는다 — 한 사이트에 몰리지 않게 곳당 CORE_LIMIT 건
if [ "$CORE_LIMIT" -gt 0 ]; then
  for SRC in "${PDF_SOURCES[@]}"; do
    python3 scripts/insu/terms/fetch_terms.py --insurer "$SRC" --limit "$CORE_LIMIT" --core-only || \
      echo "[terms] $SRC 우선 분야 원문 일부 실패; 다음 실행에서 다시 시도"
  done
fi
python3 -c 'from scripts.insu.terms.collect_catalog import refresh_summary; refresh_summary()'
python3 scripts/insu/terms/validate_catalog.py
python3 scripts/insu/terms/mirror_catalog_to_vault.py

# 수집 메타데이터만 커밋한다. 원문 PDF·전문·SQLite는 외장 볼트에만 둔다.
BRANCH="$(git rev-parse --abbrev-ref HEAD)"
git add data/terms
if git diff --staged --quiet -- data/terms; then
  echo "[terms] 게시할 카탈로그 변경 없음"
  exit 0
fi
git commit -m "chore(terms): daily insurer catalog refresh $(date +%F)" -- data/terms

# 원격 main이 현재 커밋의 조상일 때만 fast-forward 게시한다. 재배치·강제 푸시는 하지 않는다.
if [ "$BRANCH" = "main" ]; then
  git fetch -q origin main || { echo "[terms] 원격 확인 실패; 로컬 커밋 보존"; exit 0; }
  if ! git merge-base --is-ancestor origin/main HEAD; then
    # 갈라졌으면: 로컬 전용 커밋이 data/terms 만 건드린 경우에 한해 origin/main 위로 옮긴다(충돌 시 되돌리고 보류).
    OTHER="$(git diff --name-only origin/main...HEAD | grep -v '^data/terms/' || true)"
    if [ -z "$OTHER" ] && git rebase -q origin/main 2>/dev/null; then
      python3 -c 'from scripts.insu.terms.collect_catalog import refresh_summary; refresh_summary()'
      if ! git diff --quiet -- data/terms/summary.json; then
        git commit -qm "chore(terms): summary 재계산 $(date +%F)" -- data/terms/summary.json
      fi
    else
      git rebase --abort 2>/dev/null || true
      echo "[terms] 원격 main과 갈라져 자동 정리 불가(충돌 또는 data/terms 외 로컬 커밋) — 로컬 커밋만 보존"
      exit 0
    fi
  fi
  git push origin HEAD:main || echo "[terms] 원격 main이 앞서 있어 로컬 커밋을 보존하고 다음 실행에서 다시 확인"
else
  echo "[terms] $BRANCH 브랜치에 로컬 커밋만 보존(원격 게시 보류)"
fi
