"""원본 PDF 는 지워져도 되지만, 텍스트가 많이 사라지면 볼트 손상으로 보고 멈춘다."""
import importlib, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/insu/terms"))


def run(tmp_path, monkeypatch, texts):
    m = importlib.import_module("validate_catalog")
    monkeypatch.setenv("INSU_TERMS_WORK_DIR", str(tmp_path))
    monkeypatch.setattr(m, "WORK_DIR", tmp_path)
    monkeypatch.setattr(m, "raw_root", lambda: tmp_path / "raw")
    monkeypatch.setattr(m, "CATALOG_DIR", tmp_path)
    rows = [{"id": str(i), "fetched": {"terms": {"sha256": f"{i:064x}"}}} for i in range(12)]
    (tmp_path / "insurer-001.json").write_text(json.dumps({"insurer_id": "insurer-001", "versions": rows}))
    (tmp_path / "text").mkdir()
    for i in range(texts):
        (tmp_path / "text" / f"{i:064x}.txt").write_text("본문")
    return m.check_fetched_files()


def test_missing_raw_only_warns(tmp_path, monkeypatch, capsys):
    assert run(tmp_path, monkeypatch, 12) == [] and "12건" in capsys.readouterr().out


def test_few_missing_texts_warn_many_fail(tmp_path, monkeypatch):
    assert run(tmp_path, monkeypatch, 2) == []
    (tmp_path / "text").rename(tmp_path / "gone")
    assert len(run(tmp_path, monkeypatch, 1)) == 1
