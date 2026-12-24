"""대량 수집 결과 반영: 요약서가 없는 판매 중 상품만, 최신 1건, 묶음은 그대로 풀린다."""
import hashlib, importlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts/insu/terms"), str(ROOT / "scripts/insu")]

BODY = "상품요약서 가입 전에 확인하세요. " * 20


def setup(tmp_path, monkeypatch):
    m = importlib.import_module("import_bulk")
    import extract_terms_docs as e
    store, cats = tmp_path / "store", tmp_path / "cats"
    for d in (store / "state", store / "text", store / "raw", cats):
        d.mkdir(parents=True)
    V, S = [], []
    for name, date, sale in [("가 보험", "2025-01-01", True), ("가 보험", "2026-01-01", True), ("나 보험", "2026-01-01", True), ("다 보험", "2020-01-01", False)]:
        vid = f"{name}:{date}"
        V.append({"id": vid, "product_name": name, "sale_start": date, "on_sale": sale, "docs": {"summary": f"/{len(V)}.pdf"}})
        blob = vid.encode()
        sha = hashlib.sha256(blob).hexdigest()
        (store / "raw" / f"{sha}.pdf").write_bytes(blob)
        (store / "text" / f"{sha}.txt").write_text(BODY + vid)
        S.append({"id": vid, "kind": "summary", "stage": 1, "doc": vid, "at": "t", "sha256": sha, "bytes": len(blob)})
    (cats / "insurer-001.json").write_text(json.dumps({"insurer_id": "insurer-001", "insurer": "시험", "base": "https://e.kr", "versions": V}))
    (store / "state/insurer-001.jsonl").write_text("\n".join(map(json.dumps, S)) + '\n{"id": "잘')
    index = tmp_path / "index.json"
    index.write_text(json.dumps({"documents": [{"sha256": "x", "insurer_id": "insurer-001", "insurer": "시험", "product_name": "나보험", "doc_kind": "product_summary"}]}))
    monkeypatch.setattr(m, "INDEX", index)
    monkeypatch.setattr(e, "INDEX", index)
    monkeypatch.setattr(m, "PACKS", tmp_path / "packs")
    return m, store, cats, index


def run(m, monkeypatch, store, cats, name):
    monkeypatch.setattr(sys, "argv", ["x", "--store", str(store), "--catalogs", str(cats), "--name", name])
    return m.main()


def test_import_unpack_and_repeat(tmp_path, monkeypatch):
    m, store, cats, index = setup(tmp_path, monkeypatch)
    assert run(m, monkeypatch, store, cats, "a") == 0
    docs = json.loads(index.read_text())["documents"]
    assert [d["title"] for d in docs[1:]] == ["가 보험 · 상품요약서 · 2026-01-01"]
    assert docs[1]["source_url"] == "https://e.kr/1.pdf" and docs[1]["text_pack"] == "a.tar.xz"
    import pull_archive
    out = tmp_path / "out"; out.mkdir()
    assert pull_archive.unpack_text_packs(out, tmp_path / "packs") == 1
    assert (out / f"{docs[1]['sha256']}.txt").read_text() == BODY + "가 보험:2026-01-01"
    run(m, monkeypatch, store, cats, "b")
    assert len(json.loads(index.read_text())["documents"]) == 2 and not (tmp_path / "packs/b.tar.xz").exists()


def test_changed_original_is_skipped(tmp_path, monkeypatch):
    m, store, cats, index = setup(tmp_path, monkeypatch)
    for f in (store / "raw").glob("*.pdf"):
        f.write_bytes(b"other")
    run(m, monkeypatch, store, cats, "a")
    assert len(json.loads(index.read_text())["documents"]) == 1


def test_resolve_url_only_doc():
    from extract_terms_docs import resolve
    assert resolve("https://e.kr", {"url": "https://a.kr/x.pdf"}) == ("https://a.kr/x.pdf", None, None, "x.pdf")


def test_shared_method_doc_is_not_used(tmp_path, monkeypatch):
    m, store, cats, _ = setup(tmp_path, monkeypatch)
    cat = json.loads((cats / "insurer-001.json").read_text())
    for v in cat["versions"]:
        v["docs"]["method"] = "/m.pdf"
    (cats / "insurer-001.json").write_text(json.dumps(cat))
    rows = [("가 보험:2026-01-01", "s1"), ("나 보험:2026-01-01", "s1"), ("가 보험:2025-01-01", "s2")]
    f = store / "state/insurer-001.jsonl"
    f.write_text("\n".join(json.dumps({"id": i, "kind": "method", "sha256": s}) for i, s in rows))
    assert m.pick(store / "state", cats, [], "method") == []
    f.write_text(json.dumps({"id": rows[0][0], "kind": "method", "sha256": "s1"}))
    assert [r["sha256"] for _, _, r in m.pick(store / "state", cats, [], "method")] == ["s1"]
    assert m.pick(store / "state", cats, [], "method", frozenset({("insurer-001", "가보험")})) == []
