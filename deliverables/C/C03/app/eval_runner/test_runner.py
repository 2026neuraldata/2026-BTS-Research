"""C03 1단계 검증 (mock API): A/B/C 실행 경로, 도구 분리, fresh context, 경로 입력 차단, 정답 필드 차단.
실제 API 검증은 2단계. 실행: python -m pytest eval_runner/test_runner.py -q"""
import json
from types import SimpleNamespace as NS

import anthropic
import httpx
import pytest

import runner

PAGES = [{"source_id": "S021", "title": "S021", "page": 1, "text": "rapid mix coagulant dispersion flocculation"},
         {"source_id": "S022", "title": "S022", "page": 2, "text": "ferric chloride dosage turbidity removal"},
         {"source_id": "S022", "title": "S022", "page": 3, "text": "sludge thickening flocculation basin"}]
PAGES += [{**p, "page": p["page"] + 100} for p in PAGES]  # TF-IDF min_df=2 / max_df=0.5를 만족하도록 쪽 수를 늘림
Q = {"question_id": "T1", "title": "t", "question": "질문", "options": {"A": "가", "B": "나"},
     "answer": "B", "gold_evidence": "LEAK_MARKER_7f3a"}


def resp(content, stop="end_turn", model="claude-opus-5-5"):
    return NS(id="msg", model=model, stop_reason=stop, content=content,
              usage=NS(input_tokens=10, output_tokens=5))


def text(s):
    return NS(type="text", text=s)


def tool(name, args, i="tu1"):
    return NS(type="tool_use", name=name, input=args, id=i)


class Mock:
    """미리 정한 응답을 차례로 돌려주고, 받은 요청을 모두 저장한다."""

    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []
        self.messages = self

    def create(self, **kw):
        self.calls.append(json.loads(json.dumps(kw, default=lambda o: vars(o))))
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def api_error(status):
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    if status is None:
        return anthropic.APIConnectionError(request=req)
    return anthropic.APIStatusError("err", response=httpx.Response(status, request=req), body=None)


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(runner.time, "sleep", lambda s: None)


FINAL = text(json.dumps({"selected_option": "B", "evidence": "근거", "sources": ["S018"]}))


@pytest.mark.parametrize("variant,expected", [
    ("A", []), ("B", ["search_text", "read_csv"]),
    ("C", ["search_text", "read_csv", "search_literature", "jar_recommend", "jar_common", "jar_pareto", "calculate"])])
def test_tools_offered_per_variant(variant, expected):
    m = Mock(resp([FINAL]))
    rec = runner.run_one(Q, variant, m, PAGES)
    assert [t["name"] for t in m.calls[0].get("tools", [])] == expected
    assert rec["selected_option"] == "B" and rec["failure_reason"] is None


def test_no_fallback_and_settings():
    m = Mock(resp([FINAL]))
    runner.run_one(Q, "B", m, PAGES)
    c = m.calls[0]
    assert "fallbacks" not in c and "betas" not in c
    assert c["model"] == "claude-opus-5-5" and c["max_tokens"] == 16000 and c["output_config"]["effort"] == "medium"
    assert "temperature" not in c and "top_p" not in c


def test_gold_fields_never_sent():
    m = Mock(resp([FINAL]))
    runner.run_one(Q, "C", m, PAGES)
    assert "LEAK_MARKER_7f3a" not in json.dumps(m.calls, ensure_ascii=False)


def test_fresh_context_per_question():
    m = Mock(resp([FINAL]), resp([FINAL]))
    runner.run_one(Q, "B", m, PAGES)
    runner.run_one({**Q, "question_id": "T2", "question": "두번째"}, "B", m, PAGES)
    assert len(m.calls[1]["messages"]) == 1 and "두번째" in m.calls[1]["messages"][0]["content"]


def test_b_cannot_use_domain_tool():
    m = Mock(resp([tool("jar_recommend", {"coagulant": "FeCl3", "raw_ntu": 33, "goals": {"t30": 5}})],
                  "tool_use"), resp([FINAL]))
    rec = runner.run_one(Q, "B", m, PAGES)
    assert "쓸 수 없는 도구" in rec["tool_calls"][0]["output"]["error"]


