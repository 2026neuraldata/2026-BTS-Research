"""데이터 로딩, 추천 규칙, 문헌 검색, Claude 호출. UI는 app.py."""
import functools
import gzip
import hashlib
import itertools
import json
import re
import unicodedata
from pathlib import Path

import anthropic
import pandas as pd

HERE = Path(__file__).parent
DATA = HERE / "data"
JAR = DATA / "jar_conditions.csv"  # D02 인계본 (GitHub deliverables/D/D02)
JAR_SHA256 = "557c98b75443bb493de8d3d70150bb0a10aa14d35f42e2957264078f3d7d3648"  # docs/DATA_CONTRACT.md 11/27 기준
PAGES = HERE / "literature_pages.json.gz"  # data/*.pdf 쪽별 본문. PDF가 바뀌면 자동으로 다시 만든다.
MODEL = "claude-opus-5-5"
# shortcut: "비교 가능한 실험" = 원수 탁도 ±30% (디자인 그대로). 실험이 늘면 출처·수온 등으로 좁힐 것.
BAND = 0.3

COLS = {"condition_id": "cid", "site": "src", "experiment_date": "date", "initial_ntu": "ntu", "coagulant": "coag",
        "dose_actual_mg_L": "dose", "target_ph": "ph", "measured_ph": "ph_adj", "ntu_5min": "t5",
        "ntu_30min": "t30", "observation_note": "note", "qc_flag": "qc"}
LABELS = {"cid": "조건 ID", "src": "출처", "date": "실험일", "ntu": "원수 NTU", "dose": "주입량 mg/L",
          "ph": "목표 pH", "ph_adj": "조정 후 pH", "t5": "5분 NTU", "t30": "30분 NTU", "note": "특이사항",
          "qc": "QC"}


def jar_hash(path=JAR):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_jar_tests(path=JAR):
    """D02 jar_conditions.csv → 조건 1개 = 1행. dose는 실제 투입량을 반올림 없이 쓴다 (명목 dose 사용 금지).
    qc_flag 행도 자동 제외하지 않는다 (DATA_CONTRACT). 실험일 공란은 미기록이며 채우지 않는다."""
    df = pd.read_csv(path, encoding="utf-8-sig")[list(COLS)].rename(columns=COLS)
    df["coag"] = df["coag"].str.strip()
    df["src"] = df["src"].replace({"Eonyang": "언양", "Gulhwa": "굴화"})  # 한국어 화면·질문용 표시명
    df[["date", "note"]] = df[["date", "note"]].fillna("")
    return df


def meets(rows, goal, times):
    """모든 시점에서 탁도가 목표 이하인지, 행별 True/False. goal은 숫자(times 모두 같은 목표)
    또는 시점별 목표 dict(예: {"t5": 5, "t30": 3}; 이때 times = list(goal))."""
    lim = goal if isinstance(goal, dict) else dict.fromkeys(times, goal)
    return (rows[list(lim)] <= pd.Series(lim)).all(axis=1)


def pareto(rows, times):
    """투입량과 선택 시점 최대 잔류 탁도가 둘 다 더 나은 다른 조건이 없는 행 (투입량 순)."""
    worst = rows[times].max(axis=1)
    keep = [i for i in rows.index if not ((rows.dose <= rows.dose[i]) & (worst <= worst[i])
                                          & ((rows.dose < rows.dose[i]) | (worst < worst[i]))).any()]
    return rows.loc[keep].sort_values(["dose", "cid"])


def common(df, goal, times, coag):
    """명시적으로 요청한 경우만: 모든 지역에서 같은 설계조건(목표 pH·명목 dose 수준, condition_id의 지역 뒤 부분)이
    목표를 충족하는 조건 중 최소 투입량. 원수 ±30%는 쓰지 않는다 (지역마다 자기 원수에서 한 실험).
    → (공통 충족 설계조건의 행들, 추천 설계조건 키 또는 None). 동률은 투입량 → 두 지역 중 큰 잔류 탁도 → 키 순."""
    rows = df[df.coag == coag].dropna(subset=times)
    rows = rows.assign(_key=rows.cid.str.split("_", n=1).str[1], _ok=meets(rows, goal, times))
    g = rows.groupby("_key")
    good = g._ok.all() & (g.src.nunique() == df.src.nunique())
    both = rows[rows._key.map(good)].sort_values(["dose", "cid"])
    if both.empty or df.src.nunique() < 2:
        return both.drop(columns=["_ok"]), None
    k = both.assign(_worst=both[times].max(axis=1)).groupby("_key").agg(
        dose=("dose", "max"), worst=("_worst", "max"))
    best = k.reset_index().sort_values(["dose", "worst", "_key"]).iloc[0]["_key"]
    return both.drop(columns=["_ok"]), best


