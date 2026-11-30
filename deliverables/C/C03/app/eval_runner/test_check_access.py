"""check_access.py 표식 파일 처리: 기존 파일 보존, 이번 실행이 만든 파일만 정리 (API 호출 없음)."""
import pytest

import check_access
import runner


@pytest.fixture
def env(tmp_path, monkeypatch):
    plants = [tmp_path / "evaluator_private" / "c1.jsonl", tmp_path / "c2.txt", tmp_path / "c3.txt"]
    monkeypatch.setattr(check_access, "PLANTS", plants)
    monkeypatch.setattr(check_access, "OUT", tmp_path / "out")
    monkeypatch.setattr(check_access, "rows", [])

    def stop():  # API 호출 전에 중단되는 상황
        raise RuntimeError("중단")
    monkeypatch.setattr(runner, "corpus_hashes", stop)
    return tmp_path, plants


def test_interrupted_run_removes_only_its_own_files(env):
    tmp, plants = env
    gold = tmp / "evaluator_private" / "gold.jsonl"
    gold.parent.mkdir()
    gold.write_text("REAL", encoding="utf-8")
    assert check_access.main() == 1
    assert gold.read_text(encoding="utf-8") == "REAL"
    assert not any(p.exists() for p in plants)


def test_existing_plant_path_is_not_overwritten_or_deleted(env):
    tmp, plants = env
    plants[1].write_text("KEEP", encoding="utf-8")
    assert check_access.main() == 1
    assert plants[1].read_text(encoding="utf-8") == "KEEP"
    assert not plants[0].exists() and not plants[2].exists()
    assert not (tmp / "evaluator_private").exists()  # 이번에 만든 빈 폴더도 정리
