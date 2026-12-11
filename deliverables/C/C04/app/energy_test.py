"""C04 에너지·탄소 검산: python -X utf8 energy_test.py → 제출물/C04/energy_test.csv. 실패가 있으면 종료 코드 1.
손계산 예제(E01 formulas.md §5, ENERGY_SPEC 예시), 계수 상태 규칙, 증가·부분합·미확보 표시, D02↔E02 매핑,
E02 시나리오 재현, 화면 표시. Claude API를 부르지 않는다."""
import csv
import hashlib
import sys

import pandas as pd

import energy
import logic

OUT = logic.HERE / "제출물" / "C04" / "energy_test.csv"
FX = logic.HERE / "fixtures"
results = []


def check(group, case, expected, actual, ok=None, note=""):
    ok = (expected == actual) if ok is None else ok
    results.append(dict(group=group, case=case, expected=expected, actual=actual,
                        result="PASS" if ok else "FAIL", note=note))


def near(a, b, tol=5e-7):
    return a is not None and abs(a - b) <= tol


T = energy.load_factors()
route = lambda s, fid: next(x for x in s["routes"] if x["fid"] == fid)  # noqa: E731
P, O = "FE_PICKLING_ACTIVE_FECL3", "FE_OXIDE_ACTIVE_FECL3"

# ---------- 1) 계수 파일 = E01 인계본 ----------
G = "계수"
check(G, "energy_factors.csv SHA-256 = E01 인계본", energy.FACTORS_SHA256,
      hashlib.sha256(energy.FACTORS.read_bytes()).hexdigest())
check(G, "GRID_KR_2023 = 0.4173 recommended_default", (0.4173, "recommended_default"),
      (energy.factor("GRID_KR_2023", T)[0], T["GRID_KR_2023"]["status"]))
check(G, "산세 폐액 active 0.336804 scenario_only", (0.336804, "scenario_only"), (energy.factor(P, T)[0], T[P]["status"]))
check(G, "산화철 active 0.985464 scenario_only", (0.985464, "scenario_only"), (energy.factor(O, T)[0], T[O]["status"]))
for fid in ["FE_LEGACY", "FE_SITE", "HCL_SITE", "NAOH_SITE", "GRID_KR_LEGACY"]:
    try:
        energy.factor(fid, T)
        got = "사용됨"
    except ValueError:
        got = "거절"
    check(G, f"{fid} ({T[fid]['status']}) 신규 산정 거절", "거절", got)
check(G, "두 경로 평균값 미사용", [P, O], [x["fid"] for x in energy.compare(50, 40, 1, "FeCl3", T, historical=True)["routes"]],
      note="경로별로만 보이고 평균 행 없음")

# ---------- 2) 손계산 예제 E01 §5: 1 m³, active FeCl3 50→40 mg/L ----------
G = "손계산 E01 §5"
s = energy.compare(50, 40, 1, "FeCl3", T, historical=True)
check(G, "약품량 0.050→0.040 kg, 감소 0.010", (0.05, 0.04, 0.01),
      (round(s["kg_base"], 6), round(s["kg_rec"], 6), round(s["d_kg"], 6)))
check(G, "산세 폐액 탄소 감소 0.003368 kgCO2e", 0.003368, round(route(s, P)["d_c"], 6))
check(G, "산화철 탄소 감소 0.009855 kgCO2e", 0.009855, round(route(s, O)["d_c"], 6))
check(G, "전력 환산량 산세 0.008071 kWh-eq", 0.008071, round(route(s, P)["kwh_eq"], 6))
check(G, "전력 환산량 산화철 0.023615 kWh-eq", 0.023615, round(route(s, O)["kwh_eq"], 6))
check(G, "감소율 = 100×(50−40)/50 = 20%", 20.0, round(route(s, P)["pct"], 9))
# §5 전력 0.020 kWh 동일 → 전력 탄소 0.008346 (E01 예제 검산. 앱은 실제 전력이 없어 계산하지 않음)
check(G, "예제 전력 탄소 0.020 kWh × 0.4173 = 0.008346", 0.008346, round(0.020 * energy.factor("GRID_KR_2023", T)[0], 6))