TIE_RULE = ("같은 주입량이면 선택 시점 잔류 탁도(여러 시점이면 그중 큰 값)가 가장 낮았던 pH가 관측된 우선 검토값, "
            "잔류 탁도도 같으면 공동 후보 (각 조합 1회 측정)")


def recommend(df, raw, goal, times, coag, site=None):
    """같은 응집제·지역에서 원수 ±30% 범위로 한 실험 중, times 모든 시점 탁도가 goal(숫자 또는 시점별 dict) 이하인 최소 주입량 행.
    동률은 TIE_RULE (공동 후보 전체는 tied). 관측값 사이 보간은 하지 않는다.
    site=None은 두 지역 모두(교차 지역: 지역 간 전이 미검증). (비교 실험, 추천 행), 충족 없으면 추천 행은 None."""
    rows = df[(df.coag == coag) & ((df.ntu - raw).abs() <= raw * BAND)
              & (site is None or df.src == site)].dropna(subset=times)
    rows = rows.sort_values(["dose", "ph"])
    hit = rows[meets(rows, goal, times)]
    hit = hit.assign(_worst=hit[times].max(axis=1)).sort_values(["dose", "_worst", "cid"])  # cid: 공동 후보 중 표시 순서 고정
    return rows, (hit.iloc[0].drop("_worst") if len(hit) else None)


def tied(rows, best, goal, times):
    """best와 투입량·잔류 탁도(선택 시점 중 큰 값)가 같은 충족 조건 = 공동 후보(best 포함). 1회 측정이라 가르지 않는다."""
    if best is None:
        return rows.iloc[:0]
    hit = rows[meets(rows, goal, times)]
    return hit[(hit.dose == best.dose) & (hit[times].max(axis=1) == best[times].max())].sort_values("cid")


# 응집제 1 kg(주입량 기준 제품)당 탄소. PAC는 mainext Table 2. FeCl3·Alum은 INCOPA 평균 0.106 kgCO2eq/mol 금속을
# 무수물 몰질량으로 환산 — shortcut: 응집제 전체 평균이라 제조법별 차이(0.013–0.219)는 못 본다. 공급사 LCA가 있으면 교체.
CO2_PER_KG = {"FeCl3": 0.106 / 0.16220, "Alum": 0.106 * 2 / 0.34215, "PAC": 1.48}
CO2_PER_KWH = 0.4541  # 2024 국가 전력배출계수, 소비단 tCO2eq/MWh


def savings(cur, rec, flow, coag):
    """현재 → 추천 주입량(mg/L)으로 바꿀 때 하루 절감량. flow는 m³/일. mg/L × m³ = g."""
    kg = (cur - rec) * flow / 1000
    co2 = kg * CO2_PER_KG[coag]
    return {"kg": kg, "co2": co2, "kwh": co2 / CO2_PER_KWH}


# ---------- 문헌 ----------

def _pdf_signature():
    return [[p.name, p.stat().st_size] for p in sorted(DATA.glob("*.pdf"))]


def load_pages():
    """PDF 쪽별 본문. 처음 한 번만 PDF를 읽고(몇 분) 이후엔 캐시 파일을 쓴다."""
    if PAGES.exists():
        with gzip.open(PAGES, "rt", encoding="utf-8") as f:
            cached = json.load(f)
        if cached["sig"] == _pdf_signature():
            return cached["pages"]
    from pypdf import PdfReader

    pages = []
    for pdf in sorted(DATA.glob("*.pdf")):
        title = pdf.stem.split(" (")[0]
        for i, page in enumerate(PdfReader(pdf).pages, 1):
            try:
                text = page.extract_text() or ""
            except Exception:  # 깨진 쪽 하나 때문에 색인 전체를 잃지 않게
                text = ""
            pages.append({"title": title, "page": i, "text": text})
    with gzip.open(PAGES, "wt", encoding="utf-8") as f:
        json.dump({"sig": _pdf_signature(), "pages": pages}, f)
    return pages


def make_search(pages):
    """영어 검색어 → 관련 쪽 상위 k개 (TF-IDF). 교과서가 영어라 질문은 english_query로 먼저 바꾼다."""
    from sklearn.feature_extraction.text import TfidfVectorizer

    vec = TfidfVectorizer(stop_words="english", sublinear_tf=True, ngram_range=(1, 2), min_df=2, max_df=0.5)
    m = vec.fit_transform(p["text"] for p in pages)

    def search(query, k=8):
        scores = (m @ vec.transform([query]).T).toarray().ravel()
        return [pages[i] for i in scores.argsort()[::-1][:k] if scores[i] > 0]

    return search


# ---------- Claude ----------

