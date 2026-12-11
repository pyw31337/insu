#!/usr/bin/env python3
"""로컬(외장하드) 약관 PDF 를 Cloudflare R2 로 올린다 — RULE #74(SHA-256 경로)·#79(로컬 우선, 예산, 멱등).

- 대상: fetch_terms.py 가 이미 받아 둔 raw_root() 의 <sha256>.pdf (새로 내려받지 않는다 → robots.txt 정책 영향 없음).
- 키: att/v1/blobs/<sha256>.pdf (동일 파일 중복 업로드 차단). 올린 목록은 WORK_DIR/r2_uploaded.json 에 기록해 재개한다.
- 하루 예산(기본 500건, INSU_R2_DAILY_LIMIT). 오류·한도 초과는 예외로 죽지 않고 조용히 멈춘 뒤 다음 실행에서 이어간다.
- 자격증명은 환경변수만: R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET. 없으면 --dry-run 처럼 대상만 센다.
- 순서: 파일(R2) → (이후) 색인. 색인이 가리키는 파일이 외부에 없는 상태를 만들지 않는다.

사용
    python3 scripts/insu/terms/upload_vault_r2.py --dry-run
    python3 scripts/insu/terms/upload_vault_r2.py --limit 200
"""
from __future__ import annotations
import argparse, json, os, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import WORK_DIR, raw_root  # noqa: E402

STATE = WORK_DIR / "r2_uploaded.json"
SHA = re.compile(r"^[0-9a-f]{64}$")


def candidates() -> list[Path]:
    root = raw_root()
    return sorted(p for p in root.glob("*") if p.is_file() and SHA.match(p.stem)) if root.exists() else []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=int(os.environ.get("INSU_R2_DAILY_LIMIT", "500")))
    a = ap.parse_args()
    done = set(json.loads(STATE.read_text())) if STATE.exists() else set()
    todo = [p for p in candidates() if p.stem not in done]
    print(f"로컬 원본 {len(candidates())}건 · 이미 업로드 {len(done)}건 · 대기 {len(todo)}건")
    env = {k: os.environ.get(k) for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")}
    if a.dry_run or not all(env.values()):
        if not a.dry_run:
            print("R2 자격증명 환경변수가 없어 업로드하지 않았습니다(대기 목록만 계산).")
        return 0
    try:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError
    except ImportError:
        print("boto3 가 필요합니다: pip install boto3"); return 0
    s3 = boto3.client("s3", endpoint_url=f"https://{env['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                      aws_access_key_id=env["R2_ACCESS_KEY_ID"], aws_secret_access_key=env["R2_SECRET_ACCESS_KEY"], region_name="auto")
    n = 0
    for p in todo[: a.limit]:
        key = f"att/v1/blobs/{p.stem}{p.suffix or '.pdf'}"
        try:
            try:
                s3.head_object(Bucket=env["R2_BUCKET"], Key=key)  # 이미 있으면 건너뜀(멱등)
            except ClientError:
                s3.upload_file(str(p), env["R2_BUCKET"], key, ExtraArgs={"ContentType": "application/pdf"})
            done.add(p.stem); n += 1
        except (BotoCoreError, ClientError, OSError) as e:
            print(f"중단(다음 실행에서 이어감): {e.__class__.__name__}"); break
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(sorted(done)))
    print(f"이번 업로드 {n}건")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