@pytest.mark.parametrize("sid", ["../.env", "gold.jsonl", "S021", "../evaluator_private/gold.jsonl"])
def test_read_csv_rejects_non_allowlisted(sid):
    t = runner.Tools("B", None, PAGES, {"internal_calls": []})
    out = t.run("read_csv", {"source_id": sid})
    assert isinstance(out, dict) and "error" in out


def test_read_csv_and_c_tools_work():
    m = Mock(resp([tool("read_csv", {"source_id": "S018"}, "a"),
                   tool("jar_recommend", {"coagulant": "FeCl3", "raw_ntu": 33, "goals": {"t30": 2},
                                          "site": "언양"}, "b"),
                   tool("calculate", {"expression": "(50-4)/50*100"}, "c")], "tool_use"), resp([FINAL]))
    rec = runner.run_one(Q, "C", m, PAGES)
    out = [c["output"] for c in rec["tool_calls"]]
    assert out[0].startswith("condition_id")
    # 실측 자료의 추천 결과는 기대값으로 적지 않는다 (최종 문항 정답과 겹칠 수 있음). 값 검증은 test_fixture.py
    assert set(out[1]) >= {"comparable", "recommended", "tie_rule"} and out[1]["comparable"]
    assert out[2] == {"result": 92.0}


def test_search_returns_pdf_page_and_logs_it():
    m = Mock(resp([tool("search_text", {"query": "ferric chloride dosage"})], "tool_use"), resp([FINAL]))
    rec = runner.run_one(Q, "B", m, PAGES)
    assert all("pdf_page" in p and "page" not in p for p in rec["tool_calls"][0]["output"])
    assert ("S022", 2) in [tuple(p) for p in rec["retrieved_pages"]]


@pytest.mark.parametrize("expr", ["__import__('os')", "open('x')", "(1).real", "a+1"])
def test_calculate_rejects_code(expr):
    with pytest.raises(Exception):
        runner._calc(expr)


def test_served_model_mismatch_is_failure():
    rec = runner.run_one(Q, "A", Mock(resp([FINAL], model="claude-sonnet-5-5")), None)
    assert "served model differs" in rec["failure_reason"]


def test_malformed_json_is_format_failure_without_retry():
    m = Mock(resp([text("B입니다")]))
    rec = runner.run_one(Q, "A", m, None)
    assert rec["format_failure"] and len(m.calls) == 1


@pytest.mark.parametrize("ans", [
    {"selected_option": "B"},                                                  # evidence/sources 누락
    {"selected_option": "Z", "evidence": "e", "sources": []},                  # 선택지 밖
    {"selected_option": ["B"], "evidence": "e", "sources": []},                # 배열 선택지
    {"selected_option": "B", "evidence": 1, "sources": []},                    # 자료형
    {"selected_option": "B", "evidence": "e", "sources": "S018"},
    {"selected_option": "B", "evidence": "e", "sources": [], "extra": 1},      # 추가 키
    ["B"],
])
def test_schema_violation_is_format_failure(ans):
    m = Mock(resp([text(json.dumps(ans))]))
    rec = runner.run_one(Q, "A", m, None)
    assert rec["format_failure"] and rec["failure_reason"].startswith("format_failure")
    assert rec["selected_option"] is None and rec["response"] == json.dumps(ans) and len(m.calls) == 1


def test_abnormal_stop_is_format_failure():
    rec = runner.run_one(Q, "A", Mock(resp([FINAL], stop="max_tokens")), None)
    assert rec["format_failure"] and "max_tokens" in rec["failure_reason"] and rec["selected_option"] is None


def test_null_abstain_is_valid():
    m = Mock(resp([text(json.dumps({"selected_option": None, "evidence": "근거 부족", "sources": []}))]))
    rec = runner.run_one(Q, "A", m, None)
    assert not rec["format_failure"] and rec["failure_reason"] is None and rec["selected_option"] is None


