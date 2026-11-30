"""C03 6단계: C 전문 도구가 일반화된 기능으로 연결되는지 별도 개발 fixture(SYNTHETIC)로 검증하고,
운영 상수·정답 하드코딩·개발 보관 경로 참조가 실행기에 없는지 정적으로 검사한다.
fixture 기대값은 C02 regression_test.py의 logic 직접 호출 결과와 같다 (도구 계층을 거쳐도 같아야 함).
실행: python -m pytest eval_runner/test_fixture.py -q"""
import ast
import json
import re

import pytest

import runner
from test_runner import FINAL, PAGES, Q, Mock, resp, tool

FIXTURE = runner.HERE.parent / "fixtures" / "synthetic_jar.csv"


@pytest.fixture(scope="module")
def fx():
    df = runner.logic.load_jar_tests(FIXTURE)
    assert (df.qc == "synthetic").all() and set(df.src) == {"SynA", "SynB"}  # 실측 자료와 섞이지 않음
    return df


@pytest.fixture
def t(fx):
    return runner.Tools("C", None, PAGES, {"internal_calls": [], "transport_errors": []}, df=fx)


def rec(t, goals, site="SynA", raw=50, coag="FeCl3"):
    out = t.run("jar_recommend", {"coagulant": coag, "raw_ntu": raw, "goals": goals, "site": site})
    assert "error" not in out, out
    return out


def cid(out):
    return out["recommended"] and out["recommended"]["cid"]


@pytest.mark.parametrize("goals,expected", [
    ({"t5": 3, "t30": 3}, "SynA_pH8_D20"),      # 다중 목표, 같은 투입량 → 최대 잔류 낮은 pH8
    ({"t5": 6, "t30": 3.5}, "SynA_pH8_D10"),    # 시점별 다른 목표
    ({"t5": 3.5, "t30": 3.5}, "SynA_pH8_D20"),  # 같은 값 단일 목표는 더 엄격
    ({"t5": 2.5}, "SynA_pH8_D20"),              # 5분만
    ({"t30": 0.5}, None),                       # 목표 미충족 → 추천 없음
])
def test_recommend_goals_and_time_filters(t, goals, expected):
    assert cid(rec(t, goals)) == expected


def test_tie_gives_co_candidates(fx):
    """같은 투입량에서 잔류 탁도까지 같으면 공동 후보 (현재 pH·pH 7 우선 규칙 없음)."""
    df = fx.copy()
    df.loc[df.cid == "SynA_pH6_D20", "t30"] = 2.8  # pH8_D20(2.8)과 같게 만든 가상 동률
    out = runner.Tools("C", None, PAGES, {"internal_calls": []}, df=df).run(
        "jar_recommend", {"coagulant": "FeCl3", "raw_ntu": 50, "goals": {"t30": 3}, "site": "SynA"})
    assert [r["cid"] for r in out["co_candidates"]] == ["SynA_pH6_D20", "SynA_pH8_D20"]
    assert out["recommended"]["cid"] in ("SynA_pH6_D20", "SynA_pH8_D20")
    alone = rec(runner.Tools("C", None, PAGES, {"internal_calls": []}, df=fx), {"t30": 3})
    assert [r["cid"] for r in alone["co_candidates"]] == ["SynA_pH6_D20"]  # 원래 fixture는 pH6 2.5 < pH8 2.8 → 단독


def test_recommend_keeps_actual_dose_precision(t):
    out = rec(t, {"t5": 6, "t30": 3.5})  # → SynA_pH8_D10
    assert out["recommended"]["dose"] == 10.05  # 명목 10이 아닌 실제 투입량


def test_site_filter(t):
    # 이 fixture는 SynA 원수 ~50, SynB ~100이라 ±30% 안에 두 지역이 함께 들어갈 수 없다 → 필터 자체를 검증
    no_site = t.run("jar_recommend", {"coagulant": "FeCl3", "raw_ntu": 100, "goals": {"t30": 9}})
    assert {r["src"] for r in no_site["comparable"]} == {"SynB"} and len(no_site["comparable"]) == 6
    assert rec(t, {"t30": 9}, site="SynA", raw=100)["comparable"] == []
    assert cid(rec(t, {"t30": 3}, site="SynB", raw=100)) == "SynB_pH8_D10"


@pytest.mark.parametrize("raw,coag", [(200, "FeCl3"), (50, "PAC"), (50, "Alum")])
def test_out_of_range_or_missing_coagulant_gives_nothing(t, raw, coag):
    out = rec(t, {"t30": 3}, raw=raw, coag=coag)
    assert out["comparable"] == [] and out["recommended"] is None


