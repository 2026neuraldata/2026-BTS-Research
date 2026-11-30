"""C03 후보 답변 실행기. A(자료 없음) / B(일반 조회 도구) / C(일반 조회 + 응집 전문 도구).

격리 규칙 (docs/EVALUATION_ACCESS_CONTROL.md):
- 이 실행기가 읽는 파일은 corpus/ 의 허용 네 파일(해시 검증)과, 평가 담당자가 넘긴 문항 1개뿐이다.
- 도구는 source_id만 받고 경로·URL을 받지 않는다. Gold·채점·심사 자료(evaluator_private/)는 이 코드가 모른다.
- 문항마다 새 messages 목록(fresh context). fallback 없음(일반 messages.create에는 fallbacks 인자가 없다).

사용: python runner.py --variant B --question q.json   (q.json = 문항 1개)
      python runner.py --variant C --dev DEV01          (개발용 문항)
"""
import argparse
import ast
import getpass
import gzip
import hashlib
import json
import operator
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))  # C02 logic.py의 순수 함수(추천·Pareto·검색)만 재사용
import logic  # noqa: E402

CORPUS = HERE / "corpus"
INDEX = HERE / "index" / "pages.json.gz"  # 허용 PDF 2종만으로 새로 만든 색인. C01/C02 캐시는 쓰지 않는다.
OUT = HERE / "out"
DEV_QUESTIONS = HERE / "dev_questions.jsonl"

# L02 corpus_manifest.json (2026-11-27)과 같은 해시. 다르면 실행하지 않는다.
ALLOWED = {
    "D02_DICTIONARY": ("data_dictionary.csv", "ddebc86e1e90684917fb9469e106a50359f7124b2f96e3289bdce0b3263ffb82"),
    "S018": ("jar_conditions.csv", "557c98b75443bb493de8d3d70150bb0a10aa14d35f42e2957264078f3d7d3648"),
    "S021": ("S021.pdf", "6a3f80c3531dc94d4d519779d4b243af87332d840541df99356da372df8de55b"),
    "S022": ("S022.pdf", "3dbcae47d8b253ff296be4b4d4ceed2a0ab6c7f4d5494f349e625710b040f50a"),
}
CSV_IDS = ["S018", "D02_DICTIONARY"]
PDF_IDS = ["S021", "S022"]

# L02 evaluation_config.json shared_generation. 실제 API 반영 여부는 C03 2번 단계에서 검증.
# 재시도는 SDK가 아니라 실행기가 1회만 한다 (모든 시도를 로그에 남기려고; SDK 재시도는 0으로 꺼서 중복 없음).
SETTINGS = {"model": "claude-opus-5-5", "max_tokens": 16000, "effort": "medium", "query_effort": "low",
            "timeout_s": 120, "sdk_max_retries": 0, "transport_retries": 1, "retry_delay_s": 5,
            "fallback": False, "max_tool_rounds": 12}
# 100만 토큰당 USD (입력, 출력). claude-api 참고자료 2026-11-03 기준 — 실제 청구액은 Console 사용량으로 대조할 것.
PRICE_PER_MTOK = {"claude-opus-5-5": (4.0, 20.0)}
C02_BASELINE_COMMIT = "a780d88d30e07d7c6d7444aef95d89464dfdeb3d"  # 통합 기준 C02. 실행기 자체는 7단계에서 commit
# 프로토콜 '필수 로그' 필드. 채점 필드(human_*·judge_score)는 후보 기록에 넣지 않고 평가 담당자가 따로 연결한다.
REQUIRED_FIELDS = ["run_id", "timestamp", "app_commit", "model_id", "config_hash", "question_id", "variant",
                   "prompt_hash", "context_source_ids", "retrieved_pages", "response", "selected_option", "latency_s",
                   "retries", "failure_reason", "author", "model_version", "attempt_id",
                   "actual_generation_settings", "corpus_hash", "internal_model_calls", "input_tokens",
                   "output_tokens", "cost", "format_failure"]
