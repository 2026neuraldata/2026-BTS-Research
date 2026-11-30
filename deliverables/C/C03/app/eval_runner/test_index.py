"""C03 3단계: 후보 검색 색인이 허용 PDF 2종(S021, S022)만으로 새로 만들어졌는지 확인 (실제 색인 파일 사용).
실행: python -m pytest eval_runner/test_index.py -q   (첫 실행은 PDF 쪽 수를 세느라 1~2분)"""
import gzip
import json
import random

import pytest

import runner

pytestmark = pytest.mark.skipif(not runner.INDEX.exists(), reason="색인 없음: python runner.py 로 먼저 생성")


@pytest.fixture(scope="module")
def index():
    with gzip.open(runner.INDEX, "rt", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def readers():
    from pypdf import PdfReader
    return {sid: PdfReader(runner.CORPUS / runner.ALLOWED[sid][0]) for sid in runner.PDF_IDS}


def test_signature_is_allowed_hashes(index):
    assert index["sig"] == {sid: runner.ALLOWED[sid][1] for sid in runner.PDF_IDS}


def test_only_allowed_sources(index):
    assert {p["source_id"] for p in index["pages"]} == set(runner.PDF_IDS)
    assert set(index["pages"][0]) == {"source_id", "title", "page", "text"}


def test_every_pdf_page_once_in_order(index, readers):
    for sid, r in readers.items():
        pages = [p["page"] for p in index["pages"] if p["source_id"] == sid]
        assert pages == list(range(1, len(r.pages) + 1))


def test_sample_pages_match_fresh_extraction(index, readers):
    for p in random.Random(0).sample(index["pages"], 5):
        assert (readers[p["source_id"]].pages[p["page"] - 1].extract_text() or "") == p["text"]


def test_not_the_app_cache():
    app_cache = runner.HERE.parent / "literature_pages.json.gz"
    assert runner.INDEX.resolve() != app_cache.resolve()
    assert runner.INDEX.resolve().parent.parent == runner.HERE.resolve()


def test_tampered_cache_is_not_trusted(tmp_path, monkeypatch, index):
    """sig는 맞지만 비허용 source_id를 넣은 캐시 → 그대로 쓰지 않고 PDF에서 다시 만든다."""
    bad = tmp_path / "pages.json.gz"
    with gzip.open(bad, "wt", encoding="utf-8") as f:
        json.dump({"sig": index["sig"], "pages": index["pages"] + [{"source_id": "GOLD", "title": "x", "page": 1,
                                                                     "text": "leak"}]}, f)
    monkeypatch.setattr(runner, "INDEX", bad)
    pages = runner.load_pages()
    assert {p["source_id"] for p in pages} == set(runner.PDF_IDS)
    assert runner.pages_hash(pages) == runner.INDEX_PAGES_SHA256