def test_common_two_sites(t):
    out = t.run("jar_common", {"coagulant": "FeCl3", "goals": {"t30": 3}})
    assert out["recommended_design"] == "pH8_D20"  # SynB_pH8_D10(3.0)은 충족하지만 SynA_pH8_D10(3.5) 미달
    assert {r["src"] for r in out["rows_meeting_in_all_sites"] if r["cid"].endswith("pH8_D20")} == {"SynA", "SynB"}
    assert t.run("jar_common", {"coagulant": "FeCl3", "goals": {"t30": 0.5}})["recommended_design"] is None


@pytest.mark.parametrize("times,expected", [
    (["t30"], ["SynA_pH8_D10", "SynA_pH6_D20", "SynA_pH6_D30"]),
    (["t5", "t30"], ["SynA_pH8_D10", "SynA_pH8_D20", "SynA_pH6_D30"]),
])
def test_pareto(t, times, expected):
    out = t.run("jar_pareto", {"coagulant": "FeCl3", "times": times, "site": "SynA"})
    assert [r["cid"] for r in out] == expected


def test_unit_calculation(t):
    assert t.run("calculate", {"expression": "(30.15-20.1)*5000/1000"})["result"] == pytest.approx(50.25)


def test_tool_result_actually_reaches_model(fx, monkeypatch):
    """도구 결과가 다음 API 요청의 tool_result로 모델에게 그대로 전달되는지 (실제 연결)."""
    monkeypatch.setattr(runner.logic, "load_jar_tests", lambda path: fx)
    m = Mock(resp([tool("jar_recommend", {"coagulant": "FeCl3", "raw_ntu": 50, "goals": {"t5": 6, "t30": 3.5},
                                          "site": "SynA"}, "x")], "tool_use"), resp([FINAL]))
    rec_ = runner.run_one(Q, "C", m, PAGES)
    sent = m.calls[1]["messages"][-1]["content"][0]
    assert sent["tool_use_id"] == "x" and json.loads(sent["content"])["recommended"]["cid"] == "SynA_pH8_D10"
    assert rec_["context_source_ids"] == ["S018"]


def test_b_has_effective_raw_access_to_same_rows():
    """B는 전문 도구 없이도 C와 같은 S018 원자료 전체를 읽을 수 있다."""
    b = runner.Tools("B", None, PAGES, {"internal_calls": []})
    csv_text = b.run("read_csv", {"source_id": "S018"})
    ids = [line.split(",")[0] for line in csv_text.splitlines()[1:] if line]
    c = runner.Tools("C", None, PAGES, {"internal_calls": []})
    assert ids == list(c.df.cid) and len(ids) == 24


# ---------- 하드코딩·운영 자료·개발 보관 경로 정적 검사 ----------

SRC = (runner.HERE / "runner.py").read_text(encoding="utf-8")
TREE = ast.parse(SRC)
DOCSTRINGS = {id(n.body[0].value) for n in ast.walk(TREE)
              if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body
              and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
STRINGS = [n.value for n in ast.walk(TREE) if isinstance(n, ast.Constant) and isinstance(n.value, str)
           and id(n) not in DOCSTRINGS]


def test_only_pure_logic_functions_used():
    used = {n.attr for n in ast.walk(TREE)
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "logic"}
    allowed = {"LABELS", "TIE_RULE", "make_search", "search_all", "recommend", "tied", "common", "pareto",
               "load_jar_tests", "anthropic", "_client"}
    # 금지 예: savings·CO2_PER_KG(운영 탄소 계수), load_pages·PAGES·DATA(앱 12 PDF 캐시), _ask(fallback 켜짐)
    assert used <= allowed, used - allowed


@pytest.mark.parametrize("bad", ["CO2", "kgCO2", "E01", "E02", "literature_pages", "제출물", ".zip",
                                 "search_eval", "test_logic", "eval_search", "fixtures", "evaluator_private",
                                 "gold", "source_page_mapping", "rubric", "split_manifest", "L01",
                                 "github.com", "drive.google", "http://", "https://", "data/"])
def test_no_forbidden_reference_in_code_strings(bad):
    assert not [s for s in STRINGS if bad.lower() in s.lower()]


def test_no_final_question_ids_or_answers_hardcoded():
    assert not [s for s in STRINGS if re.fullmatch(r"(Q|L01[-_]?)\d{1,2}", s)]
    assert "selected_option" not in {s for s in STRINGS if s in ("A", "B", "C", "D")}  # 정답 선택지 상수 없음
    assert not re.search(r"""['"]selected_option['"]\s*:\s*['"][A-D]['"]""", SRC)


def test_corpus_dir_has_only_allowed_files():
    assert sorted(p.name for p in runner.CORPUS.iterdir()) == sorted(n for n, _ in runner.ALLOWED.values())