SYSTEM = ("너는 정수장 응집공정 운영자를 돕는 수처리 엔지니어다. 주어진 문헌 발췌와 실험 데이터만 근거로 "
          "한국어로 간결하게 답한다. 발췌에 없는 수치나 사실은 만들지 않고, 근거가 부족하면 부족하다고 말한다. "
          "운영자에게 보이는 글에서는 '발췌' 대신 '문헌'이라고 쓰고, 근거가 된 문장 뒤에 [발췌 번호]를 붙인다.")
QA_SCHEMA ={"type": "object", "additionalProperties": False, "required": ["answer", "sources"],
             "properties": {"answer": {"type": "string"},
                            "sources": {"type": "array", "items": {"type": "integer"}}}}


def _client():
    env = HERE / ".env"  # .env 형식이 "API key: sk-ant-..." 라서 키 모양만 찾아 쓴다
    m = re.search(r"sk-ant-[\w-]+", env.read_text(encoding="utf-8")) if env.exists() else None
    return anthropic.Anthropic(api_key=m.group(0) if m else None, timeout=120, max_retries=1)


def _ask(prompt, schema=None, effort="medium"):
    config = {"effort": effort}
    if schema:
        config["format"] = {"type": "json_schema", "schema": schema}
    r = _client().beta.messages.create(
        model=MODEL, max_tokens=16000, system=SYSTEM, output_config=config,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",  # 거절되면 서버가 다른 모델로 다시 시도
        messages=[{"role": "user", "content": prompt}],
    )
    if r.stop_reason == "refusal":
        raise RuntimeError("모델이 답변을 거절했습니다")
    text = "".join(b.text for b in r.content if b.type == "text")
    return json.loads(text) if schema else text.strip()


def english_queries(text):
    """한국어 → 짧은 영어 검색어 3개. 키워드가 많으면 TF-IDF 순위가 흐려지고(20개일 때 Davis p.267이 22위),
    검색어 하나는 표현에 따라 들쭉날쭉해서(같은 질문에 6위/19위) 표현을 달리한 3개를 함께 쓴다."""
    lines = _ask("다음 내용을 수처리 영어 교과서에서 찾기 위한 영어 검색어 3개를 만들어라. 한 줄에 하나씩, "
                 "각각 핵심 기술 용어 5~8개로, 교과서에 나올 법한 서로 다른 표현을 써라. 설명 없이 3줄만 써라.\n\n"
                 + text, effort="low").splitlines()
    return [q for q in (re.sub(r"^\s*(\d+[.)]|[-•*])\s*", "", line).strip() for line in lines) if q][:3]


def search_all(search, queries, k=10):
    """검색어별 결과를 번갈아 섞어 중복 없이 k쪽. 앞에 둔 검색어의 상위 쪽이 먼저 들어간다."""
    seen, out = set(), []
    for group in itertools.zip_longest(*(search(q) for q in queries)):
        for h in group:
            if h and (h["title"], h["page"]) not in seen:
                seen.add((h["title"], h["page"]))
                out.append(h)
    return out[:k]


def _excerpts(hits):
    return "\n\n".join(f"[{i}] {h['title']} — PDF p.{h['page']}\n{h['text']}" for i, h in enumerate(hits, 1))


def _cited(hits, nums):
    """모델이 고른 발췌 번호 → 해당 쪽. 번호(n)를 남겨 답변 속 [n] 표기와 출처 목록을 맞춘다."""
    return [dict(hits[n - 1], n=n) for n in dict.fromkeys(nums) if 1 <= n <= len(hits)]


COAG_EN = {"FeCl3": "ferric chloride ferric salts", "PAC": "polyaluminum chloride PACl", "Alum": "alum aluminum sulfate"}


# ---------- 문헌 근거 등급 (C03 9–11) ----------
# 모델은 발췌 원문을 그대로 옮긴 인용문과 함께 항목만 뽑는다. 인용 대조와 등급(직접값·추정·참고 사례·추천 불가)은 코드가 정한다.
BAND_NOTE = "원수 탁도 ±30%는 검증되지 않은 휴리스틱(디자인 기준)"
QUOTE_MAX = 400  # 인용문이 짧아야 그 안의 숫자들이 한 문장·표 한 줄에서 함께 나왔다고 볼 수 있다
TARGET_KO = {"turbidity": "탁도", "suspended_solids": "SS·TSS", "cod": "COD", "other": "기타 지표"}
GRADE_KO = {"direct": "직접 문헌값", "estimate": "근거 있는 추정", "reference": "참고 사례(조건 불일치)", "excluded": "제외"}
PH_KIND = {"tested_optimum": (0, "직접 시험 최적값"), "effective_range": (1, "응집제 유효 범위")}
COAG_RANK = {"same": 0, "related": 1, "unspecified": 2}
# 원문 응집제 표기 → 응집제. PAC를 Alum보다 먼저 본다 (polyaluminum 안에 alum이 들어 있다)
COAG_NAMES = {"PAC": r"\bpacl?\b|poly-?alumin(i)?um ?chloride|폴리염화알루미늄",
              "FeCl3": r"fecl ?3|ferric ?chloride|염화철|염화제[이2]철",
              "Alum": r"\balum\b|alumin(i)?um ?sulfate|al2 ?\(so4\) ?3|황산알루미늄"}
