"""대량 수집기: 순서·이어받기·차단 시 멈춤·볼트 미접근."""
import argparse, importlib, json, sys, threading, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/insu/terms"))


def load(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["x", "--out", str(tmp_path)])
    monkeypatch.setenv("INSU_TERMS_WORK_DIR", str(tmp_path))
    sys.modules.pop("bulk_fetch", None)
    m = importlib.import_module("bulk_fetch")
    cats = tmp_path / "cats"; cats.mkdir()
    V = [{"id": f"{c}:{d}", "product_name": c, "sale_start": d, "on_sale": s, "docs": {"terms": f"/{c}{d}.pdf"}}
         for c, d, s in [("가", "2020-01-01", False), ("가", "2025-01-01", True), ("나", "2019-01-01", False), ("나", "2021-01-01", False)]]
    (cats / "insurer-001.json").write_text(json.dumps({"insurer": "시험", "base": "https://e.kr", "versions": V}))
    monkeypatch.setattr(m, "CATALOG_DIR", cats)
    monkeypatch.setattr(m, "pdf_to_pages", lambda p: ["본문"])
    for d in ("raw", "text", "state", "tmp"):
        (tmp_path / d).mkdir()
    return m, V


class Fake:
    def __init__(self, err=None): self.err, self.urls = err, []
    def request(self, url, **k):
        self.urls.append(url)
        if self.err: raise self.err
        return 200, {}, b"%PDF-1.7 " + url.encode()


ARGS = argparse.Namespace(stage=None, limit=0, interval=0, min_free_gb=0, text_only=False)


def test_order_and_resume(tmp_path, monkeypatch):
    m, V = load(tmp_path, monkeypatch)
    assert [(s, v["id"]) for s, _, v in m.plan(V)] == [(1, "가:2025-01-01"), (2, "나:2021-01-01")]
    c = Fake()
    assert m.run_insurer("insurer-001", ARGS, threading.Event(), c) == {"받음": 2}
    with (tmp_path / "state/insurer-001.jsonl").open("a") as f: f.write('{"id": "잘린')
    m.run_insurer("insurer-001", ARGS, threading.Event(), c)
    assert len(c.urls) == 2 and len(list((tmp_path / "raw").glob("*.pdf"))) == 2


def test_text_only_keeps_no_pdf_but_leaves_old_ones(tmp_path, monkeypatch):
    import gzip
    m, _ = load(tmp_path, monkeypatch)
    args = argparse.Namespace(**{**vars(ARGS), "text_only": True})
    seen = []
    monkeypatch.setattr(m, "pdf_to_pages", lambda p: seen.append(p.exists()) or ["본문"])
    c = Fake()
    assert m.run_insurer("insurer-001", args, threading.Event(), c) == {"받음": 2}
    assert seen == [True, True] and not list((tmp_path / "tmp").iterdir()) and not list((tmp_path / "raw").iterdir())
    rows = [json.loads(x) for x in (tmp_path / "state/insurer-001.jsonl").read_text().splitlines()]
    assert all(r["pdf_kept"] is False and r["bytes"] and len(r["sha256"]) == 64 for r in rows)
    assert gzip.decompress((tmp_path / "text" / f"{rows[0]['sha256']}.txt.gz").read_bytes()).decode() == "본문"
    # 이미 보관 중인 PDF 는 그대로 둔다
    (tmp_path / "state/insurer-001.jsonl").unlink()
    kept = tmp_path / "raw" / f"{rows[0]['sha256']}.pdf"
    kept.write_bytes(b"%PDF- old")
    m.run_insurer("insurer-001", args, threading.Event(), Fake())
    assert kept.read_bytes() == b"%PDF- old"


def test_block_stops_at_once_and_is_retried_later(tmp_path, monkeypatch):
    m, _ = load(tmp_path, monkeypatch)
    c = Fake(urllib.error.HTTPError("u", 403, "x", {}, None))
    assert m.run_insurer("insurer-001", ARGS, threading.Event(), c)["멈춤"] == 1
    assert len(c.urls) == 1
    assert m.run_insurer("insurer-001", ARGS, threading.Event(), Fake()) == {"받음": 2}


def test_empty_file_skipped_but_two_in_a_row_stop(tmp_path, monkeypatch):
    m, _ = load(tmp_path, monkeypatch)

    class Seq(Fake):
        def __init__(self, blobs): super().__init__(); self.blobs = blobs
        def request(self, url, **k): self.urls.append(url); return 200, {}, self.blobs.pop(0)

    assert m.run_insurer("insurer-001", ARGS, threading.Event(), Seq([b"", b"\r\n%PDF-1.4 x"])) == {"실패": 1, "받음": 1}
    (tmp_path / "state/insurer-001.jsonl").unlink()
    got = m.run_insurer("insurer-001", ARGS, threading.Event(), Seq([b"", b""]))
    assert got == {"실패": 2, "멈춤": 1}


def test_never_targets_blocked_or_vault(tmp_path, monkeypatch):
    m, _ = load(tmp_path, monkeypatch)
    assert m.targets(["insurer-005", "insurer-014", "insurer-003", "insurer-001"]) == ["insurer-001"]
    assert "/Volumes" not in Path(m.__file__).read_text()


def test_filename_brackets_are_encoded():
    from adapters import download_spec
    u = download_spec({"url": "https://e.kr/d?fName=/a/보험 PLUS [D](무배당).pdf"})[0]
    assert "[" not in u and "%5BD%5D(" in u and u.startswith("https://e.kr/d?fName=/a/")


def test_lifeplanet_list():
    from adapters import lifeplanet_rows
    row = {"prdCd": "1", "prdNm": "정기", "prdScCd": "11", "saleYn": "Y", "saleStYmd": "20260101", "saleEdYmd": "99991231",
           "insTxtPat": "a_03.pdf", "prdSryPat": "a_01.pdf", "prdMdPat": None}
    got = lifeplanet_rows("<script>var result     = " + json.dumps({"outData": {"prdList": [row, row]}}) + ";\nvar x = 1;")
    assert len(got) == 1 and got[0]["on_sale"] and got[0]["sale_end"] is None and got[0]["line"] == "정기보험"
    assert got[0]["docs"]["terms"]["form"] == {"fileName": "a_03.pdf", "downloadPathType": "0"} and "method" not in got[0]["docs"]