@pytest.mark.parametrize("status", [None, 429, 500, 529])
def test_transport_error_retried_once_and_logged(status):
    m = Mock(api_error(status), resp([FINAL]))
    rec = runner.run_one(Q, "A", m, None)
    assert rec["selected_option"] == "B" and rec["retries"] == 1 and len(m.calls) == 2


def test_second_transport_error_fails_without_third_call():
    m = Mock(api_error(500), api_error(500), resp([FINAL]))
    rec = runner.run_one(Q, "A", m, None)
    assert rec["failure_reason"] and rec["retries"] == 1 and len(m.calls) == 2


@pytest.mark.parametrize("status", [400, 401, 403])
def test_permanent_error_not_retried(status):
    m = Mock(api_error(status), resp([FINAL]))
    rec = runner.run_one(Q, "A", m, None)
    assert rec["failure_reason"] and rec["retries"] == 0 and len(m.calls) == 1


def test_real_client_settings():
    c = runner.client()
    assert c.max_retries == 0 and c.timeout == 120


# ---------- 3단계: A 자료 없음, 웹·임의 경로 차단 ----------

def test_a_payload_has_no_corpus_content():
    m = Mock(resp([FINAL]))
    runner.run_one(Q, "A", m, PAGES)  # pages를 넘겨도 A는 쓰지 않아야 한다
    sent = json.dumps(m.calls, ensure_ascii=False)
    assert "tools" not in m.calls[0] and "Eonyang" not in sent and "flocculation" not in sent


@pytest.mark.parametrize("variant", "ABC")
def test_no_server_side_tools_or_external_connectors(variant):
    m = Mock(resp([FINAL]))
    runner.run_one(Q, variant, m, PAGES)
    c = m.calls[0]
    assert not {"mcp_servers", "container", "betas"} & set(c)
    assert all("type" not in t for t in c.get("tools", []))  # web_search·web_fetch·code_execution 같은 서버 도구 없음


def test_tool_inputs_take_no_path_or_url():
    for t in runner.GENERIC_TOOLS + runner.DOMAIN_TOOLS:
        props = t["input_schema"]["properties"]
        assert not {"path", "file", "url", "uri", "filename"} & set(props)
        assert t["input_schema"]["additionalProperties"] is False


@pytest.mark.parametrize("variant", "BC")
def test_runtime_file_access_stays_in_corpus(variant):
    """Python 감사 훅으로 실행 중 열린 파일을 모두 기록: 프로젝트 안에서는 corpus/만 열려야 한다."""
    import sys
    from pathlib import Path

    opened, sockets = [], []
    project = runner.HERE.parent.resolve()

    def hook(event, args):
        if event == "open" and isinstance(args[0], (str, bytes, Path)):
            opened.append(Path(args[0].decode() if isinstance(args[0], bytes) else args[0]).resolve())
        elif event.startswith("socket."):
            sockets.append(event)

    calls = [tool("read_csv", {"source_id": "S018"}, "a"), tool("read_csv", {"source_id": "D02_DICTIONARY"}, "b"),
             tool("search_text", {"query": "ferric chloride"}, "c")]
    if variant == "C":
        calls.append(tool("jar_pareto", {"coagulant": "FeCl3", "times": ["t30"]}, "d"))
    m = Mock(resp(calls, "tool_use"), resp([FINAL]))
    active = [True]
    sys.addaudithook(lambda e, a: hook(e, a) if active[0] else None)  # 훅은 제거할 수 없어 플래그로 끈다
    try:
        runner.run_one(Q, variant, m, PAGES)
    finally:
        active[0] = False
    inside = [p for p in opened if project in p.parents]
    assert inside and all(p.parent == runner.CORPUS.resolve() for p in inside), inside
    assert not sockets


# ---------- 5단계: 필수 로그·비용·채점 자료 분리 ----------

