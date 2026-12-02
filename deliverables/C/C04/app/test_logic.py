"""python test_logic.py → ok. Claude API는 부르지 않는다 (문헌 검색은 로컬)."""
from logic import lit_dose, load_jar_tests, load_pages, make_search, recommend, search_all

from logic import JAR_SHA256, jar_hash

assert jar_hash() == JAR_SHA256
df = load_jar_tests()
assert len(df) == 24, len(df)
assert sorted(df.dose.unique()) == [20.1, 40.2, 60.3, 80.16], df.dose.unique()  # D02 실제 dose 정밀도 보존

rows, best = recommend(df, 33, 3, ["t30"], "FeCl3", "언양")  # 언양 33 NTU
assert len(rows) == 12 and best.dose == 40.2 and best.ph == 7, best
_, best = recommend(df, 60, 3, ["t5"], "FeCl3", "굴화")  # 굴화 60 NTU: 5분에는 80.16 mg/L에서야 충족
assert best.dose == 80.16 and best.ph == 7, best
rows, best = recommend(df, 60, 1, ["t30"], "FeCl3", "굴화")  # 비교 실험은 있지만 목표 미달
assert len(rows) == 12 and best is None
assert recommend(df, 200, 3, ["t30"], "FeCl3")[0].empty  # 보유 범위 밖
assert recommend(df, 33, 3, ["t30"], "PAC")[0].empty  # PAC 실험 없음 → FeCl₃ 주입량을 내주지 않는다
assert recommend(df, 33, 3, ["t30"], "FeCl3", "굴화")[0].empty  # 33 NTU는 굴화 실험 범위가 아니다

# 5분·30분 동시 필터: 두 시점 모두 충족해야 하므로 각 시점 단독보다 dose가 작아질 수 없다
_, b5 = recommend(df, 60, 3, ["t5"], "FeCl3", "굴화")
_, b30 = recommend(df, 60, 3, ["t30"], "FeCl3", "굴화")
_, both = recommend(df, 60, 3, ["t5", "t30"], "FeCl3", "굴화")
assert both.dose >= max(b5.dose, b30.dose) and both.t5 <= 3 and both.t30 <= 3, both

# 동률 규칙(팀 결정 11/29): 같은 투입량이면 잔류 탁도가 가장 낮았던 pH, 같으면 공동 후보. 현재 pH·pH 7 우선 없음
from logic import tied
rows, best = recommend(df, 33, 3, ["t30"], "FeCl3", "언양")  # 40.2 mg/L 30분: pH5 1.9 · pH7 1.7 · pH9 1.9
assert best.ph == 7 and "_worst" not in best and list(tied(rows, best, 3, ["t30"]).ph) == [7]
rows, best = recommend(df, 60, 5, ["t30"], "FeCl3", "굴화")  # 40.2 mg/L 30분: pH5 6.1 · pH7 6.3 · pH9 4.2
assert best.dose == 40.2 and best.ph == 9
rows, best = recommend(df, 33, 1.5, ["t5"], "FeCl3", "언양")  # 60.3 mg/L 5분: pH5 1.2 · pH7 1.2 · pH9 1.4
assert best.dose == 60.3 and sorted(tied(rows, best, 1.5, ["t5"]).ph) == [5, 7]  # 공동 후보

# 지역 필터: 원수 47 NTU는 ±30% 안에 두 지역 실험이 다 들어오므로 지역을 고르면 그 지역만 남는다
mixed = recommend(df, 47, 3, ["t30"], "FeCl3")[0]
assert set(mixed.src) == {"언양", "굴화"}, set(mixed.src)
assert set(recommend(df, 47, 3, ["t30"], "FeCl3", "언양")[0].src) == {"언양"}

from logic import savings
s = savings(60, 40.2, 10000, "FeCl3")  # 19.8 mg/L × 10,000 m³ = 198 kg/일
assert round(s["kg"], 1) == 198.0 and round(s["co2"], 1) == 129.4 and round(s["kwh"]) == 285, s
assert savings(10, 0, 1000, "PAC")["co2"] == 10 * 1.48

from logic import missing_dates
dates = df.date  # 기록된 실험일은 2026-11-13뿐 (20행은 미기록)
assert missing_dates("11월 13일 언양 결과는?", dates) == []
assert missing_dates("2026-11-13 실험", dates) == [] and missing_dates("11/13 굴화", dates) == []
assert missing_dates("11월 20일 실험 결과 알려줘", dates) == ["11-20"]
assert missing_dates("2025.11.13 자료", dates) == ["2025-11-13"]  # 월·일이 같아도 연도가 다르면 없음
assert missing_dates("pH 5.5에서 1.9 NTU, 20.1 mg/L, pH 4~9", dates) == []  # 소수·범위는 날짜가 아님

p = [{"title": "T", "page": i} for i in range(4)]  # 검색어별 결과를 번갈아 섞고 중복은 한 번만
assert search_all({"a": [p[1], p[2]], "b": [p[2], p[3]]}.get, ["a", "b"]) == [p[1], p[2], p[3]]

from logic import grade_dose
syn = [{"title": "SYNTHETIC", "page": i, "text": f"SYNTHETIC: at raw turbidity {ntu} NTU a ferric chloride dose of {d} mg/L met the target."}
       for i, (ntu, d) in enumerate([(10, 20), (100, 50)], 1)]