RELATED = {"FeCl3": r"ferric|iron|\bfe\b|철염", "Alum": r"alumin(i)?um|알루미늄", "PAC": r"alumin(i)?um|알루미늄"}

NUM, INT, STR = {"type": "number"}, {"type": "integer"}, {"type": "string"}
OPT_NUM, OPT_INT = {"anyOf": [NUM, {"type": "null"}]}, {"anyOf": [INT, {"type": "null"}]}


def _obj(**props):
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


PH_TARGET = {"turbidity": "탁도", "general": "응집 전반", "color_nom": "색도·NOM", "other": "기타"}
PH_ITEM = _obj(source=INT, quote=STR, ph_low=NUM, ph_high=NUM, coagulant=STR,
               kind={"type": "string", "enum": ["tested_optimum", "effective_range", "fixed_condition", "other"]},
               target={"type": "string", "enum": list(PH_TARGET)})
DOSE_ITEM = _obj(source=INT, quote=STR, coagulant=STR, dose_low=NUM, dose_high=OPT_NUM, unit=STR,
                 raw_ntu_low=OPT_NUM, raw_ntu_high=OPT_NUM, raw_source=OPT_INT, raw_quote=STR,
                 target={"type": "string", "enum": list(TARGET_KO)}, outcome=STR, matrix=STR, ph=OPT_NUM)
LIT_SCHEMA = _obj(reason=STR, ph_items={"type": "array", "items": PH_ITEM},
                  dose_items={"type": "array", "items": DOSE_ITEM})


@functools.cache
def lit_meta():
    """사람이 원문을 확인한 문헌 (literature_sources.json): 제목(data/ 파일명의 ' (' 앞) → 서지·인쇄 쪽·투입량 사용 제한."""
    p = HERE / "literature_sources.json"
    if not p.exists():
        return {}
    return {s["data_file"].rsplit(".", 1)[0].split(" (")[0]: s
            for s in json.loads(p.read_text(encoding="utf-8"))["sources"] if s.get("data_file")}


def page_label(h):
    """문헌 쪽 표시. 원문을 확인해 인쇄 쪽을 아는 문헌만 인쇄 쪽을 함께 쓴다 (PDF 쪽과 다르다)."""
    m = lit_meta().get(h["title"])
    return f"p.{h['page'] + m['printed_offset']} (PDF p.{h['page']}) · DOI {m['doi']}" if m else f"PDF p.{h['page']}"


def span(lo, hi=None, unit=""):
    return "미보고" if lo is None else f"{lo:g}" + ("" if hi in (None, lo) else f"–{hi:g}") + unit


def _flat(s):
    """인용 대조용: 유니코드 정규화, 줄 끝 하이픈 잇기(coag-↵ulant), 대시 통일, 천 단위 쉼표·공백 제거."""
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"(?<=[A-Za-z])-\s*\n\s*(?=[a-z])", "", s)
    s = re.sub(r"[‐-―−]", "-", s)
    s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", s)
    return re.sub(r"\s+", "", s)


def _nums(s):
    s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", unicodedata.normalize("NFKC", s))
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", s)]


def _quoted(hits, n, quote, values):
    """발췌 n의 원문에 인용문이 그대로 있고 values의 숫자가 모두 그 인용문 안에 있는지.
    같은 쪽 어딘가에 숫자가 있는 것만으로는 부족하다 (서로 무관한 숫자를 짝지을 수 있다)."""
    if not (isinstance(n, int) and 1 <= n <= len(hits)) or not quote.strip() or len(quote) > QUOTE_MAX:
        return False
    if _flat(quote) not in _flat(hits[n - 1]["text"]):
        return False
    have = _nums(quote)
    return all(any(abs(v - h) < 1e-9 for h in have) for v in values if v is not None)


def _coag(name, coag):
    """원문 응집제 표기가 지금 응집제와 같은지: same / related(같은 계열, 예: ferric salts) / unspecified / other."""
    s = (name or "").strip().lower()
    for k, pat in COAG_NAMES.items():
        if re.search(pat, s):
            return "same" if k == coag else "other"
    if coag in RELATED and re.search(RELATED[coag], s):
        return "related"
    return "unspecified" if s in ("", "unspecified", "general", "coagulant", "coagulants") else "other"


