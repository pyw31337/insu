#!/usr/bin/env python3
"""렛츠인슈 약관 번들 MCP 서버(stdio, 의존성 없음).

청구 에이전트가 (보험사, 상품, 가입일) → 그날 적용되던 약관·사업방법서·상품요약서 링크(와 색인된 원문 텍스트 주소)를
얻도록 한다. 데이터는 저장소의 data/site/* 와 data/insu_document_index.json 을 읽는 읽기 전용이다.
보험금 지급 여부를 판정하지 않는다.

사용: python3 scripts/insu/mcp_policy_server.py   (MCP 클라이언트의 stdio 서버로 등록)
"""
from __future__ import annotations
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_cache: dict = {}


def load(rel: str):
    if rel not in _cache:
        _cache[rel] = json.loads((ROOT / rel).read_text(encoding="utf-8"))
    return _cache[rel]


def text_index() -> dict:
    """원문 URL → 아카이브 텍스트 raw URL"""
    if "_txt" not in _cache:
        m = {}
        for d in load("data/insu_document_index.json")["documents"]:
            if d.get("source_url") and d.get("archive_raw_url"):
                m[d["source_url"]] = d["archive_raw_url"]
        _cache["_txt"] = m
    return _cache["_txt"]


def ok_date(s) -> bool:
    return isinstance(s, str) and len(s) == 10 and s[4] == "-" and s[7] == "-" and s.replace("-", "").isdigit()


def list_insurers(_: dict):
    return [{"id": i["id"], "name": i["name"], "products": i.get("products", 0)} for i in load("data/site/meta.json")["insurers"]]


def search_products(a: dict):
    q = (a.get("query") or "").replace(" ", "").lower()
    ins = a.get("insurer") or ""
    lim = max(1, min(int(a.get("limit") or 20), 50))
    out = []
    for p in load("data/site/list/all.json"):
        if ins and ins not in (p["i"], p["in"]):
            continue
        if q and q not in (p["n"] or "").replace(" ", "").lower():
            continue
        out.append({"product_key": p["k"], "insurer": p["in"], "name": p["n"], "status": p["st"], "versions": p["v"]})
        if len(out) >= lim:
            break
    return out


def get_policy_bundle(a: dict):
    k, d = a.get("product_key", ""), a.get("join_date", "")
    if not k.isalnum():
        raise ValueError("product_key 형식 오류")
    if not ok_date(d):
        raise ValueError("join_date 는 YYYY-MM-DD")
    path = ROOT / "data/site/product" / f"{k}.json"
    if not path.exists():
        raise ValueError("해당 product_key 없음")
    p = json.loads(path.read_text(encoding="utf-8"))
    vs = [v for v in p.get("versions", []) if ok_date(v.get("s"))]
    open_end = lambda v: not v.get("e") or v["e"].startswith("9999")
    hit = [v for v in vs if v["s"] <= d and (open_end(v) or v["e"] >= d)]
    exact = bool(hit)
    if not hit:
        before = sorted((v for v in vs if v["s"] <= d), key=lambda v: v["s"], reverse=True)
        hit = before[:1]
    tx = text_index()
    versions = []
    for v in hit:
        docs = {}
        for kind, label in (("t", "policy_terms"), ("m", "business_method"), ("s", "product_summary")):
            docs[label] = [
                {"url": u, "text_url": tx.get(u)} if isinstance(u, str)
                else {"url": u["u"], "method": "POST", "form": u["f"], "text_url": None}
                for u in (v.get("docs") or {}).get(kind, [])]
        versions.append({"sale_start": v["s"], "sale_end": None if open_end(v) else v["e"], "status": v.get("st"), "documents": docs})
    return {
        "schema": "letsinsu.policy_bundle.v1", "insurer": p["in"], "product": p["n"], "product_key": k,
        "codes": p.get("codes", []), "join_date": d, "matched_exact": exact, "versions": versions,
        "page": f"https://pyw31337.github.io/insu/product/{k}.html",
        "caveat": "공시 판매기간 기준 매칭입니다. 보험증권의 약관 버전·상품코드로 재확인해야 하며, 지급 여부를 판정하지 않습니다.",
    }


TOOLS = {
    "list_insurers": (list_insurers, "수집된 보험사 목록", {"type": "object", "properties": {}}),
    "search_products": (search_products, "보험사·상품명으로 상품 검색", {"type": "object", "properties": {
        "insurer": {"type": "string", "description": "보험사 id 또는 이름"}, "query": {"type": "string"}, "limit": {"type": "integer"}}}),
    "get_policy_bundle": (get_policy_bundle, "상품키와 가입일로 적용 약관 번들 조회", {"type": "object", "required": ["product_key", "join_date"], "properties": {
        "product_key": {"type": "string"}, "join_date": {"type": "string", "description": "YYYY-MM-DD"}}}),
}


def handle(msg: dict):
    m, i = msg.get("method"), msg.get("id")
    if m == "initialize":
        return {"protocolVersion": msg["params"].get("protocolVersion", "2024-11-05"), "capabilities": {"tools": {}},
                "serverInfo": {"name": "letsinsu-policy", "version": "1.0.0"}}
    if m == "tools/list":
        return {"tools": [{"name": n, "description": d, "inputSchema": s} for n, (_, d, s) in TOOLS.items()]}
    if m == "tools/call":
        n, a = msg["params"]["name"], msg["params"].get("arguments") or {}
        try:
            r = TOOLS[n][0](a)
            return {"content": [{"type": "text", "text": json.dumps(r, ensure_ascii=False)}]}
        except Exception as e:  # 도구 오류는 결과로 돌려준다
            return {"isError": True, "content": [{"type": "text", "text": f"오류: {e}"}]}
    if m == "ping":
        return {}
    if i is None:
        return None  # notification
    raise KeyError(m)


def main():
    for line in sys.stdin:
        if not line.strip():
            continue
        msg = json.loads(line)
        try:
            res = handle(msg)
            if msg.get("id") is not None and res is not None:
                print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": res}, ensure_ascii=False), flush=True)
        except Exception as e:
            if msg.get("id") is not None:
                print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32601, "message": str(e)}}), flush=True)


if __name__ == "__main__":
    main()