item = lambda n, ntu, d: {"source": n, "quote": syn[n - 1]["text"].split(": ", 1)[1], "coagulant": "ferric chloride",
                          "dose_low": d, "dose_high": None, "unit": "mg/L", "raw_ntu_low": ntu, "raw_ntu_high": None,
                          "raw_source": None, "raw_quote": "", "target": "turbidity", "outcome": "", "matrix": "", "ph": None}
pick = lambda raw: lit_dose([grade_dose(item(1, 10, 20), "FeCl3", raw, syn), grade_dose(item(2, 100, 50), "FeCl3", raw, syn)], raw)
assert pick(11)["dose"] == 20 and pick(11)["dose_grade"] == "직접 문헌값"  # ±30% 안이면 문헌값 그대로
assert pick(55)["dose"] is None and pick(55)["dose_grade"] == "추천 불가"  # 조건이 다른 문헌점은 잇지 않는다
assert pick(300)["dose"] is None and pick(3)["dose"] is None  # 범위 밖은 외삽하지 않는다
assert lit_dose([], 33)["dose_grade"] == "추천 불가"

search = make_search(load_pages())
hits = search("ferric chloride coagulation optimum pH turbidity")
assert hits and "coagula" in hits[0]["text"].lower(), hits[:1]
# 응집제별 고정 검색어가 유효 pH 범위 쪽을 잡는지 (Davis p.267: 철염 pH 4–9, p.268: PACl 4.5–9)
assert 267 in [h["page"] for h in search("ferric chloride ferric salts coagulation effective pH range", k=4)]
assert 268 in [h["page"] for h in search("polyaluminum chloride PACl coagulation effective pH range", k=4)]

from eval_search import recall_at  # 정답 쪽이 하나라도 상위 k에 들면 맞힌 것
fake = {"a": [p[1]], "b": [p[2]]}.get
assert recall_at(fake, [{"queries": ["a"], "gold": [["T", 1]]}, {"queries": ["b"], "gold": [["T", 3]]}]) == 0.5

# ---------- 채팅: Claude 호출(_ask)만 가짜로 바꾼다 ----------
import logic
from streamlit.testing.v1 import AppTest

prompts = []


def fake_ask(prompt, schema=None, effort="medium"):
    prompts.append(prompt)
    if "고장" in prompt:
        raise RuntimeError("연결 끊김")
    return {"answer": "답", "sources": [1]} if schema else "alum coagulation pH\nalum dosage\nalum alkalinity"


logic._ask = fake_ask
page = {"title": "T", "page": 1, "text": "alum page"}
old = [("옛 질문", "옛 답")] + [("다른 질문", "다른 답")] * 2  # 직전 턴보다 앞선 3턴
_, pages = logic.ask_literature(lambda q: [page], df, "그럼 Alum은?", old + [("철염 최적 pH는?", "pH 4~9에서 쓴다 [1].")])
find, prompt = prompts
assert "철염 최적 pH는?" in find and "그럼 Alum은?" in find  # 꼬리 질문은 앞 대화(직전 턴 포함)를 같이 보고 검색어를 만든다
assert "옛 질문" not in prompt  # 앞 대화는 최근 3턴만 넣어 프롬프트가 끝없이 길어지지 않게 한다
assert "굴화" in prompt and "FeCl3" in prompt  # 답할 때 Jar Test 전체(출처·응집제 포함)를 본다
assert "pH 4~9에서 쓴다." in prompt and "쓴다 [1]" not in prompt  # 이전 답의 [n]은 이번 발췌 번호와 헷갈리니 지운다
assert pages == [{**page, "n": 1}]
assert "[날짜 확인]" not in prompt
prompts.clear()
logic.ask_literature(lambda q: [page], df, "11월 20일 실험 결과는?")
assert "[날짜 확인] 질문의 날짜 11-20는" in prompts[-1]  # 없는 날짜는 코드가 먼저 확인해 알려 준다

prompts.clear()
at = AppTest.from_file("app.py", default_timeout=120).run()
for q in ["고장 질문", "철염 최적 pH는?", "그럼 Alum은?"]:
    at.chat_input[0].set_value(q).run()
assert sum(m.name == "user" for m in at.chat_message) == 3  # 문답이 화면에 쌓인다
assert len(at.error) == 1  # 실패는 그 턴에만 보이고 다음 질문은 된다
assert len(prompts) == 5  # 질문마다 한 번만 묻는다(실패 1 + 성공 2×2). 다시 그릴 때 이전 질문을 또 묻지 않는다
assert "철염 최적 pH는?" in prompts[-2] and "고장" not in prompts[-2]  # 앞 대화를 보고 찾되 실패한 턴은 뺀다


# ---------- 추천 탭: 문헌 근거 등급이 화면에 그려지는지 (Claude 호출은 가짜) ----------
def fake_lit(prompt, schema=None, effort="medium"):
    if schema is logic.LIT_SCHEMA:  # 문헌에서 아무 근거도 못 찾은 응답
        return {"reason": "가짜 문헌 설명", "ph_items": [], "dose_items": []}
    return "ferric chloride coagulation pH\nferric chloride dosage\nferric chloride turbidity"


logic._ask = fake_lit
at = AppTest.from_file("app.py", default_timeout=180).run()
at.button[0].click().run()
assert not at.exception, at.exception
cap = " ".join(c.value for c in at.caption)
assert "추천 불가" in cap and "pH 근거 없음" in cap and "각 조합 1회 측정" in cap, cap  # 근거 없으면 이유, 실험 pH는 관측값
assert [m.label for m in at.metric][:2] == ["추천 주입량", "pH 우선 검토값 (관측)"] and not at.warning
print("ok")