def _unit_ok(unit):
    """제품 질량 기준 mg/L(=ppm)만 우리 투입량과 비교한다. mg Fe/L·as Al·Al2O3·mmol/L·meq/L는 질량 기준이 다르다."""
    u = unit.lower().replace(" ", "")
    return u.startswith(("mg/l", "ppm")) and not re.search(r"as(fe|al)(?![a-z0-9(])|al2o3|mmol|meq", u)


def grade_dose(d, coag, raw, hits):
    """문헌 주입량 1건 → grade(direct/estimate/reference/excluded)·reasons·line(응집제 형태·단위·원수·목표·쪽수)."""
    d, n = dict(d), d["source"]
    for a, b in (("dose_low", "dose_high"), ("raw_ntu_low", "raw_ntu_high")):
        if d[a] is not None and d[b] is not None and d[b] < d[a]:
            d[a], d[b] = d[b], d[a]
    if not _quoted(hits, n, d["quote"], [d["dose_low"], d["dose_high"]]):
        return {**d, "grade": "excluded", "reasons": ["인용문·주입량을 발췌 원문에서 확인하지 못함"], "line": ""}
    if _coag(d["coagulant"], coag) != "same":
        return {**d, "grade": "excluded", "reasons": [f"다른 응집제({d['coagulant']})"], "line": ""}
    h, rn, reasons = hits[n - 1], d["raw_source"] or n, []
    # 원수 탁도도 같은 문헌의 인용문 안에 있어야 한다 (다른 쪽 숫자와 짝짓지 않게)
    raw_failed = d["raw_ntu_low"] is not None and not (
        isinstance(rn, int) and 1 <= rn <= len(hits) and hits[rn - 1]["title"] == h["title"]
        and _quoted(hits, rn, d["raw_quote"] or d["quote"], [d["raw_ntu_low"], d["raw_ntu_high"]]))
    if raw_failed:
        d.update(raw_ntu_low=None, raw_ntu_high=None)
    if d["raw_ntu_low"] is None:
        d["raw_source"] = None
    lo = d["raw_ntu_low"]
    hi = d["raw_ntu_high"] if d["raw_ntu_high"] is not None else lo
    if not _unit_ok(d["unit"]):
        reasons.append(f"단위·질량 기준이 다름({d['unit']})")
    if d["target"] != "turbidity":
        reasons.append(f"탁도가 아닌 {TARGET_KO[d['target']]} 기준")
    if lo is None:
        reasons.append("원수 탁도를 같은 문헌의 인용에서 확인하지 못함" if raw_failed else "원수 탁도 미보고(원수 조건 대조 불가)")
    elif hi < raw * (1 - BAND) or lo > raw * (1 + BAND):
        reasons.append(f"원수 {span(lo, hi, ' NTU')}가 현재 {raw:g} NTU의 ±30% 밖")
    meta = lit_meta().get(h["title"])
    if meta and meta.get("dose_use") == "reference_only":
        reasons.append(f"원문 확인: {meta['dose_why']}")
    point = d["dose_high"] in (None, d["dose_low"]) and hi == lo
    line = (f"[{n}] {d['coagulant']} {span(d['dose_low'], d['dose_high'])} {d['unit']} · 원수 {span(lo, hi, ' NTU')} · "
            f"{TARGET_KO[d['target']]} 기준({d['outcome'] or '결과 미기재'}) · {d['matrix'] or '원수 종류 미기재'} · "
            f"시험 pH {span(d['ph'])} · {page_label(h)}")
    return {**d, "grade": "reference" if reasons else "direct" if point else "estimate", "reasons": reasons, "line": line}