INSTRUCTION = ("제시된 선택지 중 가장 적절한 하나를 선택하고 출처·조건·수치 또는 계산에 근거하여 이유를 설명하세요. "
               "자료가 부족하면 이를 명시하고 수치나 출처를 지어내지 마세요.")
SYSTEM = "한국어로 답한다. 확인하지 않은 수치나 출처를 만들지 않는다."


def corpus_hashes():
    """허용 네 파일의 실제 SHA-256. 하나라도 없거나 다르면 ValueError."""
    out = {}
    for sid, (name, want) in ALLOWED.items():
        p = CORPUS / name
        got = hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
        if got != want:
            raise ValueError(f"{sid} 해시 불일치 또는 파일 없음: {name}")
        out[sid] = got
    return out


def corpus_hash(hashes):
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()


# ---------- 허용 자료 색인 ----------

# 11/30 허용 PDF 2종에서 새로 추출해 기존 캐시와 3516쪽 전부 일치 확인한 색인 내용 해시 (pypdf 추출 결과 기준).
INDEX_PAGES_SHA256 = "c4725aa79ef6d55dcf896b9d81b729433b7102b0b2b94cf6c3ed92d4951e3a0e"


def pages_hash(pages):
    return hashlib.sha256(json.dumps(pages, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def load_pages():
    """S021/S022 쪽별 본문. 캐시는 sig만 믿지 않고 내용 해시가 고정값과 같을 때만 쓴다.
    다르면 허용 PDF에서 다시 추출하고, 그 결과도 고정값과 다르면 실행하지 않는다 (ValueError)."""
    sig = {sid: ALLOWED[sid][1] for sid in PDF_IDS}
    if INDEX.exists():
        try:
            with gzip.open(INDEX, "rt", encoding="utf-8") as f:
                cached = json.load(f)
            if cached["sig"] == sig and pages_hash(cached["pages"]) == INDEX_PAGES_SHA256:
                return cached["pages"]
        except (OSError, ValueError, KeyError, TypeError):
            pass  # 깨진 캐시 → 다시 만든다
    from pypdf import PdfReader

    pages = []
    for sid in PDF_IDS:
        for i, page in enumerate(PdfReader(CORPUS / ALLOWED[sid][0]).pages, 1):
            try:
                text = page.extract_text() or ""
            except Exception:  # 깨진 쪽 하나 때문에 색인 전체를 잃지 않게
                text = ""
            pages.append({"source_id": sid, "title": sid, "page": i, "text": text})
    if pages_hash(pages) != INDEX_PAGES_SHA256:
        raise ValueError(f"색인 내용 해시 불일치: {pages_hash(pages)} (pypdf 버전 차이 등 확인 후 고정값 갱신)")
    INDEX.parent.mkdir(exist_ok=True)
    with gzip.open(INDEX, "wt", encoding="utf-8") as f:
        json.dump({"sig": sig, "pages": pages}, f)
    return pages


# ---------- 도구 ----------

def _calc(expr):
    """숫자와 + - * / ** % 괄호만 허용하는 계산기. 이름·호출·속성 접근은 거부."""
    ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
           ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}

    def ev(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in ops:
            return ops[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in ops:
            return ops[type(n.op)](ev(n.operand))
        raise ValueError("숫자와 사칙연산만 쓸 수 있습니다")

    return ev(ast.parse(expr, mode="eval").body)


GENERIC_TOOLS = [
    {"name": "search_text", "description": "두 수처리 교과서(S021, S022) 본문을 검색어로 찾아 관련 쪽을 돌려준다. pdf_page는 PDF 파일의 쪽 번호이며 본문에 인쇄된 쪽 번호와 다를 수 있다.",
     "input_schema": {"type": "object", "required": ["query"], "additionalProperties": False,
                      "properties": {"query": {"type": "string"},
                                     "k": {"type": "integer", "minimum": 1, "maximum": 10}}}},
    {"name": "read_csv", "description": "Jar Test 실험표(S018) 또는 변수 사전(D02_DICTIONARY) CSV 원문을 돌려준다.",
     "input_schema": {"type": "object", "required": ["source_id"], "additionalProperties": False,
                      "properties": {"source_id": {"type": "string", "enum": CSV_IDS}}}},
]
TIMES = {"type": "array", "items": {"type": "string", "enum": ["t5", "t30"]}, "minItems": 1}
GOALS = {"type": "object", "additionalProperties": False, "minProperties": 1,
         "description": "시점별 잔류 탁도 목표(NTU 이하). 예: {\"t30\": 3} 또는 {\"t5\": 6, \"t30\": 3.5}",
         "properties": {"t5": {"type": "number"}, "t30": {"type": "number"}}}
DOMAIN_TOOLS = [
    {"name": "search_literature",
     "description": "한국어 질문을 영어 기술 검색어 3개로 바꿔 두 교과서에서 관련 쪽을 찾는다 (응집 전문 검색). pdf_page는 PDF 파일의 쪽 번호이며 본문에 인쇄된 쪽 번호와 다를 수 있다.",
     "input_schema": {"type": "object", "required": ["question"], "additionalProperties": False,
                      "properties": {"question": {"type": "string"}}}},
    {"name": "jar_recommend",
     "description": ("같은 응집제·지역에서 원수 탁도 ±30% 범위의 Jar Test 중, goals에 적은 시점(t5=5분, t30=30분)의 "
                     "탁도가 모두 그 시점 목표 이하인 최소 실제 투입량 조건. 같은 투입량이면 잔류 탁도가 가장 낮은 pH, 같으면 co_candidates에 "
                     "공동 후보. 보간하지 않는다. 충족 조건이 없으면 recommended는 null. site 생략 시 두 지역 모두 (지역 간 전이는 검증되지 않음)."),
     "input_schema": {"type": "object", "required": ["coagulant", "raw_ntu", "goals"], "additionalProperties": False,
                      "properties": {"coagulant": {"type": "string"}, "raw_ntu": {"type": "number"},
                                     "goals": GOALS, "site": {"type": "string", "enum": ["언양", "굴화"]}}}},
    {"name": "jar_common",
     "description": ("두 지역 모두에서 같은 설계조건(목표 pH·명목 투입량 수준)이 goals를 충족하는지 비교하고, 공통 충족 "
                     "조건 중 최소 투입량 설계조건을 돌려준다. 두 지역 비교를 명시적으로 요청받은 경우에만 쓴다."),
     "input_schema": {"type": "object", "required": ["coagulant", "goals"], "additionalProperties": False,
                      "properties": {"coagulant": {"type": "string"}, "goals": GOALS}}},
    {"name": "jar_pareto",
     "description": "투입량과 선택 시점 최대 잔류 탁도 두 목적의 Pareto 조건 (투입량 순).",
     "input_schema": {"type": "object", "required": ["coagulant", "times"], "additionalProperties": False,
                      "properties": {"coagulant": {"type": "string"}, "times": TIMES,
                                     "site": {"type": "string", "enum": ["언양", "굴화"]}}}},
    {"name": "calculate", "description": "숫자 사칙연산·거듭제곱 식을 계산한다. 예: (33.6-4.1)/33.6*100",
     "input_schema": {"type": "object", "required": ["expression"], "additionalProperties": False,
                      "properties": {"expression": {"type": "string"}}}},
]
TOOLS_BY_VARIANT = {"A": [], "B": GENERIC_TOOLS, "C": GENERIC_TOOLS + DOMAIN_TOOLS}


def _rows(df):
    return df[list(logic.LABELS)].to_dict("records")


class Tools:
    """한 실행(variant) 안의 도구 구현. 호출과 반환은 trace에 모두 남는다."""

    def __init__(self, variant, client, pages, trace, df=None):
        """df: 개발 fixture 검증용 주입. 실행기(run_one)는 항상 None → 허용 원자료 S018만 쓴다."""
        self.variant, self.client, self.trace = variant, client, trace
        self.names = {t["name"] for t in TOOLS_BY_VARIANT[variant]}
        self.pages = pages
        self._search = logic.make_search(pages) if pages and self.names else None
        self.df = df if df is not None else logic.load_jar_tests(CORPUS / ALLOWED["S018"][0]) if self.names else None

    def run(self, name, args):
        if name not in self.names:  # 다른 조건의 도구를 부르면 실행하지 않는다
            return {"error": f"이 조건에서 쓸 수 없는 도구: {name}"}
        try:
            return getattr(self, "t_" + name)(**args)
        except Exception as e:
            return {"error": f"{type(e).__name__}: {e}"}

    def _pages_out(self, hits):
        return [{"source_id": h["source_id"], "pdf_page": h["page"], "text": h["text"]} for h in hits]

    def t_search_text(self, query, k=8):
        return self._pages_out(self._search(query, k=min(int(k), 10)))

    def t_read_csv(self, source_id):
        if source_id not in CSV_IDS:
            return {"error": "허용되지 않은 source_id"}
        return (CORPUS / ALLOWED[source_id][0]).read_text(encoding="utf-8-sig")

    def t_search_literature(self, question):
        r = create(
            self.client, self.trace["transport_errors"], model=SETTINGS["model"], max_tokens=1000, output_config={"effort": SETTINGS["query_effort"]},
            messages=[{"role": "user", "content": "다음 내용을 수처리 영어 교과서에서 찾기 위한 영어 검색어 3개를 "
                       "만들어라. 한 줄에 하나씩, 각각 핵심 기술 용어 5~8개로. 설명 없이 3줄만.\n\n" + question}])
        calls = self.trace["internal_calls"]
        calls.append({**_usage(r), "attempt_id": f"{self.trace.get('run_id')}:q{len(calls) + 1}", "effort": "low"})
        text = "".join(b.text for b in r.content if b.type == "text")
        queries = [q.strip(" -•*0123456789.)") for q in text.splitlines() if q.strip()][:3]
        return {"queries": queries, "pages": self._pages_out(logic.search_all(self._search, queries))}

    def t_jar_recommend(self, coagulant, raw_ntu, goals, site=None):
        rows, best = logic.recommend(self.df, raw_ntu, goals, list(goals), coagulant, site)
        return {"comparable": _rows(rows), "recommended": None if best is None else best[list(logic.LABELS)].to_dict(),
                "co_candidates": _rows(logic.tied(rows, best, goals, list(goals))),
                "tie_rule": logic.TIE_RULE, "band": "원수 탁도 ±30% (검증되지 않은 휴리스틱)"}

    def t_jar_common(self, coagulant, goals):
        rows, key = logic.common(self.df, goals, list(goals), coagulant)
        return {"rows_meeting_in_all_sites": _rows(rows), "recommended_design": key,
                "note": "설계조건 = condition_id의 지역 뒤 부분(목표 pH·명목 투입량). 원수 ±30%는 쓰지 않음"}

    def t_jar_pareto(self, coagulant, times, site=None):
        rows = self.df[(self.df.coag == coagulant) & ((site is None) | (self.df.src == site))].dropna(subset=times)
        return _rows(logic.pareto(rows, times))

    def t_calculate(self, expression):
        return {"result": _calc(expression)}


# ---------- 실행 ----------

def answer_schema(options):
    return {"type": "object", "additionalProperties": False, "required": ["selected_option", "evidence", "sources"],
            "properties": {"selected_option": {"anyOf": [{"type": "string", "enum": list(options)}, {"type": "null"}]},
                           "evidence": {"type": "string"},
                           "sources": {"type": "array", "items": {"type": "string"}}}}


def answer_error(ans, options):
    """answer_schema 전체를 로컬에서 다시 검사한다. 위반 사유 문자열, 통과면 None (null 기권은 통과)."""
    if not isinstance(ans, dict):
        return f"not an object: {type(ans).__name__}"
    keys = {"selected_option", "evidence", "sources"}
    if keys - ans.keys():
        return f"missing keys: {sorted(keys - ans.keys())}"
    if ans.keys() - keys:
        return f"extra keys: {sorted(ans.keys() - keys)}"
    sel = ans["selected_option"]
    if sel is not None and (not isinstance(sel, str) or sel not in options):
        return f"selected_option not in options: {sel!r}"
    if not isinstance(ans["evidence"], str):
        return f"evidence not a string: {type(ans['evidence']).__name__}"
    if not isinstance(ans["sources"], list) or not all(isinstance(s, str) for s in ans["sources"]):
        return "sources not a list of strings"
    return None


def render(q):
    """L02 question_rendering: question_id, title, question, options(원래 순서), instruction. 정답 필드는 넣지 않는다."""
    opts = "\n".join(f"{k}. {v}" for k, v in q["options"].items())
    return f"[{q['question_id']}] {q.get('title', '')}\n{q['question']}\n\n{opts}\n\n{INSTRUCTION}"


def _usage(r):
    return {"model": r.model, "input_tokens": r.usage.input_tokens, "output_tokens": r.usage.output_tokens,
            "message_id": r.id, "request_id": getattr(r, "_request_id", None)}


def cost_usd(calls):
    """호출 목록의 추정 비용. 가격표에 없는 모델이 하나라도 있으면 None (추정하지 않음)."""
    if any(c["model"] not in PRICE_PER_MTOK for c in calls):
        return None
    return round(sum(c["input_tokens"] * PRICE_PER_MTOK[c["model"]][0] + c["output_tokens"]
                     * PRICE_PER_MTOK[c["model"]][1] for c in calls) / 1e6, 6)


# 불러올 때 한 번만 계산: 문항 실행 중에는 corpus/ 밖의 파일을 열지 않는다 (AC10)
CODE_SHA256 = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (HERE / "runner.py", HERE.parent / "logic.py")}


def _app_commit():
    """release.json = GitHub 반영 후 적는 {"commit": ..., "code_sha256": {...}}. 지금 코드와 해시가 같을 때만 그 commit.
    파일이 없거나 코드가 바뀌었으면 None (반영본과 다른 코드로 실행했다는 뜻)."""
    try:
        rel = json.loads((HERE / "release.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return rel.get("commit") if rel.get("code_sha256") == CODE_SHA256 else None


APP_COMMIT = _app_commit()


TOOL_SOURCES = {"read_csv": None, "search_text": None, "search_literature": None,
                "jar_recommend": ["S018"], "jar_common": ["S018"], "jar_pareto": ["S018"], "calculate": []}


def context_sources(tool_calls):
    """모델에게 실제로 돌려준 자료의 source_id (오류 반환은 제외)."""
    out = set()
    for c in tool_calls:
        o = c["output"]
        if isinstance(o, dict) and "error" in o:
            continue
        if c["name"] == "read_csv":
            out.add(c["input"]["source_id"])
        elif c["name"] in ("search_text", "search_literature"):
            out |= {p["source_id"] for p in (o["pages"] if isinstance(o, dict) else o)}
        else:
            out |= set(TOOL_SOURCES[c["name"]])
    return sorted(out)


def _retryable(e):
    """L02 retry_on: rate_limit·timeout·전송 오류·5xx. 인증·요청 오류·모델 출력 문제는 재시도하지 않는다."""
    A = logic.anthropic
    return isinstance(e, A.APIConnectionError) or (isinstance(e, A.APIStatusError)
                                                   and (e.status_code == 429 or e.status_code >= 500))


def create(cl, errors, **kw):
    """API 호출 1회 + 전송 오류일 때만 1회 재시도. 실패한 시도는 errors에 남긴다."""
    for n in range(SETTINGS["transport_retries"] + 1):
        try:
            return cl.messages.create(**kw)
        except Exception as e:
            if not _retryable(e) or n == SETTINGS["transport_retries"]:
                raise
            resp = getattr(e, "response", None)
            wait = float((resp.headers.get("retry-after") if resp is not None else None) or SETTINGS["retry_delay_s"])
            errors.append({"error": f"{type(e).__name__}: {e}", "status": getattr(e, "status_code", None),
                           "waited_s": wait})
            time.sleep(wait)


def client():
    """timeout 120초, SDK 재시도 0. 키는 로그에 남기지 않는다."""
    return logic._client().with_options(timeout=SETTINGS["timeout_s"], max_retries=SETTINGS["sdk_max_retries"])


def run_one(q, variant, cl, pages=None, author=None):
    """문항 1개 × 조건 1개 → 로그 레코드 1개. 매번 새 messages(fresh context)."""
    q = {k: q[k] for k in ("question_id", "title", "question", "options") if k in q}  # 정답 등 나머지 필드는 버린다
    hashes = corpus_hashes()
    rid = str(uuid.uuid4())
    trace = {"run_id": rid, "internal_calls": [], "tool_calls": [], "transport_errors": []}
    tools = Tools(variant, cl, pages if variant != "A" else None, trace)
    prompt = render(q)
    messages = [{"role": "user", "content": prompt}]
    rec = {"run_id": rid, "timestamp": datetime.now(timezone.utc).isoformat(), "variant": variant,
           "question_id": q["question_id"], "author": author, "model_id": SETTINGS["model"], "settings": SETTINGS,
           "app_commit": APP_COMMIT, "c02_baseline_commit": C02_BASELINE_COMMIT, "code_sha256": CODE_SHA256,
           "config_hash": hashlib.sha256(json.dumps(SETTINGS, sort_keys=True).encode()).hexdigest(),
           "prompt_hash": hashlib.sha256(prompt.encode()).hexdigest(), "corpus_hash": corpus_hash(hashes),
           "tools_offered": [t["name"] for t in TOOLS_BY_VARIANT[variant]], "attempts": [],
           "actual_generation_settings": None, "attempt_id": None, "stop_details": None,
           "response": None, "selected_option": None, "failure_reason": None, "format_failure": False}
    t0 = time.time()
    try:
        for _ in range(SETTINGS["max_tool_rounds"]):
            kw = dict(model=SETTINGS["model"], max_tokens=SETTINGS["max_tokens"], system=SYSTEM, messages=messages,
                      output_config={"effort": SETTINGS["effort"],
                                     "format": {"type": "json_schema", "schema": answer_schema(q["options"])}})
            if TOOLS_BY_VARIANT[variant]:
                kw["tools"] = TOOLS_BY_VARIANT[variant]
            if rec["actual_generation_settings"] is None:  # 실제로 보낸 생성 설정 (messages 제외)
                rec["actual_generation_settings"] = {
                    "model": kw["model"], "max_tokens": kw["max_tokens"], "effort": kw["output_config"]["effort"],
                    "format": kw["output_config"]["format"]["type"], "tools": [t["name"] for t in kw.get("tools", [])],
                    "system_sha256": hashlib.sha256(kw["system"].encode()).hexdigest(),
                    "temperature": None, "top_p": None, "seed": None, "fallbacks": None,
                    "timeout": str(getattr(cl, "timeout", None)), "sdk_max_retries": getattr(cl, "max_retries", None),
                    "transport_retries": SETTINGS["transport_retries"]}
            r = create(cl, trace["transport_errors"], **kw)
            rec["attempts"].append({**_usage(r), "attempt_id": f"{rid}:a{len(rec['attempts']) + 1}",
                                    "stop_reason": r.stop_reason})
            rec["attempt_id"] = rec["attempts"][-1]["attempt_id"]  # 최종 답을 낸 호출
            if r.stop_reason != "tool_use":
                break
            messages.append({"role": "assistant", "content": r.content})
            results = []
            for b in r.content:
                if b.type == "tool_use":
                    out = tools.run(b.name, b.input)
                    trace["tool_calls"].append({"name": b.name, "input": b.input, "output": out})
                    results.append({"type": "tool_result", "tool_use_id": b.id,
                                    "content": out if isinstance(out, str) else json.dumps(out, ensure_ascii=False, default=str)})
            messages.append({"role": "user", "content": results})
        else:
            raise RuntimeError("도구 호출 횟수 한도 초과")
        text = "".join(b.text for b in r.content if b.type == "text")
        rec["response"] = text
        if r.stop_reason == "refusal":
            rec["failure_reason"] = "refusal"
            sd = getattr(r, "stop_details", None)
            rec["stop_details"] = {"category": getattr(sd, "category", None),
                                   "explanation": getattr(sd, "explanation", None)} if sd else None
        else:
            # 형식 오류는 재호출하지 않고 실패로 기록한다 (L02 retry_policy). 원문은 rec["response"]에 보존.
            if r.stop_reason not in ("end_turn", "stop_sequence"):
                err = f"abnormal stop_reason: {r.stop_reason}"
            else:
                try:
                    err = answer_error(json.loads(text), q["options"])
                except ValueError as e:
                    err = f"invalid JSON: {e}"
            if err:
                rec["format_failure"], rec["failure_reason"] = True, f"format_failure: {err}"
            else:
                rec["selected_option"] = json.loads(text)["selected_option"]
    except Exception as e:
        rec["failure_reason"] = f"{type(e).__name__}: {e}"
    rec["latency_s"] = round(time.time() - t0, 2)
    served = {a["model"] for a in rec["attempts"] + trace["internal_calls"]}
    rec["served_models"] = sorted(served)
    if served - {SETTINGS["model"]} and not rec["failure_reason"]:  # 다른 모델이 답했으면 실패로 기록
        rec["failure_reason"] = f"served model differs: {sorted(served)}"
    rec.update(tool_calls=trace["tool_calls"], internal_model_calls=trace["internal_calls"],
               transport_errors=trace["transport_errors"], retries=len(trace["transport_errors"]),
               retrieved_pages=sorted({(p["source_id"], p["pdf_page"]) for c in trace["tool_calls"]
                                       for p in (c["output"].get("pages", []) if isinstance(c["output"], dict)
                                                 else c["output"] if isinstance(c["output"], list) else [])
                                       if isinstance(p, dict) and "pdf_page" in p}),
               context_source_ids=context_sources(trace["tool_calls"]),
               model_version=rec["served_models"],  # API는 스냅샷·버전 필드를 주지 않아 실제 응답 모델 ID를 기록
               input_tokens=sum(a["input_tokens"] for a in rec["attempts"] + trace["internal_calls"]),
               output_tokens=sum(a["output_tokens"] for a in rec["attempts"] + trace["internal_calls"]),
               cost=cost_usd(rec["attempts"] + trace["internal_calls"]), cost_basis="USD; PRICE_PER_MTOK 추정")
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", required=True, choices="ABC")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--question", type=Path, help="평가 담당자가 넘긴 문항 1개 JSON")
    g.add_argument("--dev", help="dev_questions.jsonl의 question_id")
    ap.add_argument("--author", default=getpass.getuser(), help="실행자 (로그용)")
    a = ap.parse_args(argv)
    if a.question:
        q = json.loads(a.question.read_text(encoding="utf-8"))
    else:
        q = next(json.loads(l) for l in DEV_QUESTIONS.read_text(encoding="utf-8").splitlines()
                 if l.strip() and json.loads(l)["question_id"] == a.dev)
    rec = run_one(q, a.variant, client(), load_pages() if a.variant != "A" else None, author=a.author)
    OUT.mkdir(exist_ok=True)
    # 개발 실행과 평가 실행 로그를 섞지 않는다: 제출물 responses.jsonl에는 --question 실행만 들어간다
    with open(OUT / ("dev_responses.jsonl" if a.dev else "responses.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
    print(rec["variant"], rec["question_id"], rec["selected_option"], rec["failure_reason"] or "ok")


if __name__ == "__main__":
    main()