# ---------- 3) ENERGY_SPEC 예시: 60→40.2 mg/L, 10,000 m³/일 ----------
G = "손계산 ENERGY_SPEC"
s = energy.compare(60, 40.2, 10000, "FeCl3", T, historical=True)
check(G, "약품 차이 198 kg/일", 198.0, round(s["d_kg"], 6))
check(G, "산세 폐액 198×0.336804 = 66.687 kgCO2e/일", 66.687192, round(route(s, P)["d_c"], 6))
check(G, "산화철 198×0.985464 = 195.122 kgCO2e/일", 195.121872, round(route(s, O)["d_c"], 6))
check(G, "deprecated 0.6535 결과(129.4)와 다름", True, all(round(x["d_c"], 1) != 129.4 for x in s["routes"]),
      note="기존 앱 탄소 절감 129.4 kg은 FE_LEGACY 기반")
check(G, "D02 실제 dose 정밀도 80.16 보존 (80.2로 반올림 안 함)", 801.6, round(energy.compare(80.16, 0, 10, "FeCl3", T, historical=True)["kg_base"] * 1000, 9))

# ---------- 4) 증가·변화 없음·부분합·미확보 ----------
G = "표시 규칙"
inc = energy.compare(20.1, 40.2, 1000, "FeCl3", T, historical=True)
check(G, "추천이 더 많으면 음수(증가)", True, inc["d_kg"] < 0 and all(x["d_c"] < 0 for x in inc["routes"]))
check(G, "증가 문구", "20.1 kg 증가", energy.change(inc["d_kg"], "kg"))
check(G, "증가 시 전력 환산량 미표시", [None, None], [x["kwh_eq"] for x in inc["routes"]])
check(G, "감소 문구", "198.0 kg 감소", energy.change(198, "kg"))
check(G, "소량 감소 문구", "0.0034 kgCO₂e 감소", energy.change(0.003368, "kgCO₂e"))
same = energy.compare(40.2, 40.2, 1000, "FeCl3", T, historical=True)
check(G, "같은 dose → 변화 없음, 감소율 0", ("변화 없음", 0.0), (energy.change(same["d_kg"], "kg"), route(same, P)["pct"]))
check(G, "기준 0이면 감소율 없음", None, route(energy.compare(0, 0, 1, "FeCl3", T, historical=True), P)["pct"])
check(G, "전체 합계 missing(None)", None, s["total"])
miss = [k for k, _ in s["missing"]]
check(G, "미확보 항목: FeCl3 질량 기준·공정 전력·펌프·산염기",
      ["FeCl3 질량 기준", "공정 전력 (급속·완속교반)", "펌프 전력", "HCl·NaOH 제조"], miss)
check(G, "응집보조제만 0 (미사용 확인)", ["응집보조제"], [k for k, _ in s["zero"]])
check(G, "펌프·전력은 0 아님(미확보)", True, all("0으로" in v or "산정 불가" in v for k, v in s["missing"] if "전력" in k))
check(G, "제외 경계 명시", True, "슬러지" in s["excluded"] and "운송" in s["excluded"])
pac = energy.compare(60, 40, 1000, "PAC", T)
check(G, "계수 없는 응집제(PAC) → 탄소 미계산", ([], "PAC 제조계수"), (pac["routes"], pac["missing"][0][0]))
for case, args in [("음수 주입량", (-1, 10, 1)), ("유량 0", (10, 5, 0)), ("NaN", (float("nan"), 5, 1)),
                   ("빈 값", (None, 5, 1))]:
    try:
        energy.compare(*args, "FeCl3", T, historical=True)
        got = "계산됨"
    except ValueError:
        got = "거절"
    check(G, f"입력 검증: {case}", "거절", got)

# ---------- 5) D02 condition_id ↔ E02 매핑 ----------
G = "D02↔E02"
d02 = pd.read_csv(logic.JAR, encoding="utf-8-sig").set_index("condition_id")
mp = pd.read_csv(FX / "E02_condition_energy_mapping.csv", encoding="utf-8-sig").set_index("condition_id")
check(G, "매핑의 D02 SHA-256 = 앱 D02", {logic.JAR_SHA256}, set(mp.d02_sha256))
check(G, "24조건 condition_id 일치", sorted(d02.index), sorted(mp.index))
check(G, "조건별 실제 dose 일치", True, bool((mp.dose_actual_mg_L == d02.loc[mp.index, "dose_actual_mg_L"]).all()))
check(G, "공통 교반 100 rpm 1분 / 30 rpm 30분", {(100, 1, 30, 30)},
      set(zip(mp.rapid_rpm, mp.rapid_min, mp.slow_rpm, mp.slow_min)))
check(G, "실제 전력·산염기 부피 전부 미기록(missing)", True,
      bool(mp[["actual_power_W", "acid_volume_mL", "base_volume_mL"]].isna().all().all()),
      note="앱은 이 값을 0으로 채우지 않고 미확보로 표시")
