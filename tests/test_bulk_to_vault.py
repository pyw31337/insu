"""볼트 복사: 다른 컴퓨터가 쓰는 중이면 시작하지 않고, 있는 파일은 덮지 않고, 상한에서 멈춘다."""
import importlib, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/insu/terms"))


def test_owner_token(tmp_path):
    m = importlib.import_module("bulk_to_vault")
    (tmp_path / "locks").mkdir()
    t = tmp_path / "macmini.heartbeat.json"; t.write_text('{"host": "macmini"}')
    now = time.time()
    assert m.other_owner(tmp_path, now, "imac.local") == t.name
    assert m.other_owner(tmp_path, now, "macmini.local") is None
    assert m.other_owner(tmp_path, now + 1000, "imac.local") is None


def test_copy(tmp_path, monkeypatch):
    m = importlib.import_module("bulk_to_vault")
    monkeypatch.setattr(m, "low_space", lambda p: False)
    src, dst = tmp_path / "s", tmp_path / "d"
    src.mkdir(); dst.mkdir()
    for n in "abc":
        (src / f"{n}.txt").write_text(n * 10)
    (dst / "a.txt").write_text("기존")
    assert m.copy_new(sorted(src.glob("*")), dst, cap=15) == (1, 1, 10)
    assert (dst / "a.txt").read_text() == "기존" and not (dst / "c.txt").exists() and not list(dst.glob(".*"))