def test_record_has_all_required_fields_and_no_scoring_fields():
    m = Mock(resp([tool("read_csv", {"source_id": "S018"}, "a")], "tool_use"), resp([FINAL]))
    rec = runner.run_one(Q, "C", m, PAGES, author="tester")
    assert not [f for f in runner.REQUIRED_FIELDS if f not in rec]
    assert not {"human_option_score", "human_evidence_score", "judge_score", "answer", "gold_evidence"} & set(rec)
    assert rec["author"] == "tester" and rec["attempt_id"] == f"{rec['run_id']}:a2"
    s = rec["actual_generation_settings"]
    assert s["model"] == "claude-opus-5-5" and s["effort"] == "medium" and s["fallbacks"] is None
    assert s["tools"] == rec["tools_offered"]


def test_cost_and_tokens():
    m = Mock(resp([tool("read_csv", {"source_id": "S018"}, "a")], "tool_use"), resp([FINAL]))
    rec = runner.run_one(Q, "B", m, PAGES)
    assert rec["input_tokens"] == 20 and rec["output_tokens"] == 10
    assert rec["cost"] == pytest.approx((20 * 4 + 10 * 20) / 1e6)
    assert runner.cost_usd([{"model": "unknown", "input_tokens": 1, "output_tokens": 1}]) is None


def test_internal_query_call_is_logged_and_costed():
    q_reply = resp([text("ferric chloride dosage\nrapid mixing\nflocculation basin")])
    m = Mock(resp([tool("search_literature", {"question": "응집제"}, "a")], "tool_use"), q_reply, resp([FINAL]))
    rec = runner.run_one(Q, "C", m, PAGES)
    assert len(rec["internal_model_calls"]) == 1 and rec["internal_model_calls"][0]["effort"] == "low"
    assert m.calls[1]["output_config"]["effort"] == "low"
    assert rec["input_tokens"] == 30 and rec["cost"] == pytest.approx((30 * 4 + 15 * 20) / 1e6)


def test_context_source_ids_only_what_was_returned():
    m = Mock(resp([tool("read_csv", {"source_id": "S018"}, "a"), tool("read_csv", {"source_id": "../.env"}, "b"),
                   tool("search_text", {"query": "ferric chloride dosage"}, "c")], "tool_use"), resp([FINAL]))
    rec = runner.run_one(Q, "B", m, PAGES)
    assert rec["context_source_ids"] == ["S018", "S022"]


def test_refusal_records_stop_details():
    r = resp([], stop="refusal")
    r.stop_details = NS(category="cyber", explanation="x")
    rec = runner.run_one(Q, "A", Mock(r), None)
    assert rec["failure_reason"] == "refusal" and rec["stop_details"]["category"] == "cyber"


def test_app_commit_only_when_code_matches_release(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "HERE", tmp_path)
    assert runner._app_commit() is None  # release.json 없음
    (tmp_path / "release.json").write_text(json.dumps({"commit": "abc", "code_sha256": runner.CODE_SHA256}))
    assert runner._app_commit() == "abc"
    (tmp_path / "release.json").write_text(json.dumps({"commit": "abc", "code_sha256": {"runner.py": "x"}}))
    assert runner._app_commit() is None  # 반영본과 코드가 다름


@pytest.mark.parametrize("dev,expected", [(True, "dev_responses.jsonl"), (False, "responses.jsonl")])
def test_dev_and_eval_logs_are_separate(tmp_path, monkeypatch, dev, expected):
    monkeypatch.setattr(runner, "OUT", tmp_path)
    monkeypatch.setattr(runner, "client", lambda: Mock(resp([FINAL])))
    monkeypatch.setattr(runner, "load_pages", lambda: PAGES)
    qf = tmp_path / "q.json"
    qf.write_text(json.dumps(Q, ensure_ascii=False), encoding="utf-8")
    runner.main(["--variant", "A", "--dev", "DEV02"] if dev else ["--variant", "A", "--question", str(qf)])
    assert [p.name for p in tmp_path.glob("*.jsonl")] == [expected]


def test_corpus_hash_mismatch_blocks(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "CORPUS", tmp_path)
    with pytest.raises(ValueError):
        runner.corpus_hashes()