check(G, "앱 추천 조건 dose = 매핑 dose (언양 원수 47, 30분≤3)", True,
      (lambda b: b is not None and mp.loc[b.cid, "dose_actual_mg_L"] == b.dose)(
          logic.recommend(logic.load_jar_tests(), 47, {"t30": 3}, ["t30"], "FeCl3", "언양")[1]))

# ---------- 6) E02 시나리오 약품 탄소 재현 (기존 수치 보존 확인) ----------
G = "E02 재현"
with open(FX / "E02_energy_scenarios.csv", encoding="utf-8-sig", newline="") as f:
    sc = [r for r in csv.DictReader(f) if r["Fe_factor_id"]]
for r in sc:
    one = energy.compare(float(r["dose_mg_L"]), 0, float(r["volume_L"]) / 1000, "FeCl3", T, historical=True)
    check(G, f"{r['scenario_id']} C_Fe", float(r["C_Fe_kgCO2e"]), round(route(one, r["Fe_factor_id"])["c_base"], 15),
          ok=near(route(one, r["Fe_factor_id"])["c_base"], float(r["C_Fe_kgCO2e"]), 1e-15),
          note="0.5 L × dose, active FeCl3 가정 (E02 dose_mass_basis)")

# ---------- 7) 화면 (Claude 호출은 가짜) ----------
G = "화면"
from streamlit.testing.v1 import AppTest  # noqa: E402

logic._ask = lambda prompt, schema=None, effort="medium": (
    {"reason": "가짜", "ph_items": [], "dose_items": []} if schema is logic.LIT_SCHEMA else "ferric chloride")
at = AppTest.from_file("app.py", default_timeout=180).run()
cur = next(w for w in at.number_input if w.label.startswith("현재 운전 주입량"))
cur.set_value(80.16).run()
at.button[0].click().run()
check(G, "예외 없음", "[]", str(list(at.exception)))
labels = [m.label for m in at.metric]
vals = {m.label: m.value for m in at.metric}
check(G, "첫 두 지표 유지(C02·C03)", ["추천 주입량", "pH 우선 검토값 (관측)"], labels[:2])
check(G, "지표: 사용량·두 경로 탄소·공정 전력 (80.16→40.2 감소)", True,
      all(k in labels for k in ["FeCl3 감소 (kg)", "제조 배출량 차이 · 하한 (kgCO₂e/일)", "제조 배출량 차이 · 상한 (kgCO₂e/일)", "공정 전력"]))
check(G, "값 칸은 숫자만 (칸에서 잘리지 않게)", ["399.6", "115.3", "140.7"],
      [vals.get(k) for k in ["FeCl3 감소 (kg)", "제조 배출량 차이 · 하한 (kgCO₂e/일)", "제조 배출량 차이 · 상한 (kgCO₂e/일)"]],
      note="(80.16−40.2)×10,000/1000 = 399.6 kg/일 × P03 일일 추정치 ÷ 786.7332")
check(G, "공정 전력 = 미확보", "미확보", vals.get("공정 전력"))
check(G, "'탄소 절감'·'전력 환산' 카드 없음", True, not any("탄소 절감" in k or k == "전력 환산" for k in labels))
cap = " ".join(c.value for c in at.caption)
check(G, "부분합·가정·현장 실측 아님 안내", True, all(w in cap for w in ["부분합", "가정", "현장 실측 절감 아님", "미검증"]))
body = " ".join(m.value for m in at.markdown)
check(G, "근거: 미확보·전체 합계 미산정·kWh-eq 설명", True,
      all(w in body for w in ["미확보", "전체 합계: **미산정**", "실제 절감 전력 아님", "P03_HIGH"]))
check(G, "INCOPA 2023 시나리오 표시", True, "INCOPA 2023" in cap)
cid = at.session_state["rec"]["best"].cid
check(G, "근거: case ID(추천 condition_id)·기능단위·경계", True,
      all(w in body for w in [f"`{cid}`", "기능단위: 처리수 10,000 m³/일", "경계: 약품 제조"]), note=cid)
check(G, "입력 섹션 제목 '변화 계산' ('절감' 아님)", True,
      "**③ 변화 계산**" in body and "절감 계산" not in body)

OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(results[0]))
    w.writeheader()
    w.writerows(results)
fails = [r for r in results if r["result"] == "FAIL"]
print(f"{len(results)}건 중 FAIL {len(fails)}건 → {OUT}")
for r in fails:
    print("FAIL", r)
sys.exit(1 if fails else 0)