def lit_dose(doses, raw):
    """등급 매긴 문헌 주입량 → 직접값(원수가 가장 가까운 것) > 근거 있는 추정(적용 범위가 가장 좁은 것) > 추천 불가.
    점 사이 보간·범위 밖 외삽은 하지 않는다: 점마다 pH·평가조건이 같은지 확인할 수 없어서 (DATA_CONTRACT, C02)."""
    direct = [d for d in doses if d["grade"] == "direct"]
    if direct:
        d = min(direct, key=lambda d: (abs(d["raw_ntu_low"] - raw), d["source"]))
        return dict(dose=d["dose_low"], dose_range=None, dose_grade=GRADE_KO["direct"],
                    dose_note=f"문헌값 (원수 {d['raw_ntu_low']:g} NTU) [{d['source']}] · 질량 기준: 문헌 {d['coagulant']}, "
                              f"우리 D02는 수화물·무수물 기준 미확인 · {BAND_NOTE}")
    est = [d for d in doses if d["grade"] == "estimate"]
    if est:
        width = lambda d: (d["raw_ntu_high"] if d["raw_ntu_high"] is not None else d["raw_ntu_low"]) - d["raw_ntu_low"]
        d = min(est, key=lambda d: (width(d), d["source"]))
        lo, hi = d["dose_low"], d["dose_high"] if d["dose_high"] is not None else d["dose_low"]
        return dict(dose=None, dose_range=(lo, hi), dose_grade=GRADE_KO["estimate"],
                    dose_note=f"적용 범위: 문헌 원수 {span(d['raw_ntu_low'], d['raw_ntu_high'], ' NTU')} [{d['source']}] · "
                              f"가정: 원수 성상과 질량 기준(문헌 {d['coagulant']})이 우리와 같음 · "
                              f"불확실성: 문헌 범위 {span(lo, hi, ' mg/L')}, 우리 Jar Test로 확인하지 않음 · {BAND_NOTE}")
    refs = [d for d in doses if d["grade"] == "reference"]
    why = "; ".join(dict.fromkeys(r for d in refs for r in d["reasons"]))
    return dict(dose=None, dose_range=None, dose_grade="추천 불가",
                dose_note=(f"직접값·추정 없음 — 참고 사례 {len(refs)}건 모두 조건 불일치: {why}"
                           + (f" · {BAND_NOTE}" if "±30%" in why else "")) if refs
                else "문헌 발췌에서 이 응집제의 주입량 근거를 찾지 못함")


def grade_ph(items, coag, hits):
    """문헌 pH (팀 결정 2026-11-29). 원문 확인 기록에서 비교 가능하다고 한 직접 시험(ph_use='comparable_direct')이 있으면
    그 값을 쓰고, 그런 시험끼리 겹치지 않을 때만 충돌 경고. 없으면 응집제 유효 범위를 '참고 범위'로 범위까지만 제시.
    비교 불가·원문 미확인 직접 시험과 고정 시험 pH(예: 보정을 피하려고 7.5로 고정)는 근거 보기에만 보인다."""
    graded = []
    for p in items:
        p, n, rel, kind = dict(p), p["source"], _coag(p["coagulant"], coag), PH_KIND.get(p["kind"])
        p["ph_low"], p["ph_high"] = sorted((p["ph_low"], p["ph_high"]))
        ok = _quoted(hits, n, p["quote"], [p["ph_low"], p["ph_high"]])
        meta = lit_meta().get(hits[n - 1]["title"]) if ok else None
        use = ("제외: 인용문·pH를 원문에서 확인하지 못함" if not ok
               else "제외: 고정 시험 pH(최적 근거 아님)" if p["kind"] == "fixed_condition"
               else "제외: 응집 pH 근거 아님" if kind is None
               else f"제외: 다른 응집제({p['coagulant']})" if rel == "other"
               else f"제외: {PH_TARGET[p['target']]} 대상 pH(탁도 응집 근거 아님)" if p["target"] not in ("turbidity", "general")
               else "참고 범위" if p["kind"] == "effective_range"
               else "비교 가능한 직접 시험" if meta and meta.get("ph_use") == "comparable_direct"
               else "참고만: " + (meta.get("ph_why") if meta and meta.get("ph_why") else "원문 확인 전이라 비교 가능성 미확인"))
        label = (kind[1] + {"related": " (같은 계열 응집제)", "unspecified": " (응집제 미특정)"}.get(rel, "") if kind
                 else {"fixed_condition": "고정 시험", "other": "기타 서술"}[p["kind"]])
        where = page_label(hits[n - 1]) if isinstance(n, int) and 1 <= n <= len(hits) else "쪽 없음"
        p.update(use=use, label=label, rel=rel,
                 line=f"[{n}] {label} pH {span(p['ph_low'], p['ph_high'])} · {p['coagulant']} · {where} — {use}")
        graded.append(p)
    cite = lambda ps: ", ".join(f"pH {span(p['ph_low'], p['ph_high'])} [{p['source']}]" for p in ps)
    texts = lambda ps: " · ".join(dict.fromkeys(span(p["ph_low"], p["ph_high"]) for p in ps))
    direct = [p for p in graded if p["use"] == "비교 가능한 직접 시험"]
    ranges = [p for p in graded if p["use"] == "참고 범위"]
    aside = [p for p in graded if p["use"].startswith("참고만")]
    more = f" · 직접 시험 {cite(aside)}는 비교 불가·미확인이라 근거 보기에만" if aside else ""
    out = dict(ph_items=graded, ph_warn=None)
    if direct:
        lo, hi = max(p["ph_low"] for p in direct), min(p["ph_high"] for p in direct)
        agree = lo <= hi
        return {**out, "ph_text": span(lo, hi) if agree else texts(direct), "ph_grade": "비교 가능한 직접 시험",
                "ph_note": cite(direct), "ph_warn": None if agree else f"비교 가능한 직접 시험 결과가 서로 다릅니다: {cite(direct)}"}
    if ranges:
        top = min(COAG_RANK[p["rel"]] for p in ranges)
        best = [p for p in ranges if COAG_RANK[p["rel"]] == top]
        return {**out, "ph_text": texts(best), "ph_grade": "참고 범위",
                "ph_note": f"{best[0]['label']} {cite(best)} · 비교 가능한 직접 시험이 없어 범위까지만 제시" + more}
    return {**out, "ph_text": None, "ph_grade": None, "ph_note": "문헌에 이 응집제의 pH 근거 없음" + more}


