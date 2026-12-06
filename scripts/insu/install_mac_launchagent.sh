#!/usr/bin/env bash
# 렛츠인슈 한국 IP 수집기 — 맥(집 아이맥 / 회사 맥미니) LaunchAgent 설치 스크립트
#
# 한 줄 실행:
#   bash scripts/insu/install_mac_launchagent.sh
#
# 하는 일
#   1) 의존성 확인(python3 · requests · 선택 playwright)과 안내
#   2) 한국 IP 확인(아니면 등록 중단)
#   3) ~/Library/LaunchAgents/com.pyw31337.letsinsu.kr-collect.plist 등록 (매일 09:20)
#   4) 로그 경로·즉시 실행·해제 방법 출력
#
# 옵션
#   --at 09:20        실행 시각 지정(24시간)
#   --run-now         등록 직후 1회 실행
#   --uninstall       등록 해제(데이터·로그는 보존)
#   --dry-run         plist 내용만 출력하고 등록하지 않음
#   --backfill        첫 실행을 초기 대량 모드(--backfill --pipeline)로
set -euo pipefail

LABEL="com.pyw31337.letsinsu.kr-collect"
PLIST="$HOME/Library/LaunchAgents/${LABEL}.plist"
LOGDIR="$HOME/lets_ingest_logs"
LOG="$LOGDIR/insu-kr-collect.log"
ERR="$LOGDIR/insu-kr-collect.err"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
AT="09:20"
RUN_NOW=0
UNINSTALL=0
DRY=0
MODE=""

while [ $# -gt 0 ]; do
  case "$1" in
    --at) AT="${2:-}"; shift 2 ;;
    --run-now) RUN_NOW=1; shift ;;
    --uninstall) UNINSTALL=1; shift ;;
    --dry-run) DRY=1; shift ;;
    --backfill) MODE="--backfill"; shift ;;
    -h|--help) sed -n '2,26p' "$0"; exit 0 ;;
    *) echo "알 수 없는 옵션: $1" >&2; exit 2 ;;
  esac
done

say() { printf '%s\n' "$*"; }

if [ "$UNINSTALL" = "1" ]; then
  launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true
  rm -f "$PLIST"
  say "해제 완료: $LABEL (로그·수집 데이터는 그대로 둡니다)"
  say "  - 로그: $LOG, $ERR"
  exit 0
fi

HOUR="${AT%%:*}"
MIN="${AT##*:}"
case "$HOUR$MIN" in (*[!0-9]*|"") say "시각 형식 오류: $AT (예: 09:20)"; exit 2;; esac
HOUR=$((10#$HOUR)); MIN=$((10#$MIN))

say "── 렛츠인슈 한국 IP 수집기 설치 ──"
say "저장소: $REPO"

# 1) 의존성
if ! command -v python3 >/dev/null 2>&1; then
  say "✗ python3 가 없습니다. Xcode Command Line Tools 또는 https://www.python.org 설치 후 다시 실행하세요."
  exit 1
fi
PY="$(command -v python3)"
say "✓ python3: $($PY -V 2>&1) ($PY)"
if ! "$PY" -c 'import requests' >/dev/null 2>&1; then
  say "! requests 미설치 → $PY -m pip install --user requests"
  say "  (설치 후 이 스크립트를 다시 실행하세요)"
  exit 1
fi
say "✓ requests 확인"
if "$PY" -c 'import playwright' >/dev/null 2>&1; then
  say "✓ playwright 확인(JS 공시실 수집 가능)"
else
  say "· playwright 없음(선택): JS로만 그려지는 공시실은 건너뜁니다."
  say "  필요 시: $PY -m pip install --user playwright && $PY -m playwright install chromium"
fi

# 2) 한국 IP 확인
COUNTRY="$(curl -fsS --max-time 8 https://ipinfo.io/json 2>/dev/null | "$PY" -c 'import sys,json;print((json.load(sys.stdin) or {}).get("country",""))' 2>/dev/null || true)"
say "· 접속 국가: ${COUNTRY:-확인 불가}"
if [ "$COUNTRY" != "KR" ]; then
  if [ "$DRY" = "1" ]; then
    say "! 한국 IP가 아니지만 --dry-run 이므로 plist 생성만 확인합니다(등록하지 않음)."
  else
    say "✗ 한국 IP가 아닙니다. 집 아이맥·회사 맥미니(한국 회선)에서 실행해 주세요. 등록을 중단합니다."
    exit 1
  fi
fi

mkdir -p "$LOGDIR" "$HOME/Library/LaunchAgents"
CMD="$PY -u $REPO/scripts/insu/collect_kr_local.py --pipeline $MODE"

PLIST_BODY=$(cat <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>${LABEL}</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>-lc</string>
    <string>cd "${REPO}" &amp;&amp; ${CMD}</string>
  </array>
  <key>WorkingDirectory</key><string>${REPO}</string>
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>${HOUR}</integer><key>Minute</key><integer>${MIN}</integer></dict>
  <key>RunAtLoad</key><false/>
  <key>StandardOutPath</key><string>${LOG}</string>
  <key>StandardErrorPath</key><string>${ERR}</string>
  <key>EnvironmentVariables</key>
  <dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
        <key>LANG</key><string>ko_KR.UTF-8</string></dict>
</dict>
</plist>
PLIST
)

if [ "$DRY" = "1" ]; then
  say "── dry-run: plist 내용 ──"
  printf '%s\n' "$PLIST_BODY"
  exit 0
fi

printf '%s\n' "$PLIST_BODY" > "$PLIST"
launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
say "✓ 등록 완료: $PLIST"
say "  매일 ${AT} 실행 · 로그: $LOG / $ERR"
say "  즉시 1회 실행: launchctl kickstart -k gui/$(id -u)/${LABEL}"
say "  해제: bash scripts/insu/install_mac_launchagent.sh --uninstall"

if [ "$RUN_NOW" = "1" ]; then
  say "· 즉시 실행 중…(로그: $LOG)"
  launchctl kickstart -k "gui/$(id -u)/${LABEL}"
fi
