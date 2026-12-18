# 원문 텍스트 저장소 — GitHub `insu-archive` → Cloudflare R2 이전 (2026-12-18)

## 왜 옮겼나

`insu-archive` 브랜치에 원문 텍스트를 쌓는 구조는 텍스트가 늘수록 무너진다.

- 2026-12-17 시점: 텍스트 **8,867건 · 628MB**, 브랜치 이력 포함 `.git` **483MB**.
- `git fetch --depth 1 origin +refs/heads/insu-archive:…` 조차 **HTTP 413** (`RPC failed; curl 22`).
  GitHub 이 이 크기의 pack 을 만들어 주지 않는다. `--filter=blob:none`(트리만) 이면 1초에 성공한다.
- 그래서 일일 파이프라인의 `sync_archive.py`, 아이맥 LLM 요약의 원문 읽기, 다른 에이전트의
  `pull_archive.py` 가 모두 같은 지점에서 막혔다(12-14·12-16 `non-fast-forward`, 12-18 413).

## 지금 구조

| 무엇 | 어디 |
|---|---|
| 원문 텍스트(본 저장소) | Cloudflare R2 버킷 **`letsinsu-text`**, 키 `archive/document_text/<sha256>.txt` |
| 공개 읽기 URL | `https://pub-20fe4e60828440bda576eb7483739b9a.r2.dev/archive/document_text/<sha256>.txt` |
| 쓰기 | `scripts/insu/r2_archive.py` (Cloudflare API, 토큰 `.cf_r2_token` / `CF_R2_TOKEN`) |
| 색인의 주소 필드 | `archive_raw_url` = R2 공개 URL, `text_url` = 같은 값, `archive_legacy_url` = 동결된 브랜치 주소 |
| GitHub `insu-archive` | **동결된 레거시 사본**(읽기 전용). 필요하면 `sync_archive.py --legacy-github` 로 미러 |

- 계정: `219da05ef86405073e2fa53d350a7716` · 버킷 생성 2026-12-04 (`letslaw-text` 와 같은 날, ingest-kit 용으로 만들어 둔 버킷)
- 2026-12-18 이전 업로드분: **0건** — 버킷은 비어 있었고(원문은 전부 브랜치에만 있었음), 이번에 색인 8,869건 + 브랜치에만 있던 28건 = **8,897건(635MB)** 을 올렸다.
- R2 무료 한도는 계정 전체 월 10GB 저장·Class A 100만·Class B 1,000만 — 635MB 는 여유가 크다.

## 스크립트

```bash
python3 scripts/insu/sync_archive.py                 # 새 텍스트만 R2 업로드 + 검증(색인 누락 0)
python3 scripts/insu/sync_archive.py --legacy-github  # insu-archive 브랜치에도 미러(plumbing, 체크아웃 없음)
python3 scripts/insu/r2_archive.py --verify           # 색인 ↔ R2 대조만
python3 scripts/insu/pull_archive.py                 # R2 → data/insu/document_text/ 로 내려받기
python3 scripts/insu/migrate_text_urls_to_r2.py      # 데이터 파일의 옛 URL 치환(1회, 2026-12-18 실행)
```

- `sync_archive.py` 는 Cloudflare API 레이트리밋(약 4회/초) 때문에 요청 간격을 둔다(`R2_API_MIN_INTERVAL`, 기본 0.32초).
  첫 전체 업로드는 8,897건에 약 40분 걸렸다. 이후 일일 증분(수십 건)은 몇 초.
- `--legacy-github` 미러는 `fetch --depth 1 --filter=blob:none` + `read-tree`/`hash-object`/`commit-tree` 로
  **작업트리를 꺼내지 않고** 커밋한다(체크아웃 600MB·413 회피). 2026-12-18 에 30건 미러로 실검증.

## 읽는 쪽 호환

| 읽는 곳 | 바뀐 점 |
|---|---|
| `build_index.py` | `text_url`/`archive_raw_url` 이 R2 주소. `archive` 메타에 `storage: cloudflare-r2`·`legacy_branch` |
| `build_product_summaries.py` `ensure_text()` | 로컬에 없으면 R2 → 레거시 브랜치 순 |
| `summarize_with_llm.py` `archive_text()` (아이맥) | R2 → 레거시 브랜치 순. 한 번 읽은 텍스트는 `~/.cache/insu_text` |
| `pull_archive.py` | 기본이 R2(공개 URL, 병렬 12), `--via-legacy-git` 로 옛 경로 |
| 사이트(`data/site/**`, `claim.html`) | 원문 링크가 R2 공개 URL. `insu-archive` 표기는 "Cloudflare R2" |

## 남긴 것

- `insu-archive` 브랜치는 지우지 않았다(레거시 사본·감사 추적). 이력은 그대로 두고 새 커밋만 멈춘다.
- `.github/workflows/insu-archive.yml`(주 1회 수집)은 그대로 둔다 — 그 워크플로가 만드는 텍스트는
  브랜치에만 쌓이므로, 필요하면 `sync_archive.py` 로 R2 에 다시 흘려보낸다.
- 다음에 브랜치를 정리하려면: 이력 단일 커밋 재작성(squash) 후 force-push — 지금은 하지 않는다.