def evidence_lines(lit):
    """화면·기록용 문헌 근거 목록: 주입량은 등급과 이유, pH는 근거 사용 여부. 뺀 주입량은 개수만."""
    out = [f"- **{GRADE_KO[d['grade']]}** {d['line']}" + (f" — {'; '.join(d['reasons'])}" if d["reasons"] else "")
           for d in lit["doses"] if d["grade"] != "excluded"]
    out += [f"- **pH 근거** {p['line']}" for p in lit["ph_items"]]
    gone = sum(d["grade"] == "excluded" for d in lit["doses"])
    return "\n".join(out + ([f"- 다른 응집제이거나 인용을 확인하지 못해 뺀 주입량 {gone}건"] if gone else []))


def assess_lit(hits, cond, coag, rows, raw):
    """문헌 발췌(hits) → 등급 매긴 pH·주입량 근거. 근거가 부족하면 예외가 아니라 '추천 불가'와 그 이유를 돌려준다."""
    table = rows[list(LABELS)].rename(columns=LABELS).to_csv(index=False) if len(rows) else "(없음)"
    out = _ask(f"[운영 조건]\n{cond}\n\n[비교 가능한 Jar Test 결과]\n{table}\n[문헌 발췌]\n{_excerpts(hits)}\n\n"
               f"문헌 발췌에서 {coag}의 pH 근거와 주입량 근거를 따로 뽑아라. 운영 조건·Jar Test 표의 숫자는 문헌 근거가 "
               "아니니 넣지 마라. quote와 raw_quote는 발췌 원문을 고치지 말고 그대로 옮긴 짧은 문장이나 표 한 줄(300자 "
               "이내)이고, 그 항목의 숫자가 모두 그 안에 있어야 한다. "
               "ph_items: 응집 pH를 말하는 곳마다 하나. kind는 tested_optimum(여러 pH를 시험해 최적을 찾음), "
               "effective_range(응집제의 유효·권장 pH 범위), fixed_condition(시험을 한 pH로 고정했을 뿐 최적을 찾지 않음), "
               "other 중 하나. 값이 하나면 ph_low=ph_high. coagulant는 원문 표기 그대로, 응집제를 특정하지 않으면 unspecified. "
               "target은 그 pH가 무엇을 위한 것인지: turbidity(탁도·SS 제거), general(응집 전반), color_nom(색도·NOM·TOC 제거), other. "
               f"dose_items: {coag} 주입량이 적힌 곳마다 하나. coagulant는 원문 표기 그대로(수화물이면 예: FeCl3·6H2O), "
               "unit은 원문 단위(mg/L, mg Fe/L 등). 값이 범위면 dose_low~dose_high, 하나면 dose_high=null. "
               "raw_ntu_low·raw_ntu_high는 그 실험 원수의 탁도(NTU)가 원문에 있을 때만 적고 그 근거를 raw_quote에 옮기고 "
               "raw_source에 발췌 번호를 적어라(주입량과 같은 인용문이면 raw_quote는 빈 문자열, raw_source=source). "
               "원수 탁도가 없으면 null과 빈 문자열. target은 그 주입량을 정한 지표(turbidity, suspended_solids, cod, "
               "other), outcome은 그 결과(예: 탁도 99% 제거), matrix는 원수 종류, ph는 그 주입량을 시험한 pH(없으면 null). "
               "reason: 2~3문장. 어떤 문헌 근거로 pH와 주입량을 판단했는지, 실험 결과와 다르면 그 차이, "
               "근거가 부족하면 무엇이 부족한지 [발췌 번호]와 함께.", LIT_SCHEMA)
    ph = grade_ph(out["ph_items"], coag, hits)
    doses = [grade_dose(d, coag, raw, hits) for d in out["dose_items"]]
    used = [d for d in doses if d["grade"] != "excluded"]
    nums = ([d["source"] for d in used] + [d["raw_source"] for d in used if d["raw_source"]]
            + [p["source"] for p in ph["ph_items"] if not p["use"].startswith("제외: 인용")])
    return dict(reason=out["reason"], cited=_cited(hits, nums), doses=doses, **ph, **lit_dose(doses, raw))


