#!/usr/bin/env python3
"""현대해상 첨부파일 경로 조회가 여러 건을 한 번에 받는지 확인(있으면 수집 시간이 1/10이 된다)."""
from __future__ import annotations

import json
import random
from pathlib import Path

import requests

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
PAGE = "https://www.hi.co.kr/serviceAction.do?menuId=100932"
IDS = ["c1b7b31f-26be-4b4e-b778-42b4423c01e0", "669f3077-eeeb-401d-957e-bdb93fb47c4d"]


def call(s, tran_id, request):
    body = {"header": {"gId": "".join(random.choice("0123456789") for _ in range(30)),
                       "tranId": tran_id, "channelId": "HI-HOME", "clientIp": "127.0.0.1",
                       "menuId": "100932", "loginId": None}, "request": request}
    r = s.post("https://www.hi.co.kr/ajax.xhi", json=body,
               headers={"Referer": PAGE, "X-Requested-With": "XMLHttpRequest"}, timeout=60)
    return r


def main():
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    out = {}
    variants = {
        "comma": {"apnflId": ",".join(IDS)},
        "list": {"apnflId": IDS},
        "list_field": {"apnflIdList": IDS},
        "arr": {"apnflId": IDS, "apnflIds": IDS},
    }
    for name, req in variants.items():
        try:
            r = call(s, "HHCA0310M26S", req)
            j = r.json()
            data = j.get("data") or {}
            out[name] = {"status": r.status_code, "keys": list(data.keys())[:8],
                         "url": (data.get("savPath"), data.get("savFileNm"))}
            print(f"  {name}: {r.status_code} {out[name]}")
        except Exception as e:  # noqa: BLE001
            out[name] = {"error": str(e)[:120]}
            print("  ", name, out[name])
    Path("data/insu/kr_raw/lab9").mkdir(parents=True, exist_ok=True)
    Path("data/insu/kr_raw/lab9/batch.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