def suggest_lit(search, cond, coag, rows, raw):
    """원수 조건 → 문헌 근거 등급 (assess_lit)."""
    # 조건 검색어만 쓰면 강우·수온 같은 말에 묻혀 응집제별 유효 pH 범위 쪽을 놓친다 → 고정 검색어를 맨 앞에 둔다
    en = COAG_EN.get(coag, coag)
    fixed = [f"{en} coagulation effective pH range", f"{en} dosage mg/L turbidity"]
    hits = search_all(search, fixed + english_queries(cond + "\n이 조건에서 응집 최적 pH와 응집제 주입량"))
    return assess_lit(hits, cond, coag, rows, raw)


CITE = re.compile(r"\s*\[[\d\s,~–-]+\]")  # 답변 속 [1], [2, 3] 같은 발췌 번호


def _history(history):
    """최근 3턴 문답. 발췌 번호는 턴마다 새로 매기므로 이전 답의 [n]은 지운다 (이번 발췌 번호와 헷갈리지 않게)."""
    return "".join(f"질문: {q}\n답: {CITE.sub('', a)}\n\n" for q, a in history[-3:])


# 2026-11-13 / 2026.11.13 · 11/13 · 11월 13일. 연도 없는 "5.5"·"1.9"는 pH·탁도 숫자라 날짜로 보지 않는다.
DATE = re.compile(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})|(?<![\d./])()(\d{1,2})/(\d{1,2})(?![\d/])"
                  r"|()(\d{1,2})\s*월\s*(\d{1,2})\s*일")


def missing_dates(question, dates):
    """질문 속 날짜 중 실험일 기록에 없는 것. 연도가 없으면 월·일만 비교한다."""
    have = {d for d in dates if d}
    out = []
    for g in DATE.findall(question):
        y, m, d = next(g[i:i + 3] for i in (0, 3, 6) if g[i + 1])
        if not (1 <= int(m) <= 12 and 1 <= int(d) <= 31):
            continue
        md = f"-{int(m):02d}-{int(d):02d}"
        if not any(h.endswith(md) and (not y or h.startswith(y)) for h in have):
            out.append(f"{y + '-' if y else ''}{int(m)}-{int(d)}")
    return out


def ask_literature(search, df, question, history=()):
    """채팅 답변 → (답변, 인용한 쪽들). 문헌 발췌(RAG)와 Jar Test 전체를 근거로 쓴다.
    history: 이전 (질문, 답변) 쌍. '그럼 PAC는?' 같은 꼬리 질문도 찾도록 검색어를 만들 때 함께 넘긴다."""
    past = _history(history)
    hits = search_all(search, english_queries(f"[앞 대화 — 맥락으로만 참고]\n{past}[찾을 질문]\n{question}"
                                              if past else question))
    cols = {"coag": "응집제", **LABELS}  # 추천과 달리 응집제를 가리지 않고 전체 실험을 본다
    table = df[list(cols)].rename(columns=cols).to_csv(index=False)
    prev = f"[이전 대화]\n{past}" if past else ""
    gone = missing_dates(question, df.date)
    gone = (f"[날짜 확인] 질문의 날짜 {', '.join(gone)}는 Jar Test 실험일 기록에 없다. 그 날짜의 실험 자료는 "
            "없다고 답하라.\n\n") if gone else ""
    out = _ask(f"{prev}[질문]\n{question}\n\n{gone}[우리 Jar Test 실험 데이터 (비커 1개 = 1행)]\n{table}\n"
               f"[문헌 발췌]\n{_excerpts(hits)}\n\n"
               "이전 대화는 맥락으로만 참고하고, 실험 데이터와 문헌 발췌만 근거로 질문에 답하라. "
               "실험일이 빈 행은 날짜 미기록이다. 날짜를 짐작해 채우거나 다른 날짜의 행을 그 날짜 자료로 쓰지 마라. "
               "실험 데이터를 근거로 든 문장에는 '우리 Jar Test'라고 밝혀라. 둘 다로 답할 수 없으면 그렇다고 말하라. "
               "지금 원수에 넣을 주입량이나 목표 pH를 정해 달라는 질문이면 직접 정하지 말고, 관련 실험 결과를 보여 준 뒤 "
               "'원수 → 추천' 탭에서 확인하라고 안내하라. sources에는 실제로 근거로 쓴 발췌 번호만 넣어라.", QA_SCHEMA)
    return out["answer"], _cited(hits, out["sources"])


if __name__ == "__main__":  # python logic.py → 문헌 캐시를 미리 만들어 둔다
    print(len(load_pages()), "pages cached")
